"""Rebuild site/index.html from the per-step summaries in site/steps/stepN.json.

Each step JSON has the keys:
  id (int), title, status ("not_started" | "in_progress" | "done" | "waiting"),
  updated (YYYY-MM-DD), what (str, may contain simple HTML),
  data (list of str), code (list of {file, explanation, snippet}),
  results (str, HTML), decisions (list of str), next (list of str).
Missing step files are shown as "Not started" using the plan below.

Run:  python -m src.site_builder
"""
from __future__ import annotations

import html
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS_DIR = ROOT / "site" / "steps"
OUT = ROOT / "site" / "index.html"

PLAN = {
    0: "Set up the repo",
    1: "Download and freeze the data",
    2: "Clean, filter to Quebec, explore",
    3: "Write the codebook (with Salmane)",
    4: "Gold standard (Salmane labels)",
    5: "Models and evaluation",
    6: "Apply to all Quebec reports and map",
    7: "Write-up and repo",
}

STATUS = {
    "not_started": ("Not started", "s-none"),
    "in_progress": ("In progress", "s-prog"),
    "done": ("Done", "s-done"),
    "waiting": ("Waiting for Salmane", "s-wait"),
}

CSS = """
:root{--ink:#1d232b;--muted:#5d6773;--line:#e3e6ea;--bg:#fbfbfa;--card:#fff;--accent:#1f5f8b}
*{box-sizing:border-box}
body{margin:0;font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}
.wrap{display:grid;grid-template-columns:250px minmax(0,1fr);max-width:1240px;margin:0 auto}
nav{position:sticky;top:0;align-self:start;height:100vh;overflow:auto;padding:28px 18px;border-right:1px solid var(--line)}
nav h1{font-size:15px;margin:0 0 4px}
nav p{font-size:12px;color:var(--muted);margin:0 0 18px}
nav a{display:flex;justify-content:space-between;gap:8px;align-items:center;padding:6px 8px;border-radius:6px;color:var(--ink);text-decoration:none;font-size:13.5px}
nav a:hover{background:#eef2f5}
main{padding:28px 40px 80px;min-width:0}
header.top h2{margin:0 0 6px;font-size:24px}
header.top p{margin:0 0 6px;color:var(--muted);max-width:75ch}
section.step{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:22px 26px;margin:22px 0}
section.step>h2{margin:0 0 4px;font-size:20px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.meta{color:var(--muted);font-size:12.5px;margin-bottom:10px}
h3{font-size:14px;text-transform:uppercase;letter-spacing:.04em;color:var(--accent);margin:22px 0 8px}
.badge{font-size:11.5px;font-weight:600;padding:2px 8px;border-radius:999px;white-space:nowrap}
.s-none{background:#eef0f2;color:#5d6773}.s-prog{background:#fff3d6;color:#7a5200}
.s-done{background:#dff3e4;color:#1d6b35}.s-wait{background:#fde2e1;color:#9b2c25}
pre{background:#f4f6f8;border:1px solid var(--line);border-radius:6px;padding:10px 12px;overflow:auto;font-size:12.5px;line-height:1.45}
code{font-family:ui-monospace,Consolas,monospace}
.codeblock{margin:10px 0 16px}
.codeblock .file{font-family:ui-monospace,Consolas,monospace;font-size:13px;font-weight:600}
.codeblock .expl{color:var(--muted);margin:2px 0 6px}
table{border-collapse:collapse;margin:8px 0;font-size:13.5px}
th,td{border-bottom:1px solid var(--line);padding:5px 10px;text-align:left;vertical-align:top}
th{background:#f4f6f8}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
ul{padding-left:20px}
.empty{color:var(--muted);font-style:italic}
img{max-width:100%}
@media(max-width:900px){.wrap{grid-template-columns:1fr}nav{position:static;height:auto;border-right:0;border-bottom:1px solid var(--line)}main{padding:20px}}
"""


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def load_steps() -> dict[int, dict]:
    steps = {}
    for p in sorted(STEPS_DIR.glob("step*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        steps[int(d["id"])] = d
    return steps


def badge(status: str) -> str:
    label, cls = STATUS.get(status, STATUS["not_started"])
    return f'<span class="badge {cls}">{label}</span>'


def render_list(items: list[str]) -> str:
    if not items:
        return '<p class="empty">Nothing yet.</p>'
    # Items are trusted strings written by us; simple inline HTML is allowed.
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def render_code(blocks: list[dict]) -> str:
    if not blocks:
        return '<p class="empty">No code yet.</p>'
    out = []
    for b in blocks:
        f = b.get("file", "")
        link = f'<a class="file" href="../{esc(f)}">{esc(f)}</a>' if f else ""
        snip = f'<pre><code>{esc(b["snippet"])}</code></pre>' if b.get("snippet") else ""
        out.append(
            f'<div class="codeblock">{link}<div class="expl">{b.get("explanation", "")}</div>{snip}</div>'
        )
    return "".join(out)


def render_step(i: int, d: dict | None) -> str:
    title = PLAN[i] if d is None else d.get("title", PLAN[i])
    status = "not_started" if d is None else d.get("status", "not_started")
    head = f'<section class="step" id="step{i}"><h2>Step {i}: {esc(title)} {badge(status)}</h2>'
    if d is None:
        return head + '<p class="empty">Not started yet.</p></section>'
    meta = f'<div class="meta">Last updated {esc(d.get("updated", ""))}</div>'
    # Results may come from a generated HTML fragment (written by the step's code),
    # so that every number on the page comes from code output.
    if d.get("results_file"):
        frag = STEPS_DIR / d["results_file"]
        d = {**d, "results": frag.read_text(encoding="utf-8") if frag.exists() else ""}
    body = (
        f"<h3>What this step does and why</h3><p>{d.get('what', '')}</p>"
        f"<h3>Where the data came from</h3>{render_list(d.get('data', []))}"
        f"<h3>Code written</h3>{render_code(d.get('code', []))}"
        f"<h3>Results</h3>{d.get('results') or '<p class=empty>No results yet.</p>'}"
        f"<h3>Decisions and doubts</h3>{render_list(d.get('decisions', []))}"
        f"<h3>What Salmane needs to do next</h3>{render_list(d.get('next', []))}"
    )
    return head + meta + body + "</section>"


def build() -> Path:
    steps = load_steps()
    toc = "".join(
        f'<a href="#step{i}"><span>{i}. {esc(steps.get(i, {}).get("title", t))}</span>'
        f'{badge(steps[i]["status"] if i in steps else "not_started")}</a>'
        for i, t in PLAN.items()
    )
    sections = "".join(render_step(i, steps.get(i)) for i in PLAN)
    summary_file = STEPS_DIR / "summary.html"  # written by src/step7_note.py
    summary = summary_file.read_text(encoding="utf-8") if summary_file.exists() else ""
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OnMarcheOnRoule themes: pilot progress</title>
<style>{CSS}</style></head>
<body><div class="wrap">
<nav><h1>OnMarcheOnRoule themes</h1><p>Pilot progress · rebuilt {date.today().isoformat()}</p>{toc}</nav>
<main>
<header class="top"><h2>Quebec theme classifier: progress log</h2>
<p>Can a model assign the 8 themes of Ferster et al. (2025), plus 3 PhD-related flags, to bilingual
Quebec reports from OnMarcheOnRoule.org as reliably as a human coder, and what does it reveal that the
platform's drop-down menus and single-label manual coding miss?</p>
<p>Every number on this page comes from code that ran. Sections are added after each step.</p>{summary}</header>
{sections}
</main></div></body></html>
"""
    OUT.write_text(page, encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(f"Wrote {build()}")
