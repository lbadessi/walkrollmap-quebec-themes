"""Step 6: OpenStreetMap street type within 15 m of each report (Montréal island and Québec + Lévis).

Classes as in Ferster et al. (2025):
  motorway/trunk -> highway ; primary/secondary -> major ; tertiary -> collector ;
  residential/living_street -> minor ; every other highway=* way -> paths/other.
The *_link variants go with their parent class.
When several ways lie within 15 m (typically at intersections), the report gets the
highest class present (highway > major > collector > minor > paths/other); "none" if no way
lies within 15 m.

OSM ways come from the Overpass API (way[highway] within 40 m of the reports, queried in chunks
of 100 reports; distances are then measured locally in UTM). Cached in cache/osm/ (gitignored).
osmnx (named in the brief) does not import on Python 3.14.1 (networkx dataclass bug), so the
same Overpass query is made with requests.

  python -m src.step6_streets   -> outputs/step6/street_type.csv  (id, city, street_type)
"""
from __future__ import annotations

import json
import time

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import LineString

from src.step5_common import ROOT, load_reports

CITIES = {"Montréal (île)": "montreal", "Québec (+ Lévis)": "quebec"}
ORDER = ["highway", "major", "collector", "minor", "paths/other"]
CLASS = {"motorway": "highway", "trunk": "highway", "primary": "major", "secondary": "major",
         "tertiary": "collector", "residential": "minor", "living_street": "minor"}
OVERPASS = "https://overpass-api.de/api/interpreter"
CACHE = ROOT / "cache" / "osm"
OUT = ROOT / "outputs" / "step6"


def street_class(h: str) -> str:
    return CLASS.get(h.removesuffix("_link"), "paths/other")


def fetch(name: str, r: pd.DataFrame) -> list[dict]:
    f = CACHE / f"{name}_ways.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    ways: dict[int, dict] = {}
    pts = list(zip(r["lat"], r["lon"]))
    for k in range(0, len(pts), 100):
        body = "".join(f"way[highway](around:40,{la:.6f},{lo:.6f});" for la, lo in pts[k:k + 100])
        q = f"[out:json][timeout:180];({body});out tags geom;"
        for attempt in range(4):
            resp = requests.post(OVERPASS, data={"data": q}, timeout=300,
                                 headers={"User-Agent": "onmarcheonroule-themes research pilot"})
            if resp.status_code == 200:
                break
            time.sleep(20 * (attempt + 1))
        resp.raise_for_status()
        for e in resp.json()["elements"]:
            ways[e["id"]] = {"id": e["id"], "highway": e["tags"].get("highway", ""),
                             "coords": [(g["lon"], g["lat"]) for g in e.get("geometry", [])]}
        print(f"  {name}: {min(k + 100, len(pts))}/{len(pts)} reports, {len(ways)} ways")
        time.sleep(2)
    CACHE.mkdir(parents=True, exist_ok=True)
    out = list(ways.values())
    f.write_text(json.dumps(out), encoding="utf-8")
    return out


def main() -> None:
    rep = load_reports()
    rows = []
    for city, name in CITIES.items():
        r = rep[rep["city"] == city]
        pts = gpd.GeoDataFrame(index=r.index, geometry=gpd.points_from_xy(r["lon"], r["lat"]), crs=4326)
        utm = pts.estimate_utm_crs()
        raw = [w for w in fetch(name, r) if len(w["coords"]) >= 2]
        w = gpd.GeoDataFrame({"cls": [street_class(x["highway"]) for x in raw]},
                             geometry=[LineString(x["coords"]) for x in raw], crs=4326).to_crs(utm)
        near = gpd.sjoin(pts.to_crs(utm).buffer(15).to_frame("geometry"), w, predicate="intersects")
        best = near["cls"].map(ORDER.index).groupby(level=0).min().map(lambda k: ORDER[k])
        rows += [{"id": i, "city": city, "street_type": best.get(i, "none")} for i in r.index]
        print(f"{city}: {len(r)} reports, {len(w)} OSM ways")
    out = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT / "street_type.csv", index=False, encoding="utf-8")
    print(out.groupby("city")["street_type"].value_counts().unstack(fill_value=0))


if __name__ == "__main__":
    main()
