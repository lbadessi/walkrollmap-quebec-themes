"""Step 5b (L4, as run): Claude labels reports through Claude Code helper agents (no API credits).

Each helper agent starts with an empty context, reads docs/codebook_fr.md and one batch file of
reports (id, report type, menus, description; no labels, no split), and writes one JSON line
per report. Same instructions and output schema as src/step5_llm.py (the API version, kept for
reproduction with an API key). Zero-shot: no prompt tuning on dev, so all gold reports can be
scored; the locked test set stays the headline.

  python -m src.step5_agent prep    [--ids gold|all] [--batch 50]   -> cache/agent_llm/<run>/batch_XX.json
  python -m src.step5_agent collect [--run gold]                     -> outputs/predictions/L4_claude_agent.csv
"""
from __future__ import annotations

import argparse
import json

import pandas as pd

from src.step5_common import ALL, POV, ROOT, SEED, THEMES, load_gold, load_reports, save_pred
from src.step5_llm import SCHEMA, to_pred

BASE = ROOT / "cache" / "agent_llm"   # gitignored: holds descriptions


def prep(run: str, ids, batch: int) -> None:
    rep = load_reports()
    ids = pd.Series(list(ids)).sample(frac=1, random_state=SEED).tolist()   # mix dev/test/languages
    d = BASE / run
    d.mkdir(parents=True, exist_ok=True)
    for k in range(0, len(ids), batch):
        rows = [{"id": int(i), "type_signalement": rep.at[i, "report_type"],
                 "menu_type": rep.at[i, "menu_type"], "menu_sous_type": rep.at[i, "menu_subtype"],
                 "description": rep.at[i, "description"]} for i in ids[k:k + batch]]
        (d / f"batch_{k // batch + 1:02d}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(ids)} reports -> {d} ({-(-len(ids) // batch)} batches)")


def check(lab: dict) -> str | None:
    for c in ALL:
        if not isinstance(lab.get(c), bool):
            return f"{c} not boolean"
    if lab.get("theme_principal") not in THEMES + ["aucun"]:
        return "bad theme_principal"
    if lab.get("point_de_vue") not in POV:
        return "bad point_de_vue"
    if not isinstance(lab.get("justification"), str):
        return "no justification"
    extra = set(lab) - set(SCHEMA["properties"]) - {"id"}
    return f"extra keys {extra}" if extra else None


def collect(run: str, name: str) -> None:
    d = BASE / run
    expected = {r["id"] for f in d.glob("batch_*.json") for r in json.loads(f.read_text(encoding="utf-8"))}
    results, problems = {}, []
    for f in sorted(d.glob("out_*.jsonl")):
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                lab = json.loads(line)
            except json.JSONDecodeError:
                problems.append(f"{f.name}:{n} invalid JSON")
                continue
            err = check(lab)
            if err:
                problems.append(f"{f.name}:{n} id {lab.get('id')}: {err}")
                continue
            results[int(lab["id"])] = {"labels": lab}
    missing = sorted(expected - set(results))
    unexpected = sorted(set(results) - expected)
    pred = to_pred(results)
    save_pred(name, pred)
    pred[["justification"]].rename_axis("id").to_csv(ROOT / "cache" / f"{name}_justifications.csv", encoding="utf-8")
    print(f"{len(results)} valid of {len(expected)} expected; missing {len(missing)} {missing[:20]}; "
          f"unexpected {unexpected}; problems {len(problems)}")
    for p in problems[:20]:
        print("  ", p)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prep", "collect"])
    ap.add_argument("--run", default="gold")
    ap.add_argument("--ids", choices=["gold", "all"], default="gold")
    ap.add_argument("--batch", type=int, default=50)
    ap.add_argument("--name", default="L4_claude_agent")
    a = ap.parse_args()
    if a.cmd == "prep":
        ids = load_gold().index if a.ids == "gold" else load_reports().index
        prep(a.run, ids, a.batch)
    else:
        collect(a.run, a.name)


if __name__ == "__main__":
    main()
