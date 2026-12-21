"""Step 2: clean, filter to Quebec, explore.

Inputs  : data/raw/omor_*_<date>.json (step 1), data/raw/boundaries/SDA.gpkg
          (Données Québec "Découpages administratifs" 1/20 000, MRNF, CC-BY 4.0;
          downloaded by this script if missing).
Outputs : data/processed/quebec_reports.csv   (contains descriptions -> not committed)
          data/processed/step2_stats.json
          outputs/figures/step2_*.png, outputs/figures/step2_map.html (no descriptions)
          site/steps/step2_results.html       (fragment for the progress site)

Run:  python -m src.step2_clean
"""
from __future__ import annotations

import html
import json
import re
import zipfile
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

import folium
import geopandas as gpd
import matplotlib
import pandas as pd
import requests
from lingua import Language, LanguageDetectorBuilder

from src.menu_to_theme import FLAGS, THEMES, map_menu, RULES

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
FIG = ROOT / "outputs" / "figures"
FRAG = ROOT / "site" / "steps" / "step2_results.html"
SDA_URL = "https://diffusion.mern.gouv.qc.ca/diffusion/RGQ/Vectoriel/Theme/Local/SDA_20k/GPKG/SDA.gpkg.zip"
SDA_GPKG = RAW / "boundaries" / "SDA.gpkg"
CRS_METRIC = 32188          # NAD83 / MTM zone 8 (Quebec), metres
DUP_DIST_M = 10
DUP_TEXT_SIM = 0.90
# Hand-reviewed on 2026-12-16: four consecutive IDs that look like platform tests.
TEST_ENTRIES = {5055: "test entry ('test')", 5056: "test entry (2 words, Spanish)",
                5057: "test entry ('Gg')", 5058: "test entry ('Auch')",
                # Found while writing the codebook (step 3); removal decided by Salmane on 2026-12-17.
                1591: "test entry ('Essais de rapport')"}
# Ferster et al. (2025) define "Montreal" as the entire Island of Montreal (= the 16 municipalities of the
# Agglomération de Montréal); their populations show the other cities are the municipalities themselves.
MTL_AGG = "Agglomération de Montréal"
MTL_LABEL = "Montréal (île)"
# Ferster et al.'s "Quebec City" counts match Québec + Lévis exactly (115 reports up to 2023-07-13),
# so Lévis is merged into Québec to compare directly with the paper (decided by Salmane 2026-12-17; an inference).
QC_LABEL = "Québec (+ Lévis)"
QC_MUNS = ["Québec", "Lévis"]
STUDY_CITIES = [MTL_LABEL, "Laval", QC_LABEL, "Gatineau", "Saguenay", "Longueuil"]
# Sainte-Adèle gets its own row (241 reports, mostly 2024: likely a local campaign) - decided by Salmane 2026-12-17
CITY_ROWS = STUDY_CITIES + ["Sainte-Adèle"]
# Paper Table 2 (Quebec study cities, data exported 13 July 2023, AFTER their cleaning): amenity, hazard, incident, total
PAPER_TABLE2 = {MTL_LABEL: (109, 381, 133, 623), "Laval": (16, 23, 27, 66), QC_LABEL: (24, 80, 11, 115),
                "Gatineau": (100, 212, 32, 344), "Saguenay": (51, 53, 7, 111)}
PAPER_EXPORT = "2023-07-13"

# ---------------------------------------------------------------- label normalisation
# Applied to every menu field (lower-cased first). Order matters only for 'near-miss'.
LABEL_FIXES = [
    ("near-miss", "near miss"),
    ("vehicle-turning-head-on", "vehicle turning head-on"),
    ("vehicle-turning-left", "vehicle turning left"),
    ("vehicle-turning-right", "vehicle turning right"),
    ("vehicle-from-behind", "vehicle from behind"),
    ("righton red", "right on red"),
    ("inaequate", "inadequate"),
    ("narrrow", "narrow"),
    ("vegetaion", "vegetation"),
    ("harassement", "harassment"),
    ("side walk infrastructure issue", "sidewalk infrastructure issue"),
    ("uncomfortable service (for wheelchairs, etc.)", "uncomfortable surface (for wheelchairs, etc.)"),
]
MENU_COLS = ["hazard_type", "hazard_subtype", "amenity_type", "incident_type", "incident_with"]


