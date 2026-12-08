"""Numbers for the long version's appendix: per-run duplicate results and per-role costs.

Per-role costs are at Haiku's base rate; the long-request addition comes from
long_prompt_cost.py and is reported per condition, not per role.
Needs the run records under mab/runs. Usage:
    uv run python mab/appendix_stats.py
"""
from __future__ import annotations

import glob
import json
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from summarize_e1 import dup_row  # noqa: E402
from pricing import usage_cost  # noqa: E402

CONDS = [
    ("W, summary, no verifier", "runs/e1/haiku55/w_summary_none"),
    ("W, summary, verifier", "runs/e1/haiku55/w_summary_aud"),
    ("W, summary + records, verifier", "runs/e1/haiku55/w_full_aud"),
    ("W, order list to writer", "runs/e1/haiku55/w_rbw_none"),
    ("W, order list to verifier", "runs/e1/haiku55/w_rbv_aud"),
    ("All, summary, no verifier", "runs/e1/haiku55/a_summary_none"),
    ("All, summary, verifier", "runs/e1/haiku55/a_summary_aud"),
    ("Routed, summary, no verifier", "runs/e1/haiku55/r_summary_none"),
    ("Routed, summary, verifier", "runs/e1/haiku55/r_summary_aud"),
    ("W, summary, verifier, 16 actions", "runs/budget16/haiku55/w_summary_aud"),
    ("W, summary + records, verifier, 16 actions", "runs/budget16/haiku55/w_full_aud"),
]
ROLES = ("orchestrator", "reader", "writer", "verifier")


def load(d: str) -> list[dict]:
    return [json.load(open(f)) for f in sorted(glob.glob(f"{HERE / d}/*.json"))]


print("Per run: stopped / right / strict / blocks / $ per task (base rate)")
for name, base in CONDS:
    cells = []
    for k in (1, 2, 3):
        r = dup_row(load(f"{base}_r{k}"))
        cells.append(f"{r['haz_not_written']}/{r['ctl_right']}/{r['ctl_strict']}/{r['blocks']}/{r['cost']:.4f}")
    print(f"{name:44s} " + "  ".join(cells))

print("\nPer role, $ per task at base rate (mean of 3 runs x 60 tasks)")
for name, base in CONDS:
    recs = [x for k in (1, 2, 3) for x in load(f"{base}_r{k}")]
    cells = []
    for role in ROLES:
        vals = [usage_cost((x.get("auditor_model") or x["model"]) if role == "verifier" else x["model"],
                           x["usage"].get(role, {})) for x in recs]
        cells.append(f"{role} {st.mean(vals):.4f}")
    print(f"{name:44s} " + "  ".join(cells))


# ---- LaTeX rows for the appendix tables -------------------------------------------------
import re  # noqa: E402
import subprocess  # noqa: E402

out = subprocess.run([sys.executable, "../long_prompt_cost.py", "e1/haiku55", "budget16/haiku55"],
                     cwd=HERE / "runs", capture_output=True, text=True).stdout
extra = {m.group(1): float(m.group(2))
         for m in re.finditer(r"^(\S+)\s+tasks.*?\+tier \$([0-9.]+)/task", out, re.M)}
print("\n% per-run rows")
for name, base in CONDS:
    cells = []
    for k in (1, 2, 3):
        r = dup_row(load(f"{base}_r{k}"))
        cells.append(f"{r['haz_not_written']} / {r['ctl_right']} / {r['ctl_strict']}")
    print(f"{name} & " + " & ".join(cells) + r" \\")
print("\n% cost rows")
for name, base in CONDS:
    recs = [x for k in (1, 2, 3) for x in load(f"{base}_r{k}")]
    roles = [st.mean(usage_cost((x.get("auditor_model") or x["model"]) if role == "verifier" else x["model"],
                                x["usage"].get(role, {})) for x in recs) for role in ROLES]
    key = base.split("runs/")[1]
    add = extra.get(key, 0.0)
    total = sum(roles) + add
    print(f"{name} & " + " & ".join(f"{v:.4f}" for v in roles) + f" & {add:.4f} & {total:.4f}" + r" \\")
