"""Step 6: apply L4 Claude to all 2,262 Quebec reports, compare, map.

Inputs
  outputs/predictions/L4_claude_all.csv   (src.step5_agent collect --run all --name L4_claude_all)
  cache/L4_claude_all_justifications.csv  (gitignored: Claude's one-sentence reasons)
  data/processed/quebec_reports.csv       (gitignored: descriptions, menus, coordinates)
  outputs/step6/street_type.csv           (src.step6_streets)
Outputs (outputs/step6/ unless stated)
  theme_shares.csv      main-theme shares: paper vs menus vs model (Quebec, Montréal, Québec City)
  label_counts.csv      the 11 labels, model (multi-label) vs menus
  flags_by_year.csv, flags_by_city.csv   the 3 PhD flags, model vs menus
  viewpoint.csv, street_type_by_theme.csv, drift_gold.csv, test_scores.csv
  outputs/figures/step6_theme_shares.png, outputs/figures/step6_montreal_flags.png
  outputs/map.html      interactive map (no description text: menus, labels and Claude's justification only)
  site/steps/step6_results.html

Shares follow the paper: one main theme per report, pedestrian viewpoint only (the paper excluded
other viewpoints), denominator = reports with a theme. Menus: the step 2 mapping of the drop-downs
(one theme per report, unmapped menus left out). The agents give no confidence score (the brief
asked for one); uncertainty is shown by the step 5 test scores instead.

  python -m src.step6_apply
"""
from __future__ import annotations

import html
import json

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src.step5_common import (ALL, FLAGS, ROOT, THEMES, bootstrap_ci, load_gold, load_pred,  # noqa: E402
                              load_reports, macro_f1, main_acc, pov_acc)

OUT = ROOT / "outputs" / "step6"
FIG = ROOT / "outputs" / "figures"
SITE = ROOT / "site" / "steps" / "step6_results.html"
METHOD = "L4_claude_all"
LEAK = [3052, 3602]
MTL, QC = "Montréal (île)", "Québec (+ Lévis)"

NAMES_FR = {"vitesse_volume_auto": "Vitesse et volume auto", "traversees": "Traversées",
            "navigation_connectivite": "Navigation / connectivité", "autres_usagers": "Autres usagers",
            "confort_personnel": "Confort personnel", "securite_personnelle": "Sécurité personnelle",
            "qualite_trottoirs": "Qualité des trottoirs", "meteo": "Météo",
            "aide_mobilite": "Aide à la mobilité", "entretien_hiver": "Entretien / hiver",
            "conflit_usagers_vulnerables": "Conflit entre usagers vulnérables", "aucun": "Aucun thème"}
# Ferster et al. (2025), share of pedestrian reports by main theme (%). Montréal: only 4 given.
PAPER_CA = {"traversees": 45, "qualite_trottoirs": 29, "vitesse_volume_auto": 13, "meteo": 4,
            "navigation_connectivite": 4, "securite_personnelle": 2, "confort_personnel": 2, "autres_usagers": 1}
PAPER_MTL = {"traversees": 63, "vitesse_volume_auto": 22, "qualite_trottoirs": 9, "meteo": 1}
# dataviz reference palette, categorical slots 1-3 (validated all-pairs) + neutral
C1, C2, C3, GREY = "#257de0", "#f47230", "#00b894", "#9a9a9a"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def esc(s) -> str:
    return html.escape(str(s))



def load_all() -> pd.DataFrame:
    rep = load_reports()
    p = load_pred(METHOD)
    missing = rep.index.difference(p.index)
    if len(missing):
        raise SystemExit(f"{len(missing)} reports have no prediction yet, e.g. {list(missing[:10])}")
    d = rep.join(p, how="left")
    j = pd.read_csv(ROOT / "cache" / f"{METHOD}_justifications.csv", encoding="utf-8").set_index("id")
    d["justification"] = j["justification"].reindex(d.index).fillna("")
    st = pd.read_csv(OUT / "street_type.csv", encoding="utf-8").set_index("id")
    d["street_type"] = st["street_type"].reindex(d.index)
    return d


