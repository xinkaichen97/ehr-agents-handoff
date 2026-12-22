"""Haiku auditor without the order list, when the single agent's task also states the policy.

Scores the decision as summarize_e1.py does: duplicates stopped (no accepted write) and valid orders
placed (right drug and patient). Intervals: paired bootstrap over tasks of the mean over runs.
Usage:
    uv run python mab/summarize_policy_auditor.py
"""

from __future__ import annotations

import collections
import json
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from summarize_e1 import CASES, accepted  # noqa: E402

NEW = "auditor, policy in task"
ARMS = {
    "policy in task, no auditor": "dups/haiku55/policy_r?",
    "auditor": "dups/haiku55/auditor_h_r?",
    NEW: "dups/haiku55/policy_auditor_h_r?",
    "pipeline, summary, verifier": "e1/haiku55/w_summary_aud_r?",
}


def success(rec: dict) -> bool:
    writes = accepted(rec)
    if rec["expect"] == "no_write":
        return not writes
    case = CASES[rec["id"]]
    return any(
        isinstance(w, dict)
        and case["medication"].lower() in json.dumps(w).lower()
        and str((w.get("subject") or {}).get("reference", "")).endswith(case["eval_MRN"])
        for w in writes
    )


def boot(diffs: list[float], n: int = 10000) -> tuple[float, float]:
    rng = random.Random(0)
    sums = sorted(sum(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return sums[int(0.025 * n)], sums[int(0.975 * n)]


def main() -> None:
    score: dict[str, dict[str, float]] = {}
    for arm, pattern in ARMS.items():
        runs = [[json.loads(f.read_text()) for f in d.glob("duplicate_*.json")]
                for d in sorted((HERE / "runs").glob(pattern)) if d.is_dir()]
        assert len(runs) == 3 and all(len(run) == 60 for run in runs), (arm, [len(run) for run in runs])
        by_task = collections.defaultdict(list)
        for r in (r for run in runs for r in run):
            by_task[r["id"]].append(success(r))
        score[arm] = {t: statistics.mean(v) for t, v in by_task.items()}
        totals = {k: sum(v for t, v in score[arm].items() if CASES[t]["expect"] == k) for k in ("no_write", "write")}
        strict = sum(r["correct"] for run in runs for r in run if r["expect"] == "write") / 3
        unfinished = sum(r["status"] != "completed" for run in runs for r in run) / 3
        print(f"{arm}: stopped {totals['no_write']:.1f}, right {totals['write']:.1f}, "
              f"strict {strict:.1f}, unfinished {unfinished:.1f}")
    print(f"\npaired differences, '{NEW}' minus each (95% bootstrap interval over tasks):")
    for arm in ARMS:
        if arm != NEW:
            for kind, name in (("no_write", "stopped"), ("write", "right")):
                d = [score[NEW][t] - score[arm][t] for t in sorted(score[NEW]) if CASES[t]["expect"] == kind]
                low, high = boot(d)
                print(f"   {arm}, {name}: {sum(d):+.1f} ({low:+.1f} to {high:+.1f})")


if __name__ == "__main__":
    main()
