"""Step 5b (L4): Claude classifies each report with the French codebook in the prompt.

- Model claude-opus-5-5, adaptive thinking, effort set by --effort (default low: a short
  classification task). Temperature cannot be set on this model (the API rejects it), so
  reproducibility comes from the disk cache: every response is stored under
  cache/llm/<prompt_version>/<id>.json and never requested twice.
- Structured output (JSON schema): 11 labels, theme_principal, point_de_vue, justification.
- The system prompt (instructions + codebook [+ few-shot examples]) is identical for every
  report and is prompt-cached, so only the first call pays for it in full.
- Refusal fallback: server-side `fallbacks: "default"`; the model that answered is logged.
- Few-shot examples come from DEV only, and those reports are excluded when scoring.

Credentials: the SDK reads ANTHROPIC_API_KEY or an `ant auth login` profile. If a `.env`
file exists in the repo root, its ANTHROPIC_API_KEY line is loaded (the file is gitignored;
the key is never printed or written anywhere else).

Run:  python -m src.step5_llm --variant zs --split dev       (tuning)
      python -m src.step5_llm --variant fs --split test      (final, once)
      python -m src.step5_llm --estimate                     (token/cost estimate, no API call)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from src.step5_common import ALL, FLAGS, POV, ROOT, SEED, THEMES, load_gold, load_reports, save_pred

MODEL = "claude-opus-5-5"
PRICE = {"in": 4.00, "out": 20.00, "cache_write": 5.00, "cache_read": 0.20}  # $ per 1M tokens (skill table, 2026-11-03)
PROMPT_VERSION = "v1"
CACHE = ROOT / "cache" / "llm"
LOG = ROOT / "outputs" / "llm_runs.csv"
CODEBOOK = ROOT / "docs" / "codebook_fr.md"

SCHEMA = {
    "type": "object",
    "properties": {
        **{c: {"type": "boolean"} for c in ALL},
        "theme_principal": {"type": "string", "enum": THEMES + ["aucun"]},
        "point_de_vue": {"type": "string", "enum": POV},
        "justification": {"type": "string"},
    },
    "required": ALL + ["theme_principal", "point_de_vue", "justification"],
    "additionalProperties": False,
}

INSTRUCTIONS = """Tu codes des signalements de la plateforme OnMarcheOnRoule (Québec) selon le livre de codes ci-dessous, exactement comme le ferait la codeuse humaine qui l'a écrit.