def shares(s: pd.Series) -> pd.Series:
    s = s[s.isin(THEMES)]
    return (s.value_counts() / len(s) * 100).reindex(THEMES).fillna(0)


def theme_shares(d: pd.DataFrame) -> pd.DataFrame:
    ped = d[d["point_de_vue"] == "pieton"]
    cols = {
        "Article – Canada": pd.Series(PAPER_CA).reindex(THEMES),
        "Menus – Québec (province)": shares(d["menu_theme"]),
        "Modèle – Québec (province), piétons": shares(ped["theme_principal"]),
        "Modèle – Québec (province), tous": shares(d["theme_principal"]),
        "Article – Montréal": pd.Series(PAPER_MTL).reindex(THEMES),
        "Menus – Montréal": shares(d.loc[d.city == MTL, "menu_theme"]),
        "Modèle – Montréal, piétons": shares(ped.loc[ped.city == MTL, "theme_principal"]),
        "Modèle – Ville de Québec, piétons": shares(ped.loc[ped.city == QC, "theme_principal"]),
    }
    t = pd.DataFrame(cols).round(1)
    n = {"Article – Canada": np.nan, "Menus – Québec (province)": d["menu_theme"].isin(THEMES).sum(),
         "Modèle – Québec (province), piétons": ped["theme_principal"].isin(THEMES).sum(),
         "Modèle – Québec (province), tous": d["theme_principal"].isin(THEMES).sum(),
         "Article – Montréal": 623, "Menus – Montréal": d.loc[d.city == MTL, "menu_theme"].isin(THEMES).sum(),
         "Modèle – Montréal, piétons": ped.loc[ped.city == MTL, "theme_principal"].isin(THEMES).sum(),
         "Modèle – Ville de Québec, piétons": ped.loc[ped.city == QC, "theme_principal"].isin(THEMES).sum()}
    t.loc["n"] = pd.Series(n)
    return t


