"""Step 1 summary: read the frozen raw files listed in MANIFEST.json and write the
results HTML fragment for the progress site (site/steps/step1_results.html).

Run:  python -m src.step1_summary
"""
from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "site" / "steps" / "step1_results.html"
TRUNC = 12  # words of description shown on the site (quotes are at most 12 words)


def esc(s) -> str:
    return html.escape(str(s))


def load_omor(fname: str) -> pd.DataFrame:
    d = json.loads((RAW / fname).read_text(encoding="utf-8"))
    df = pd.json_normalize([f["properties"] for f in d["features"]])
    df["x"] = [f["geometry"]["coordinates"][0] for f in d["features"]]
    df["y"] = [f["geometry"]["coordinates"][1] for f in d["features"]]
    return df


def main() -> None:
    man = json.loads((RAW / "MANIFEST.json").read_text(encoding="utf-8"))
    parts = [f"<p>Downloaded {esc(man['downloaded_at_utc'])} (UTC).</p>"]

    rows = ["<tr><th>File</th><th class=num>Rows</th><th class=num>API totalCount</th>"
            "<th class=num>Size (KB)</th><th>SHA-256 (first 12)</th></tr>"]
    for f in man["files"]:
        tc = f["total_count"] if f["total_count"] is not None else "–"
        rows.append(f"<tr><td><code>{esc(f['file'])}</code></td><td class=num>{f['rows']:,}</td>"
                    f"<td class=num>{tc}</td><td class=num>{f['bytes']/1024:,.0f}</td>"
                    f"<td><code>{f['sha256'][:12]}</code></td></tr>")
    parts.append("<table>" + "".join(rows) + "</table>")

    omor = [f for f in man["files"] if f["file"].startswith("omor_")]
    frames, ids = [], {}
    stats = ["<tr><th>Type</th><th class=num>Rows</th><th>Fields</th><th>Reported (first → last)</th>"
             "<th class=num>Empty descriptions</th><th class=num>Median description length</th></tr>"]
    for f in omor:
        df = load_omor(f["file"])
        ep = f["file"].split("_")[1]
        ids[ep] = set(df["id"])
        dr = pd.to_datetime(df["date_reported"], unit="ms")
        empty = (df["description"].fillna("").str.strip() == "").sum()
        fields = [c for c in df.columns if c not in ("x", "y")]
        stats.append(f"<tr><td>{ep}</td><td class=num>{len(df):,}</td><td><code>{esc(', '.join(fields))}</code></td>"
                     f"<td>{dr.min():%Y-%m-%d} → {dr.max():%Y-%m-%d}</td><td class=num>{empty}</td>"
                     f"<td class=num>{int(df['description'].str.len().median())}</td></tr>")
        frames.append((ep, df))
    total = sum(len(df) for _, df in frames)
    parts.append(f"<p><strong>OnMarcheOnRoule total: {total:,} reports</strong> (all of Canada; "
                 "Quebec filtering happens in step 2).</p>")
    parts.append("<table>" + "".join(stats) + "</table>")

    eps = list(ids)
    overlaps = [f"{a}∩{b} = {len(ids[a] & ids[b])}" for i, a in enumerate(eps) for b in eps[i + 1:]]
    parts.append(f"<p>Report IDs shared between endpoints: {esc(', '.join(overlaps))} "
                 "→ <code>id</code> alone is a unique key across the three types.</p>")

    parts.append(f"<p>One example record per type (first record with a non-empty description; "
                 f"description cut to its first {TRUNC} words; coordinates in EPSG:3857):</p>")
    for ep, df in frames:
        rec = df.iloc[0].to_dict()
        words = rec["description"].split()
        rec["description"] = " ".join(words[:TRUNC]) + ("…" if len(words) > TRUNC else "")
        for k in ("date", "date_reported"):
            rec[k] = f"{rec[k]:.0f}  ({pd.to_datetime(rec[k], unit='ms'):%Y-%m-%d %H:%M} UTC)"
        rec["x"], rec["y"] = round(rec["x"], 1), round(rec["y"], 1)
        body = "\n".join(f"{k:15s}: {v}" for k, v in rec.items())
        parts.append(f"<p><strong>{ep}</strong></p><pre><code>{esc(body)}</code></pre>")

    bm = [f for f in man["files"] if f["file"].startswith("bikemaps_")]
    if bm:
        b = json.loads((RAW / bm[0]["file"]).read_text(encoding="utf-8"))
        props = list(b[0]["incident"]["properties"].keys())
        parts.append(f"<p><strong>BikeMaps</strong>: {len(b):,} incidents, list of "
                     f"<code>{{\"incident\": GeoJSON Feature, …weather fields}}</code>, lon/lat EPSG:4326. "
                     f"Properties: <code>{esc(', '.join(props))}</code>.</p>")

    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
