"""Step 4b: local labelling tool (standard library only).

Serves src/label_tool.html on http://127.0.0.1:8765 and saves every label straight to
data/labels/gold.csv (or gold_relabel.csv in relabel mode). Only this computer can reach
it (bound to 127.0.0.1). The map tiles come from OpenStreetMap, so the browser needs internet
for the map; everything else works offline.

Run:  python -m src.step4_label_tool            then open http://127.0.0.1:8765
      python -m src.step4_label_tool --labels-dir <folder>   (to test without touching real labels)

Relabel mode (intra-coder agreement) opens 7 days after the last of the 50 relabel
reports was labelled the first time. Previous labels are never shown in relabel mode.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "quebec_reports.csv"
CODEBOOK = ROOT / "docs" / "codebook_fr.md"
PAGE = Path(__file__).with_name("label_tool.html")

THEMES = ["vitesse_volume_auto", "traversees", "navigation_connectivite", "autres_usagers",
          "confort_personnel", "securite_personnelle", "qualite_trottoirs", "meteo"]
FLAGS = ["aide_mobilite", "entretien_hiver", "conflit_usagers_vulnerables"]
POV = ["pieton", "cycliste", "conducteur", "indetermine"]
COLUMNS = (["id"] + THEMES + FLAGS +
           ["theme_principal", "point_de_vue", "incertain", "commentaire", "codeur", "date_etiquetage",
            "version_livre_codes"])
RELABEL_DELAY = timedelta(days=7)


def codebook_version() -> str:
    m = re.search(r"\*\*Version :\*\*\s*([^\s(]+)", CODEBOOK.read_text(encoding="utf-8"))
    return m.group(1) if m else "?"


class Store:
    def __init__(self, labels_dir: Path, coder: str):
        self.dir = labels_dir
        self.coder = coder
        sample_dir = ROOT / "data" / "labels"
        self.sample = pd.read_csv(sample_dir / "sample.csv")
        self.relabel_ids = set(pd.read_csv(sample_dir / "relabel_ids.csv")["id"])
        df = pd.read_csv(DATA, encoding="utf-8").set_index("id")
        cols = ["description", "report_type", "menu_type", "menu_subtype", "date_event", "date_reported",
                "municipality", "lang", "lon", "lat"]
        rows = df.loc[self.sample["id"], cols].reset_index()
        rows = rows.astype(object).where(rows.notna(), "")
        self.items = {int(r["id"]): r for r in rows.to_dict("records")}
        self.order = [int(i) for i in self.sample["id"]]

    def path(self, mode: str) -> Path:
        return self.dir / ("gold.csv" if mode == "gold" else "gold_relabel.csv")

    def read(self, mode: str) -> dict[int, dict]:
        p = self.path(mode)
        if not p.exists():
            return {}
        with p.open(encoding="utf-8", newline="") as f:
            return {int(r["id"]): r for r in csv.DictReader(f)}

    def write(self, mode: str, labels: dict[int, dict]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        p = self.path(mode)
        tmp = p.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            w.writeheader()
            for i in self.order:
                if i in labels:
                    w.writerow({c: labels[i].get(c, "") for c in COLUMNS})
        os.replace(tmp, p)   # atomic: a crash never leaves a half-written file

    def relabel_status(self) -> tuple[bool, str]:
        gold = self.read("gold")
        missing = [i for i in self.relabel_ids if i not in gold]
        if missing:
            return False, f"Le réétiquetage s'ouvrira 7 jours après l'étiquetage des 50 signalements concernés ({len(missing)} restent à faire)."
        last = max(datetime.fromisoformat(gold[i]["date_etiquetage"]) for i in self.relabel_ids)
        opens = last + RELABEL_DELAY
        if datetime.now() < opens:
            return False, f"Le réétiquetage s'ouvre le {opens:%Y-%m-%d à %H:%M} (7 jours après le dernier étiquetage)."
        return True, ""

    def review(self) -> tuple[dict[int, str], set[int]]:
        """Review list (from src.step4_review) and the ids already re-saved since the snapshot."""
        p = self.dir / "review_ids.csv"
        if not p.exists():
            return {}, set()
        with p.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        reasons = {int(r["id"]): r["raison"] for r in rows}
        made = {int(r["id"]): r.get("cree_le", "") for r in rows}
        gold = self.read("gold")
        # re-checked = saved again after the review list was made (ISO timestamps compare as text)
        done = {i for i in reasons if i in gold and made[i] and gold[i]["date_etiquetage"] > made[i]}
        return reasons, done

    def state(self, mode: str) -> dict:
        reasons, reviewed = self.review()
        if mode == "review":
            ids = [i for i in self.order if i in reasons]
            open_, msg = (True, "") if ids else (False, "Aucune liste de vérification : lancer python -m src.step4_review.")
        elif mode == "gold":
            ids, open_, msg = self.order, True, ""
        else:
            ids = [i for i in self.order if i in self.relabel_ids]
            open_, msg = self.relabel_status()
        return {"mode": mode, "open": open_, "message": msg, "codebook_version": codebook_version(),
                "items": [self.items[i] for i in ids] if open_ else [],
                "labels": self.read("relabel" if mode == "relabel" else "gold") if open_ else {},
                "reasons": {str(k): v for k, v in reasons.items()}, "reviewed": sorted(reviewed),
                "themes": THEMES, "flags": FLAGS, "pov": POV}

    def save(self, payload: dict) -> dict:
        mode = payload.get("mode")
        if mode == "review":   # re-checking a first label: it is saved over the gold label
            mode = "gold"
        if mode not in ("gold", "relabel"):
            raise ValueError("mode inconnu")
        if mode == "relabel" and not self.relabel_status()[0]:
            raise ValueError("le réétiquetage n'est pas encore ouvert")
        i = int(payload["id"])
        if i not in self.items or (mode == "relabel" and i not in self.relabel_ids):
            raise ValueError(f"id {i} hors échantillon")
        row = {"id": i}
        for c in THEMES + FLAGS:
            v = int(payload.get(c, 0))
            if v not in (0, 1):
                raise ValueError(f"{c} doit valoir 0 ou 1")
            row[c] = v
        ticked = [t for t in THEMES if row[t] == 1]
        tp = payload.get("theme_principal", "")
        if ticked and tp not in ticked:
            raise ValueError("le thème principal doit être un des thèmes cochés")
        if not ticked and tp != "aucun":
            raise ValueError("aucun thème coché : le thème principal doit être « aucun »")
        if payload.get("point_de_vue") not in POV:
            raise ValueError("choisir un point de vue")
        row.update(theme_principal=tp, point_de_vue=payload["point_de_vue"],
                   incertain=int(bool(payload.get("incertain"))),
                   commentaire=str(payload.get("commentaire", "")).strip()[:500],
                   codeur=self.coder, date_etiquetage=datetime.now().isoformat(timespec="seconds"),
                   version_livre_codes=codebook_version())
        labels = self.read(mode)
        labels[i] = row
        self.write(mode, labels)
        return {"ok": True, "n": len(labels)}


def make_handler(store: Store):
    class H(BaseHTTPRequestHandler):
        def send(self, code: int, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path in ("/", "/index.html"):
                self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif url.path == "/codebook":
                self.send(200, CODEBOOK.read_bytes(), "text/plain; charset=utf-8")
            elif url.path == "/api/state":
                q = parse_qs(url.query).get("mode", ["gold"])[0]
                mode = q if q in ("gold", "relabel", "review") else "gold"
                self.send(200, json.dumps(store.state(mode), ensure_ascii=False, default=str).encode("utf-8"),
                          "application/json; charset=utf-8")
            else:
                self.send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path != "/api/save":
                return self.send(404, b"not found", "text/plain")
            try:
                n = int(self.headers.get("Content-Length", 0))
                res = store.save(json.loads(self.rfile.read(n).decode("utf-8")))
                self.send(200, json.dumps(res).encode(), "application/json")
            except (ValueError, KeyError) as e:
                self.send(400, json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"),
                          "application/json; charset=utf-8")

        def log_message(self, *a):  # keep the console quiet
            pass
    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--labels-dir", type=Path, default=ROOT / "data" / "labels")
    ap.add_argument("--coder", default="Salmane")
    a = ap.parse_args()
    store = Store(a.labels_dir, a.coder)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(store))
    print(f"Labelling tool: http://127.0.0.1:{a.port}   (labels saved in {a.labels_dir})   Ctrl+C to stop")
    srv.serve_forever()


if __name__ == "__main__":
    main()