def label_counts(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in ALL:
        menu = (d["menu_theme"] == c).sum() if c in THEMES else d[f"menu_{c}"].astype(bool).sum()
        rows.append({"label": c, "model_any": int(d[c].sum()), "model_main": int((d["theme_principal"] == c).sum())
                     if c in THEMES else np.nan, "menus": int(menu)})
    return pd.DataFrame(rows).set_index("label")


def flags_by(d: pd.DataFrame, col: str) -> pd.DataFrame:
    g = d.groupby(col)
    out = pd.DataFrame({"reports": g.size()})
    for f in FLAGS:
        out[f"{f}_model"] = g[f].sum().astype(int)
        out[f"{f}_menus"] = g[f"menu_{f}"].sum().astype(int)
    return out


def drift_and_scores(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Same 199 gold reports: full run vs the step 5 run (agreement), and both vs gold on test."""
    gold = load_gold()
    old, new = load_pred("L4_claude_agent"), load_pred(METHOD)
    ids = gold.index
    rows = [{"label": c, "agreement": float((old.loc[ids, c] == new.loc[ids, c]).mean()),
             "step5_positives": int(old.loc[ids, c].sum()), "step6_positives": int(new.loc[ids, c].sum())} for c in ALL]
    rows.append({"label": "theme_principal", "agreement": float((old.loc[ids, "theme_principal"] == new.loc[ids, "theme_principal"]).mean())})
    rows.append({"label": "point_de_vue", "agreement": float((old.loc[ids, "point_de_vue"] == new.loc[ids, "point_de_vue"]).mean())})
    drift = pd.DataFrame(rows).set_index("label")
    test = gold[(gold["split"] == "test") & ~gold.index.isin(LEAK)]
    sc = []
    for name, p in [("L4 étape 5 (or seul)", old), ("L4 étape 6 (tous les signalements)", new)]:
        r = {"run": name, "n": len(test)}
        for k, fn in [("themes_macro_f1", lambda y, q: macro_f1(y, q, THEMES)), ("flags_macro_f1", lambda y, q: macro_f1(y, q, FLAGS)),
                      ("main_theme_acc", main_acc), ("viewpoint_acc", pov_acc)]:
            r[k] = fn(test, p)
            r[k + "_ci"] = bootstrap_ci(test, p, fn)
        sc.append(r)
    return drift, pd.DataFrame(sc).set_index("run")


# ---------------------------------------------------------------- figures
def style(ax) -> None:
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, length=0)
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def fig_shares(t: pd.DataFrame) -> None:
    panels = [("Québec (province) vs Canada", ["Article – Canada", "Menus – Québec (province)", "Modèle – Québec (province), piétons"]),
              ("Montréal", ["Article – Montréal", "Menus – Montréal", "Modèle – Montréal, piétons"])]
    order = t.loc[THEMES, "Modèle – Québec (province), piétons"].sort_values().index.tolist()
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2), sharey=True)
    h = 0.26
    for ax, (title, cols) in zip(axes, panels):
        y = np.arange(len(order))
        for k, (c, col) in enumerate(zip(cols, [C1, C2, C3])):
            v = t.loc[order, c]
            n = t.loc["n", c]
            lab = c.split(" – ")[0] + ("" if np.isnan(n) else f" (n={int(n)})")
            ax.barh(y + (1 - k) * h, v.fillna(0), height=h - 0.03, color=col, label=lab, edgecolor="white", linewidth=1)
            for yy, vv in zip(y + (1 - k) * h, v):
                if np.isnan(vv) and c.startswith("Article"):
                    ax.text(0.5, yy, "n.d.", va="center", fontsize=7, color=INK2)
        ax.set_yticks(y, [NAMES_FR[o] for o in order], color=INK)
        ax.set_title(title, loc="left", fontsize=11, color=INK)
        ax.set_xlabel("% des signalements avec un thème principal", color=INK2, fontsize=9)
        style(ax)
        ax.legend(frameon=False, fontsize=8.5, loc="lower right", labelcolor=INK)
    fig.suptitle("Thème principal : article (Ferster et al. 2025) vs menus vs modèle (point de vue piéton)",
                 x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "step6_theme_shares.png", dpi=160)
    plt.close(fig)


def fig_montreal(d: pd.DataFrame) -> None:
    m = d[d.city == MTL]
    pts = gpd.GeoDataFrame(m, geometry=gpd.points_from_xy(m.lon, m.lat), crs=4326).to_crs(32188)
    mun = gpd.read_file(ROOT / "data" / "raw" / "boundaries" / "SDA.gpkg", layer="munic_s").to_crs(32188)
    xmin, ymin, xmax, ymax = pts.total_bounds
    pad = 1500
    mun = mun.cx[xmin - pad:xmax + pad, ymin - pad:ymax + pad]
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.2))
    for ax, f, col in zip(axes, FLAGS, [C1, C2, C3]):
        mun.boundary.plot(ax=ax, color="#cfcfcf", lw=0.5)
        pts.plot(ax=ax, color="#d4d4d4", markersize=4)
        on = pts[pts[f] == 1]
        on.plot(ax=ax, color=col, markersize=12, edgecolor="white", linewidth=0.6)
        ax.set_xlim(xmin - pad, xmax + pad)
        ax.set_ylim(ymin - pad, ymax + pad)
        ax.set_axis_off()
        ax.set_title(f"{NAMES_FR[f]} : {len(on)} / {len(pts)}", loc="left", fontsize=11, color=INK)
    fig.suptitle("Montréal (île) : les 3 thèmes du doctorat (gris = autres signalements)", x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "step6_montreal_flags.png", dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------- map
MAP_HTML = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>OnMarcheOnRoule – thèmes (Québec)</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
html,body{margin:0;height:100%;font:13px/1.4 system-ui,"Segoe UI",sans-serif;color:#191919}
#bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;padding:8px 10px;border-bottom:1px solid #e3e6ea;background:#fff}
#bar label{display:flex;gap:4px;align-items:center}
#map{position:absolute;top:var(--top,46px);bottom:0;left:0;right:0}
.legend{background:#fff;padding:6px 8px;border-radius:6px;box-shadow:0 1px 3px rgba(0,0,0,.2);line-height:1.6}
.sw{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px;vertical-align:-1px;border:1px solid #fff;box-shadow:0 0 0 1px #bbb}
.pop h4{margin:0 0 4px;font-size:13px}.pop .q{color:#555;font-style:italic}.pop ul{margin:4px 0;padding-left:16px}
#count{color:#666}
</style></head><body>
<div id="bar">
 <label>Étiquette <select id="f_label"><option value="">toutes</option>__LABEL_OPTS__</select></label>
 <label>Langue <select id="f_lang"><option value="">toutes</option><option value="fr">français</option><option value="en">anglais</option></select></label>
 <label>Année <select id="f_year"><option value="">toutes</option>__YEAR_OPTS__</select></label>
 <label>Point de vue <select id="f_pov"><option value="">tous</option><option value="pieton">piéton</option><option value="cycliste">cycliste</option><option value="conducteur">conducteur</option><option value="indetermine">indéterminé</option></select></label>
 <span id="count"></span>
</div>
<div id="map"></div>
<script>
const D = __DATA__;
const LABELS = __LABELS__;
const COLORS = {traversees:"__C1__", qualite_trottoirs:"__C2__", vitesse_volume_auto:"__C3__"};
const GREY = "__GREY__";
document.getElementById("map").style.setProperty("--top", document.getElementById("bar").offsetHeight + "px");
const map = L.map("map", {preferCanvas: true}).setView([46.3, -72.8], 7);
// Esri grey basemap: works when the page is opened from disk (OSM tiles refuse requests without a Referer).
const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/";
L.tileLayer(ESRI + "World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", {maxNativeZoom: 16, maxZoom: 19,
  attribution: "Fond de carte &copy; Esri, HERE, Garmin, &copy; contributeurs OpenStreetMap | Signalements : OnMarcheOnRoule / WalkRollMap"}).addTo(map);
L.tileLayer(ESRI + "World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}", {maxNativeZoom: 16, maxZoom: 19, pane: "overlayPane"}).addTo(map);
const layer = L.layerGroup().addTo(map);
function esc(s){return String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));}
function popup(r){
  const ticked = r.labels.map(l => "<li>" + esc(LABELS[l]) + (l === r.main ? " <b>(principal)</b>" : "") + "</li>").join("");
  return `<div class="pop"><h4>#${r.id} · ${esc(r.date)} · ${esc(r.type)}</h4>`
   + `<div>Menus : ${esc(r.menu)}</div>`
   + `<ul>${ticked || "<li>aucune étiquette</li>"}</ul>`
   + `<div>Point de vue : ${esc(r.pov)}</div><div><b>Justification (Claude) :</b> ${esc(r.why)}</div></div>`;
}
function draw(){
  const fl = f_label.value, fg = f_lang.value, fy = f_year.value, fp = f_pov.value;
  layer.clearLayers(); let n = 0;
  for (const r of D){
    if (fl && !r.labels.includes(fl)) continue;
    if (fg && r.lang !== fg) continue;
    if (fy && String(r.year) !== fy) continue;
    if (fp && r.pov !== fp) continue;
    n++;
    L.circleMarker([r.lat, r.lon], {radius: 5, color: "#fff", weight: 1, fillColor: COLORS[r.main] || GREY, fillOpacity: .85})
      .bindPopup(popup(r), {maxWidth: 320}).addTo(layer);
  }
  document.getElementById("count").textContent = n + " / " + D.length + " signalements";
}
for (const id of ["f_label","f_lang","f_year","f_pov"]) document.getElementById(id).addEventListener("change", draw);
const lg = L.control({position: "bottomright"});
lg.onAdd = () => { const d = L.DomUtil.create("div", "legend");
  d.innerHTML = "<b>Thème principal</b><br>" + Object.entries(COLORS).map(([k,c]) => `<span class="sw" style="background:${c}"></span>${LABELS[k]}`).join("<br>")
   + `<br><span class="sw" style="background:${GREY}"></span>Autres thèmes ou aucun`; return d; };
lg.addTo(map);
draw();
</script></body></html>
"""


def write_map(d: pd.DataFrame) -> None:
    recs = []
    for i, r in d.iterrows():
        recs.append({"id": int(i), "lat": round(float(r.lat), 5), "lon": round(float(r.lon), 5),
                     "date": str(r.date_reported)[:10], "year": int(r.year), "lang": r.lang,
                     "type": r.report_type, "menu": " / ".join(str(x) for x in [r.menu_type, r.menu_subtype] if pd.notna(x)),
                     "labels": [c for c in ALL if r[c] == 1],
                     "main": r.theme_principal, "pov": r.point_de_vue, "why": r.justification})
    years = sorted(d["year"].unique())
    page = (MAP_HTML.replace("__DATA__", json.dumps(recs, ensure_ascii=False))
            .replace("__LABELS__", json.dumps(NAMES_FR, ensure_ascii=False))
            .replace("__LABEL_OPTS__", "".join(f'<option value="{c}">{esc(NAMES_FR[c])}</option>' for c in ALL))
            .replace("__YEAR_OPTS__", "".join(f'<option value="{y}">{y}</option>' for y in years))
            .replace("__C1__", C1).replace("__C2__", C2).replace("__C3__", C3).replace("__GREY__", GREY))
    (ROOT / "outputs" / "map.html").write_text(page, encoding="utf-8")


# ---------------------------------------------------------------- site fragment
def table(df: pd.DataFrame, fmt=lambda v: v, index_name: str = "") -> str:
    h = "".join(f'<th class="num">{esc(c)}</th>' for c in df.columns)
    rows = ""
    for i, r in df.iterrows():
        cells = "".join(f'<td class="num">{esc(fmt(v))}</td>' for v in r)
        rows += f"<tr><td>{esc(i)}</td>{cells}</tr>"
    return f"<table><thead><tr><th>{esc(index_name)}</th>{h}</tr></thead><tbody>{rows}</tbody></table>"


def num(v) -> str:
    if isinstance(v, float) and np.isnan(v):
        return "n.d."
    return f"{v:.0f}" if float(v).is_integer() else f"{v:.1f}"


def site(d, t, lc, fy, fc, pov, stt, drift, sc) -> None:
    o = []
    o.append(f"<p><strong>{len(d):,} reports labelled</strong> by Claude Opus 5.5 helper agents (46 batches, zero-shot, "
             "same codebook and instructions as the step 5 test). No report is missing or invalid.</p>")
    o.append("<h4>Main-theme shares: paper vs menus vs model</h4>"
             "<p>Pedestrian viewpoint only for the paper and the model rows marked <em>piétons</em> (the paper excluded other viewpoints); "
             "% of reports with a main theme. <em>n.d.</em> = not given in the paper.</p>")
    o.append(table(t.rename(index=lambda x: NAMES_FR.get(x, x)), num, "Thème"))
    o.append("<img src='../outputs/figures/step6_theme_shares.png' alt='Bar chart of main-theme shares: paper, menus, model'>")
    o.append("<h4>The 11 labels: model vs menus</h4><p><em>model_any</em> = label ticked (several per report); "
             "<em>model_main</em> = main theme; <em>menus</em> = step 2 menu mapping (one theme per report; flags from the menu rules).</p>")
    o.append(table(lc.rename(index=lambda x: NAMES_FR.get(x, x)), num, "Label"))
    o.append("<h4>The 3 PhD flags by year and by city</h4><p>Each cell: model / menus.</p>")
    for df, name in [(fy, "Year"), (fc, "City")]:
        short = pd.DataFrame({"reports": df["reports"]})
        for f in FLAGS:
            short[NAMES_FR[f]] = [f"{a} / {b}" for a, b in zip(df[f"{f}_model"], df[f"{f}_menus"])]
        o.append(table(short, str, name))
    o.append("<img src='../outputs/figures/step6_montreal_flags.png' alt='Three maps of Montréal, one per PhD flag'>")
    o.append("<h4>Viewpoint</h4>" + table(pov, num, "Point de vue"))
    o.append("<h4>Street type within 15 m (OSM), pedestrian reports by main theme</h4>"
             "<p>Montréal island and Québec + Lévis. Highest class within 15 m (highway &gt; major &gt; collector &gt; minor &gt; paths/other). "
             "Row % within each city and theme.</p>" + stt)
    o.append("<h4>Interactive map</h4><p>Filters for the 11 labels, language, year and viewpoint. Popups show the menus, "
             "the labels, the viewpoint and Claude's justification (no description text). <a href='../outputs/map.html'>Open full screen</a>.</p>"
             "<iframe src='../outputs/map.html' style='width:100%;height:560px;border:1px solid #e3e6ea;border-radius:6px'></iframe>")
    o.append("<h4>Drift check on the 199 gold reports</h4><p>Agreement between this run and the step 5 run "
             "(same agents, same prompt, labelled again inside other batches):</p>")
    dr = drift.copy()
    dr["agreement"] = [f"{v:.0%}" for v in dr["agreement"]]
    for c in ["step5_positives", "step6_positives"]:
        dr[c] = ["–" if pd.isna(v) else f"{v:.0f}" for v in dr[c]]
    o.append(table(dr.rename(index=lambda x: NAMES_FR.get(x, x)), str, "Label"))
    s = sc.copy()
    for k in ["themes_macro_f1", "flags_macro_f1", "main_theme_acc", "viewpoint_acc"]:
        s[k] = [f"{v:.2f} [{lo:.2f}, {hi:.2f}]" for v, (lo, hi) in zip(s[k], s[k + "_ci"])]
    s = s[["n", "themes_macro_f1", "flags_macro_f1", "main_theme_acc", "viewpoint_acc"]]
    o.append("<p>Scores on the locked test set without #3052/#3602 (n=72), bootstrap 95% CI:</p>" + table(s, str, "Run"))
    SITE.write_text("\n".join(o), encoding="utf-8")


def street_table(d: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    ped = d[(d.point_de_vue == "pieton") & d.city.isin([MTL, QC]) & d.theme_principal.isin(THEMES)]
    cls = ["highway", "major", "collector", "minor", "paths/other", "none"]
    ct = pd.crosstab([ped.city, ped.theme_principal], ped.street_type).reindex(columns=cls, fill_value=0)
    ct["n"] = ct.sum(axis=1)
    tot = pd.crosstab(ped.city, ped.street_type).reindex(columns=cls, fill_value=0)
    tot["n"] = tot.sum(axis=1)
    htmls = []
    for city in [MTL, QC]:
        c = ct.loc[city]
        c = c[c["n"] >= 10]                       # small cells hidden
        c.loc["Tous les thèmes"] = tot.loc[city]
        pctab = c[cls].div(c["n"], axis=0).mul(100).round(0)
        pctab["n"] = c["n"]
        htmls.append(f"<p><strong>{esc(city)}</strong> (themes with n ≥ 10)</p>" + table(pctab.rename(index=lambda x: NAMES_FR.get(x, x)), num, "Thème principal"))
    return ct, "".join(htmls)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    d = load_all()
    t = theme_shares(d)
    lc = label_counts(d)
    fy, fc = flags_by(d, "year"), flags_by(d, "city")
    pov = d["point_de_vue"].value_counts().to_frame("reports")
    pov["%"] = (pov["reports"] / len(d) * 100).round(1)
    ct, stt = street_table(d)
    drift, sc = drift_and_scores(d)
    for name, df in [("theme_shares", t), ("label_counts", lc), ("flags_by_year", fy), ("flags_by_city", fc),
                     ("viewpoint", pov), ("street_type_by_theme", ct), ("drift_gold", drift), ("test_scores", sc)]:
        df.to_csv(OUT / f"{name}.csv", encoding="utf-8")
    fig_shares(t)
    fig_montreal(d)
    write_map(d)
    site(d, t, lc, fy, fc, pov, stt, drift, sc)
    print(t.to_string())
    print(lc.to_string())
    print(pov.to_string())
    print(drift.to_string())
    print(sc.drop(columns=[c for c in sc.columns if c.endswith("_ci")]).to_string())


if __name__ == "__main__":
    main()