def normalise_label(s, counter: dict) -> str:
    if not isinstance(s, str):
        return ""
    out = s.strip().lower()
    for bad, good in LABEL_FIXES:
        if bad in out:
            out = out.replace(bad, good)
            counter[f"{bad} → {good}"] = counter.get(f"{bad} → {good}", 0) + 1
    return out


# ---------------------------------------------------------------- loading
def latest_raw() -> dict[str, Path]:
    man = json.loads((RAW / "MANIFEST.json").read_text(encoding="utf-8"))
    return {f["file"].split("_")[1]: RAW / f["file"] for f in man["files"] if f["file"].startswith("omor_")}


def load_reports() -> gpd.GeoDataFrame:
    frames = []
    for ep, path in latest_raw().items():
        d = json.loads(path.read_text(encoding="utf-8"))
        g = gpd.GeoDataFrame.from_features(d["features"], crs=3857)   # API gives Web Mercator metres
        g["report_type"] = ep
        frames.append(g)
    g = pd.concat(frames, ignore_index=True)
    return gpd.GeoDataFrame(g, geometry="geometry", crs=3857).to_crs(4326)


def ensure_sda() -> dict:
    if not SDA_GPKG.exists():
        SDA_GPKG.parent.mkdir(parents=True, exist_ok=True)
        z = SDA_GPKG.parent / "SDA_20k.gpkg.zip"
        r = requests.get(SDA_URL, timeout=600)
        r.raise_for_status()
        z.write_bytes(r.content)
        zipfile.ZipFile(z).extractall(SDA_GPKG.parent)
    return {"url": SDA_URL, "file": str(SDA_GPKG.relative_to(ROOT)),
            "modified_utc": datetime.fromtimestamp(SDA_GPKG.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")}


# ---------------------------------------------------------------- duplicates
def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s.lower())).strip()


