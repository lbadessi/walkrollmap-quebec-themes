"""Step 1: download and freeze the OnMarcheOnRoule / WalkRollMap open data (+ BikeMaps).

Calls the three public endpoints once each with rows=5000 (everything in one page),
saves the raw bytes unchanged with the download date in the filename, checks that the
number of features equals the API's totalCount, and writes data/raw/MANIFEST.json
(URL, UTC timestamp, row counts, SHA-256 of each file).

Run:  python -m src.step1_download            (add --no-bikemaps to skip BikeMaps)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "MANIFEST.json"

OMOR_BASE = "https://onmarcheonroule.org/api"
OMOR_ENDPOINTS = ["hazard", "amenity", "incident"]
BIKEMAPS_URL = "https://bikemaps.org/incidents.json"
HEADERS = {"User-Agent": "onmarcheonroule-themes research pilot (python-requests)"}
TIMEOUT = 120


def fetch(url: str, params: dict | None = None) -> requests.Response:
    r = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return r


def save(content: bytes, name: str) -> tuple[Path, str]:
    path = RAW / name
    path.write_bytes(content)
    return path, hashlib.sha256(content).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-bikemaps", action="store_true")
    args = ap.parse_args(argv)

    RAW.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%d")
    files = []

    for ep in OMOR_ENDPOINTS:
        params = {"rows": 5000, "page": 1}
        try:
            r = fetch(f"{OMOR_BASE}/{ep}", params)
        except requests.RequestException as e:
            print(f"ERROR fetching {ep}: {e}\nThe host may be blocked on this network; stopping.")
            return 1
        data = r.json()
        n, total = len(data["features"]), data.get("totalCount")
        if total is not None and n != total:
            print(f"ERROR {ep}: got {n} features but totalCount={total}; rows=5000 no longer covers all.")
            return 1
        path, sha = save(r.content, f"omor_{ep}_{stamp}.json")
        files.append({
            "source": "OnMarcheOnRoule / WalkRollMap open API (Apache 2.0)",
            "url": r.url, "file": path.name, "rows": n, "total_count": total,
            "bytes": len(r.content), "sha256": sha,
        })
        print(f"{ep:9s} {n:5d} rows  -> {path.name}")

    if not args.no_bikemaps:
        try:
            r = fetch(BIKEMAPS_URL)
            n = len(r.json())
            path, sha = save(r.content, f"bikemaps_incidents_{stamp}.json")
            files.append({
                "source": "BikeMaps.org public incidents", "url": BIKEMAPS_URL,
                "file": path.name, "rows": n, "total_count": None,
                "bytes": len(r.content), "sha256": sha,
            })
            print(f"bikemaps  {n:5d} rows  -> {path.name}")
        except requests.RequestException as e:
            print(f"WARNING BikeMaps not downloaded: {e}")

    manifest = {
        "downloaded_at_utc": now.isoformat(timespec="seconds"),
        "crs_note": "OnMarcheOnRoule coordinates are EPSG:3857; BikeMaps are EPSG:4326.",
        "files": files,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Manifest -> {MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