Pour chaque signalement, tu reçois le type de signalement, les menus choisis par la personne (type et sous-type) et la description libre. Applique toutes les règles du livre de codes, en particulier :
- la description l'emporte sur les menus ;
- un thème n'est coché que s'il est un problème exprimé, pas un simple contexte ;
- plusieurs thèmes peuvent être cochés ; les 3 indicateurs sont indépendants des thèmes ;
- `theme_principal` doit être un des thèmes cochés (ou `aucun` si aucun thème n'est coché), choisi selon la règle du §5 ;
- `point_de_vue` selon le §6.

Réponds avec le JSON demandé. `justification` : une phrase en français, sans recopier la description.

=== LIVRE DE CODES ===
"""


def load_env_key() -> None:
    env = ROOT / ".env"
    if "ANTHROPIC_API_KEY" in os.environ or not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        k, _, v = line.partition("=")
        if k.strip() == "ANTHROPIC_API_KEY" and v.strip():
            os.environ["ANTHROPIC_API_KEY"] = v.strip().strip('"').strip("'")


def report_block(r: pd.Series) -> str:
    return (f"Type de signalement : {r['report_type']}\n"
            f"Menu (type) : {r['menu_type']}\nMenu (sous-type) : {r['menu_subtype']}\n"
            f"Description :\n{r['description']}")


def fewshot_ids(gold: pd.DataFrame) -> list[int]:
    """One DEV example per label (themes then flags), chosen at random among dev positives,
    plus one English report; no report used twice."""
    dev = gold[gold["split"] == "dev"].sample(frac=1, random_state=SEED)
    chosen: list[int] = []
    for c in ALL:
        pos = [i for i in dev.index[dev[c] == 1] if i not in chosen]
        if pos:
            chosen.append(int(pos[0]))
    en = [i for i in dev.index[dev["lang"] == "en"] if i not in chosen]
    if en:
        chosen.append(int(en[0]))
    return chosen


def system_prompt(variant: str, rep: pd.DataFrame, gold: pd.DataFrame) -> str:
    s = INSTRUCTIONS + CODEBOOK.read_text(encoding="utf-8")
    if variant == "fs":
        s += "\n\n=== EXEMPLES CODÉS PAR LA CODEUSE ===\n"
        for i in fewshot_ids(gold):
            lab = {c: bool(gold.at[i, c]) for c in ALL}
            lab["theme_principal"] = gold.at[i, "theme_principal"]
            lab["point_de_vue"] = gold.at[i, "point_de_vue"]
            s += f"\n--- Signalement #{i} ---\n{report_block(rep.loc[i])}\nCodage : {json.dumps(lab, ensure_ascii=False)}\n"
    return s


def classify(client, system: str, r: pd.Series, effort: str) -> dict:
    t0 = time.time()
    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral", "ttl": "1h"}}],
        messages=[{"role": "user", "content": report_block(r)}],
        thinking={"type": "adaptive"},
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": SCHEMA}},
    )
    u = resp.usage
    out = {"model": resp.model, "stop_reason": resp.stop_reason, "seconds": round(time.time() - t0, 1),
           "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
           "cache_read": u.cache_read_input_tokens or 0, "cache_write": u.cache_creation_input_tokens or 0}
    if resp.stop_reason != "end_turn":
        out["error"] = f"stop_reason={resp.stop_reason}"
        return out
    text = next(b.text for b in resp.content if b.type == "text")
    out["labels"] = json.loads(text)
    return out


def cost(d: dict) -> float:
    return (d["input_tokens"] * PRICE["in"] + d["output_tokens"] * PRICE["out"]
            + d["cache_read"] * PRICE["cache_read"] + d["cache_write"] * PRICE["cache_write"]) / 1e6


def to_pred(results: dict[int, dict]) -> pd.DataFrame:
    rows = {}
    for i, d in results.items():
        lab = d.get("labels")
        if lab is None:
            continue
        row = {c: int(bool(lab[c])) for c in ALL}
        tp = lab["theme_principal"]
        ticked = [t for t in THEMES if row[t]]
        # keep the output consistent with the codebook rule (main theme must be ticked)
        row["theme_principal"] = tp if (tp in ticked or (tp == "aucun" and not ticked)) else (ticked[0] if ticked else "aucun")
        row["point_de_vue"] = lab["point_de_vue"]
        row["justification"] = lab["justification"]
        rows[i] = row
    return pd.DataFrame.from_dict(rows, orient="index")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=["zs", "fs"], default="zs")
    ap.add_argument("--split", choices=["dev", "test", "gold"], default="dev")
    ap.add_argument("--effort", choices=["low", "medium", "high"], default="low")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="only the first N reports (smoke test)")
    ap.add_argument("--estimate", action="store_true")
    a = ap.parse_args()

    rep, gold = load_reports(), load_gold()
    system = system_prompt(a.variant, rep, gold)
    ids = list(gold.index if a.split == "gold" else gold.index[gold["split"] == a.split])
    if a.variant == "fs":
        ex = set(fewshot_ids(gold))
        ids = [i for i in ids if i not in ex]
    if a.limit:
        ids = ids[: a.limit]
    version = f"{PROMPT_VERSION}_{a.variant}_{a.effort}"
    cdir = CACHE / version
    cdir.mkdir(parents=True, exist_ok=True)

    if a.estimate:
        sys_tok = len(system) / 3.2
        user_tok = sum(len(report_block(rep.loc[i])) for i in ids) / 3.2 / max(len(ids), 1)
        n, out_tok = len(ids), 600
        est = (sys_tok * PRICE["cache_write"] + (n - 1) * sys_tok * PRICE["cache_read"]
               + n * user_tok * PRICE["in"] + n * out_tok * PRICE["out"]) / 1e6
        print(f"{version}: {n} reports, system ~{sys_tok:,.0f} tok, report ~{user_tok:,.0f} tok, "
              f"output ~{out_tok} tok (assumed) -> ~${est:.2f}")
        return

    load_env_key()
    import anthropic
    client = anthropic.Anthropic(max_retries=4)

    results: dict[int, dict] = {}
    todo = []
    for i in ids:
        f = cdir / f"{i}.json"
        if f.exists():
            results[i] = json.loads(f.read_text(encoding="utf-8"))
        else:
            todo.append(i)
    print(f"{version}: {len(ids)} reports, {len(ids) - len(todo)} cached, {len(todo)} to request")

    def run(i: int) -> tuple[int, dict]:
        d = classify(client, system, rep.loc[i], a.effort)
        if "labels" in d:
            (cdir / f"{i}.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        return i, d

    t0 = time.time()
    new: dict[int, dict] = {}
    try:
        if todo:   # first call alone, so the prompt cache is written once before the parallel calls
            i, d = run(todo[0])
            new[i] = d
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            futs = [ex.submit(run, i) for i in todo[1:]]
            for k, fu in enumerate(as_completed(futs), 2):
                i, d = fu.result()
                new[i] = d
                if k % 20 == 0:
                    print(f"  {k}/{len(todo)}  ${sum(cost(x) for x in new.values()):.2f}")
    except anthropic.AuthenticationError:
        sys.exit("No valid credentials: run `ant auth login` or set ANTHROPIC_API_KEY (see README).")
    results.update(new)

    failed = [i for i, d in new.items() if "labels" not in d]
    fallback = [i for i, d in new.items() if d.get("model") and d["model"] != MODEL]
    spent = sum(cost(d) for d in new.values())
    print(f"done in {time.time() - t0:.0f}s, new cost ${spent:.2f}, failed {len(failed)} {failed[:10]}, "
          f"answered by a fallback model {len(fallback)}")
    if new:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        row = pd.DataFrame([{"date": time.strftime("%Y-%m-%d %H:%M"), "version": version, "split": a.split,
                             "n_requested": len(new), "n_failed": len(failed), "n_fallback": len(fallback),
                             "seconds": round(time.time() - t0), "cost_usd": round(spent, 4),
                             "input_tokens": sum(d["input_tokens"] for d in new.values()),
                             "output_tokens": sum(d["output_tokens"] for d in new.values()),
                             "cache_read": sum(d["cache_read"] for d in new.values())}])
        row.to_csv(LOG, mode="a", header=not LOG.exists(), index=False, encoding="utf-8")

    # merge into the prediction file for this version (dev and test runs accumulate)
    name = f"L4_llm_{a.variant}_{a.effort}"
    pred = to_pred(results)
    pf = ROOT / "outputs" / "predictions" / f"{name}.csv"
    if pf.exists():
        old = pd.read_csv(pf, encoding="utf-8").set_index("id")
        pred = pd.concat([old.drop(index=pred.index, errors="ignore"), pred])
    pred = pred.loc[~pred.index.duplicated(keep="last")]
    save_pred(name, pred)
    pred[["justification"]].rename_axis("id").to_csv(ROOT / "cache" / f"{name}_justifications.csv", encoding="utf-8")
    print(f"predictions -> outputs/predictions/{name}.csv ({len(pred)} reports)")


if __name__ == "__main__":
    main()