def flag_duplicates(g: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Likely duplicate = within DUP_DIST_M metres AND text similarity >= DUP_TEXT_SIM.
    In each pair the earliest-reported report is kept; the later one is flagged."""
    m = g[["id", "date_reported", "description", "geometry"]].to_crs(CRS_METRIC)
    pairs = gpd.sjoin(m, m, predicate="dwithin", distance=DUP_DIST_M)
    pairs = pairs[pairs["id_left"] < pairs["id_right"]]
    dup_of = {}
    for _, p in pairs.iterrows():
        sim = SequenceMatcher(None, norm_text(p["description_left"]), norm_text(p["description_right"])).ratio()
        if sim >= DUP_TEXT_SIM:
            first, later = sorted([(p["date_reported_left"], p["id_left"]), (p["date_reported_right"], p["id_right"])])
            dup_of.setdefault(later[1], first[1])
    g["dup_of"] = g["id"].map(dup_of)
    g["is_duplicate"] = g["dup_of"].notna()
    return g


# ---------------------------------------------------------------- language
def detect_language(texts: pd.Series) -> tuple[pd.Series, pd.Series]:
    langs = [Language.FRENCH, Language.ENGLISH, Language.SPANISH, Language.GERMAN,
             Language.ITALIAN, Language.PORTUGUESE]
    det = LanguageDetectorBuilder.from_languages(*langs).build()
    code, conf = [], []
    for t in texts:
        vals = det.compute_language_confidence_values(t)
        top = vals[0]
        code.append({"FRENCH": "fr", "ENGLISH": "en"}.get(top.language.name, "other"))
        conf.append(round(top.value, 3))
    return pd.Series(code, index=texts.index), pd.Series(conf, index=texts.index)


# ---------------------------------------------------------------- helpers for the site
def esc(s) -> str:
    return html.escape(str(s))


def table(df: pd.DataFrame, num_cols=None) -> str:
    num_cols = set(num_cols if num_cols is not None else df.select_dtypes("number").columns)
    head = "".join(f"<th{' class=num' if c in num_cols else ''}>{esc(c)}</th>" for c in df.columns)
    rows = []
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            if c in num_cols and isinstance(v, (int, float)) and not pd.isna(v):
                v = f"{v:,.1f}" if isinstance(v, float) and not float(v).is_integer() else f"{int(v):,}"
            cells.append(f"<td{' class=num' if c in num_cols else ''}>{esc(v)}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table><tr>{head}</tr>{''.join(rows)}</table>"


def crosstab_with_total(df, row, col) -> pd.DataFrame:
    ct = pd.crosstab(df[row], df[col], margins=True, margins_name="total")
    return ct.reset_index().rename(columns={row: row})


# ---------------------------------------------------------------- main
def main() -> None:
    PROC.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    sda = ensure_sda()
    funnel = []

    g = load_reports()
    funnel.append(("All OnMarcheOnRoule reports (Canada), step 1 files", len(g)))

    # --- Quebec filter: point strictly inside a Quebec municipality polygon (SDA munic_s)
    mun = gpd.read_file(SDA_GPKG, layer="munic_s").to_crs(4326)
    mun["geometry"] = mun.geometry.force_2d()
    mun = mun[["MUS_NM_MUN", "MUS_CO_GEO", "MUS_NM_REG", "MUS_NM_AGG", "geometry"]].rename(
        columns={"MUS_NM_MUN": "municipality", "MUS_CO_GEO": "mun_code", "MUS_NM_REG": "region",
                 "MUS_NM_AGG": "agglomeration"})
    j = gpd.sjoin(g, mun, how="left", predicate="within").drop(columns="index_right")
    assert not j.index.duplicated().any(), "a point fell in two municipalities"
    outside = j[j["municipality"].isna()]
    dist_out = outside.to_crs(CRS_METRIC).distance(mun.to_crs(CRS_METRIC).union_all())
    q = j[j["municipality"].notna()].copy()
    funnel.append(("Inside a Quebec municipality polygon", len(q)))

    # --- dates, labels, text
    q["date_reported"] = pd.to_datetime(q["date_reported"], unit="ms", utc=True)
    q["date_event"] = pd.to_datetime(q["date"], unit="ms", utc=True)
    q["year"] = q["date_reported"].dt.year
    fixes: dict[str, int] = {}
    for c in MENU_COLS:
        q[c] = q[c].apply(normalise_label, counter=fixes)
    q["menu_type"] = q["hazard_type"].where(q.report_type == "hazard", q["amenity_type"].where(
        q.report_type == "amenity", q["incident_type"]))
    q["menu_subtype"] = q["hazard_subtype"].where(q.report_type == "hazard", q["incident_with"].where(
        q.report_type == "incident", ""))
    q["description"] = q["description"].fillna("").str.strip()
    q["desc_len"] = q["description"].str.len()
    q["city"] = q["municipality"].where(q["agglomeration"] != MTL_AGG, MTL_LABEL)
    q["city"] = q["city"].where(~q["municipality"].isin(QC_MUNS), QC_LABEL)
    q["city"] = q["city"].where(q["city"].isin(CITY_ROWS), "other")

    # --- language
    q["lang"], q["lang_conf"] = detect_language(q["description"])

    # --- duplicates
    q = flag_duplicates(q)
    funnel.append((f"Not a likely duplicate (≤{DUP_DIST_M} m and text similarity ≥{DUP_TEXT_SIM})",
                   int((~q.is_duplicate).sum())))

    # --- unusable texts: hand-reviewed test entries + URL-only descriptions
    url_only = q["description"].str.fullmatch(r"https?://\S+")
    q["unusable"] = ""
    q.loc[url_only, "unusable"] = "description is only a URL"
    for i, why in TEST_ENTRIES.items():
        q.loc[q["id"] == i, "unusable"] = why
    funnel.append(("Usable text (not a test entry, not URL-only)",
                   int(((~q.is_duplicate) & (q.unusable == "")).sum())))

    # --- baseline menu mapping
    mapped = [map_menu(r.report_type, r.menu_type, r.menu_subtype) for r in q.itertuples()]
    q["menu_theme"] = [m["theme"] for m in mapped]
    q["menu_conf"] = [m["conf"] for m in mapped]
    for f in FLAGS:
        q[f"menu_{f}"] = [f in m["flags"] for m in mapped]
    q["menu_is_other"] = (q["menu_type"] == "other") | (q["menu_subtype"] == "other")

    # --- save processed table (contains descriptions: git-ignored)
    q["lon"], q["lat"] = q.geometry.x, q.geometry.y
    cols = ["id", "report_type", "date_reported", "date_event", "year", "menu_type", "menu_subtype",
            "description", "desc_len", "lang", "lang_conf", "municipality", "mun_code", "region", "agglomeration", "city",
            "lon", "lat", "is_duplicate", "dup_of", "unusable", "menu_theme", "menu_conf", "menu_is_other"] + [f"menu_{f}" for f in FLAGS]
    q["in_analysis"] = (~q.is_duplicate) & (q.unusable == "")
    q[cols + ["in_analysis"]].sort_values("id").to_csv(PROC / "quebec_reports.csv", index=False, encoding="utf-8")
    a = q[q.in_analysis].copy()             # analysis set

    # ============================================================ exploration
    stats = {"sda": sda, "funnel": funnel, "label_fixes": fixes}

    # exact same text at different places (copy-paste reports), info only
    same_text = a[a.duplicated("description", keep=False)]
    stats["same_text_elsewhere"] = int(len(same_text))

    # figures
    fig, ax = plt.subplots(figsize=(7, 3.2))
    yr = pd.crosstab(a["year"], a["report_type"])
    yr.plot(kind="bar", stacked=True, ax=ax, color=[{"amenity": "#3b7dd8", "hazard": "#c0504d", "incident": "#e0a030"}[c] for c in yr.columns], width=0.75)
    ax.set_xlabel("Year reported"); ax.set_ylabel("Reports"); ax.set_title("Quebec reports by year and type")
    ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False)
    for i, v in enumerate(yr.sum(axis=1)):
        ax.text(i, v + 8, str(v), ha="center", fontsize=8)
    plt.xticks(rotation=0); plt.tight_layout(); plt.savefig(FIG / "step2_year_type.png", dpi=150); plt.close()

    fig, ax = plt.subplots(figsize=(7, 3.2))
    for lang, col in [("fr", "#3b7dd8"), ("en", "#c0504d")]:
        ax.hist(a.loc[a.lang == lang, "desc_len"].clip(upper=1000), bins=40, alpha=.6, label=lang, color=col)
    ax.set_xlabel("Description length (characters, clipped at 1000)"); ax.set_ylabel("Reports")
    ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False)
    plt.tight_layout(); plt.savefig(FIG / "step2_desc_length.png", dpi=150); plt.close()

    # map (no descriptions in the popup: the raw text is not republished)
    fmap = folium.Map(location=[46.8, -72.5], zoom_start=6, tiles="OpenStreetMap")
    colours = {"hazard": "#c0504d", "amenity": "#3b7dd8", "incident": "#e0a030"}
    for t, col in colours.items():
        fg = folium.FeatureGroup(name=f"{t} ({(a.report_type == t).sum()})")
        for r in a[a.report_type == t].itertuples():
            folium.CircleMarker([r.lat, r.lon], radius=3, color=col, fill=True, fill_opacity=.7, weight=0,
                                popup=f"id {r.id}<br>{t}: {esc(r.menu_type)} / {esc(r.menu_subtype)}<br>"
                                      f"{esc(r.municipality)}, {r.year}, {r.lang}").add_to(fg)
        fg.add_to(fmap)
    folium.LayerControl(collapsed=False).add_to(fmap)
    fmap.save(FIG / "step2_map.html")

    # tables
    t_type = a["report_type"].value_counts().rename_axis("type").reset_index(name="reports")
    t_year = crosstab_with_total(a, "year", "report_type")
    t_city = crosstab_with_total(a, "city", "report_type")
    t_lang = crosstab_with_total(a, "lang", "report_type")
    t_mun = a["municipality"].value_counts().head(15).rename_axis("municipality").reset_index(name="reports")
    t_len = a.groupby("lang")["desc_len"].describe(percentiles=[.25, .5, .75])[["count", "min", "25%", "50%", "75%", "max"]].round(0).reset_index()
    t_other = (a.groupby("report_type")["menu_is_other"].agg(["sum", "count"])
               .assign(pct=lambda d: (100 * d["sum"] / d["count"]).round(1)).reset_index()
               .rename(columns={"sum": "menu 'other'", "count": "reports", "pct": "% other"}))
    combos = a.groupby(["report_type", "menu_type", "menu_subtype"]).size()
    t_theme = (a["menu_theme"].fillna("(unmapped)").value_counts().rename_axis("baseline theme")
               .reset_index(name="reports").assign(pct=lambda d: (100 * d.reports / len(a)).round(1)))
    t_flags = pd.DataFrame({"flag": FLAGS, "reports (menus)": [int(a[f"menu_{f}"].sum()) for f in FLAGS]})
    t_conf = a["menu_conf"].value_counts().rename_axis("rule confidence").reset_index(name="reports")
    rules_used = sorted(set(zip(a.report_type, a.menu_type, a.menu_subtype)))
    missing_rules = [k for k in rules_used if k not in RULES]
    lang_low = int((a.lang_conf < 0.6).sum())
    old_events = int((a.date_event.dt.year < 2021).sum())

    stats.update({
        "n_quebec": len(q), "n_analysis": len(a), "n_duplicates": int(q.is_duplicate.sum()),
        "outside_within_100m": int((dist_out < 100).sum()), "outside_within_1km": int((dist_out < 1000).sum()),
        "n_combos": int(len(combos)), "missing_rules": [list(k) for k in missing_rules],
        "lang_counts": a.lang.value_counts().to_dict(), "lang_low_conf": lang_low,
        "old_events": old_events, "year_counts": a.year.value_counts().sort_index().to_dict(),
        "theme_counts": a.menu_theme.fillna("(unmapped)").value_counts().to_dict(),
        "flag_counts": {f: int(a[f"menu_{f}"].sum()) for f in FLAGS},
        "other_count": int(a.menu_is_other.sum()),
    })
    (PROC / "step2_stats.json").write_text(json.dumps(stats, indent=2, default=str, ensure_ascii=False), encoding="utf-8")

    # ============================================================ site fragment
    P = []
    P.append("<h4>Cleaning funnel</h4>" + table(pd.DataFrame(funnel, columns=["filter", "reports"])))
    P.append(f"<p>Reports outside Quebec but within 100 m of a Quebec municipality: "
             f"<strong>{stats['outside_within_100m']}</strong>; within 1 km: {stats['outside_within_1km']} "
             "(Ottawa side of the river). So the strict <em>within</em> test loses nothing at the border.</p>")
    P.append("<h4>Reports by type</h4>" + table(t_type))
    P.append("<h4>By year reported</h4><img src='../outputs/figures/step2_year_type.png' alt='bar chart by year'>" + table(t_year))
    P.append("<h4>By city (study cities of Ferster et al. 2025 + Longueuil + Sainte-Adèle)</h4>" + table(t_city)
             + "<p>Montréal = the whole island (16 municipalities of the Agglomération de Montréal), as in the paper. Québec includes Lévis, to match the paper\'s counts (see the check below).</p>")
    # sanity check against the paper's Table 2: our reports up to their export date
    early = a[a["date_reported"] <= pd.Timestamp(PAPER_EXPORT, tz="UTC") + pd.Timedelta(days=1)]
    rows = []
    checks = list(PAPER_TABLE2.items()) + [("Québec (city only)", PAPER_TABLE2[QC_LABEL])]
    for c, (pa, ph, pi, pt) in checks:
        e = early[early.municipality == "Québec"] if c == "Québec (city only)" else early[early.city == c]
        n = {t: int((e.report_type == t).sum()) for t in ["amenity", "hazard", "incident"]}
        rows.append({"city": c, "ours amenity": n["amenity"], "paper amenity": pa, "ours hazard": n["hazard"],
                     "paper hazard": ph, "ours incident": n["incident"], "paper incident": pi,
                     "ours total": sum(n.values()), "paper total": pt})
    t_val = pd.DataFrame(rows)
    stats["paper_check"] = rows
    P.append(f"<h4>Check against the paper (Table 2)</h4><p>Our reports dated up to the paper's export ({PAPER_EXPORT}) "
             "vs. the counts in Ferster et al. (2025), Table 2. Ours should be equal or slightly higher, because the paper "
             "also removed reports from a cyclist's or driver's viewpoint, under-13 reporters and falls.</p>" + table(t_val))
    P.append("<h4>Top 15 municipalities</h4>" + table(t_mun))
    P.append(f"<h4>Language (lingua; FR/EN/other)</h4>{table(t_lang)}<p>{lang_low} reports have a top-language confidence below 0.6 "
             "(very short or mixed texts).</p>")
    P.append(f"<h4>Description length (characters)</h4><img src='../outputs/figures/step2_desc_length.png' alt='histogram'>{table(t_len)}")
    P.append("<h4>Map of all Quebec reports (analysis set)</h4>"
             "<iframe src='../outputs/figures/step2_map.html' style='width:100%;height:480px;border:1px solid #e3e6ea;border-radius:6px'></iframe>"
             "<p>Popups show id, menu values, municipality, year and language only (no description).</p>")
    P.append("<h4>Data quality issues found</h4>")
    fx = pd.DataFrame(sorted(fixes.items()), columns=["label fix applied", "values changed"])
    P.append(table(fx))
    unus = q[(~q.is_duplicate) & (q.unusable != "")]
    P.append(f"<ul><li>{len(unus)} unusable texts removed: " + "; ".join(f"id {r.id}: {esc(r.unusable)}" for r in unus.itertuples()) + ".</li>"
             f"<li>{stats['n_duplicates']} likely duplicates flagged (kept out of the analysis set, still in the CSV with <code>dup_of</code>).</li>"
             f"<li>{stats['same_text_elsewhere']} reports in the analysis set share an identical description with another report at a different place (copy-paste); kept.</li>"
             f"<li>{old_events} reports have an event date before 2021 (year uses <code>date_reported</code>).</li>"
             f"<li>Menu value <code>other</code>: {stats['other_count']} reports ({100*stats['other_count']/len(a):.1f}%).</li></ul>")
    P.append(table(t_other))
    P.append(f"<h4>Baseline: menus → themes (L0)</h4><p>{stats['n_combos']} distinct type/subtype combinations occur in Quebec; "
             f"combinations without a rule: {len(missing_rules)}. Full rule list with reasons in <code>src/menu_to_theme.py</code>.</p>")
    P.append(table(t_theme) + table(t_flags) + table(t_conf))
    rule_rows = []
    for k, n in combos.sort_values(ascending=False).items():
        r = map_menu(*k)
        rule_rows.append({"type": k[0], "menu": k[1], "submenu": k[2], "reports": int(n), "theme": r["theme"] or "(unmapped)",
                          "flags": ", ".join(r["flags"]), "conf": r["conf"]})
    P.append("<details><summary>All combinations in Quebec and their mapping</summary>" + table(pd.DataFrame(rule_rows)) + "</details>")
    FRAG.write_text("\n".join(P), encoding="utf-8")
    (PROC / "step2_stats.json").write_text(json.dumps(stats, indent=2, default=str, ensure_ascii=False), encoding="utf-8")

    print(json.dumps({k: stats[k] for k in ["funnel", "n_duplicates", "lang_counts", "theme_counts", "flag_counts", "missing_rules"]},
                     indent=1, default=str, ensure_ascii=False))


if __name__ == "__main__":
    main()
