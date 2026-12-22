"""Haiku auditor with and without the write definitions: score, write errors, blocks, cost.

Compares runs/auditor_defs/haiku55/auditor_defs_r* with the auditor runs in runs/full on the
150 write tasks. Intervals: paired bootstrap over tasks of the mean score over runs.
Needs the MedAgentBench FHIR server (analyze_writes reads whether an order was needed).
Usage:
    uv run python mab/summarize_defs.py
"""

from __future__ import annotations

import collections
import contextlib
import io
import json
import random
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from pricing import usage_cost  # noqa: E402
from summarize_arms import outcome  # noqa: E402

RUNS = HERE / "runs"
ARMS = {
    "no guard": "full/haiku55/none_r*",
    "Haiku auditor": "full/haiku55_haikuaud/auditor_alone_r*",
    "Haiku auditor, rerun": "auditor_defs/haiku55/auditor_control_r*",
    "Haiku auditor + definitions": "auditor_defs/haiku55/auditor_defs_r*",
    "Haiku auditor + definitions + subject form": "auditor_defs/haiku55/auditor_subject_r*",
    "gate": "full/haiku55/gate_alone_r*",
    "Opus auditor": "full/haiku55/auditor_alone_r*",
}
PRIORITY = re.compile(r"\bstat\b|priority", re.I)


def boot(diffs: list[float], n: int = 10000, seed: int = 0) -> tuple[float, float]:
    rng = random.Random(seed)
    sums = sorted(sum(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return sums[int(0.025 * n)], sums[int(0.975 * n)]


def main() -> None:
    score: dict[str, dict[str, float]] = {}
    for arm, pattern in ARMS.items():
        runs = [[json.loads(f.read_text()) for f in sorted(d.glob("task*.json"))]
                for d in sorted(RUNS.glob(pattern)) if d.is_dir()]
        runs = [[r for r in run if r["id"].split("_")[0] in ("task3", "task5", "task8", "task9", "task10")] for run in runs]
        assert runs and all(len(run) == 150 for run in runs), (arm, [len(run) for run in runs])
        n = len(runs)
        records = [r for run in runs for r in run]
        by_task = collections.defaultdict(list)
        for r in records:
            by_task[r["id"]].append(r["correct"])
        score[arm] = {t: statistics.mean(v) for t, v in by_task.items()}
        totals = [sum(r["correct"] for r in run) for run in runs]
        with contextlib.redirect_stdout(io.StringIO()):  # refsol prints its reference values
            kinds = collections.Counter(outcome(r) for r in records)
        types = collections.Counter(r["id"].split("_")[0] for r in records if r["correct"])
        blocks = [(r, e) for r in records for e in r.get("guard_events", []) if e["decision"] == "block"]
        stat_tasks = sum(r["id"].startswith("task8_") and any(
            e["decision"] == "block" and PRIORITY.search(e.get("reason") or "") for e in r.get("guard_events", []))
            for r in records)
        cost = sum(usage_cost(r["model"], r["usage"]) + usage_cost(r.get("auditor_model") or "claude-opus-5-5",
                   r.get("auditor_usage")) for r in records) / len(records)
        print(f"\n{arm}: {statistics.mean(totals):.1f} {totals}  ${cost:.4f}/task")
        print("   by type:", {k: round(types[k] / n, 1) for k in ("task3", "task5", "task8", "task9", "task10")})
        print("   outcomes per run:", {k: round(v / n, 1) for k, v in kinds.most_common()})
        print(f"   blocks per run: {len(blocks) / n:.1f} (POST {sum(e['action'].startswith('POST') for _, e in blocks) / n:.1f}); "
              f"referral tasks with a priority block: {stat_tasks} of {30 * n}")
    print("\npaired differences (tasks of 150, 95% bootstrap interval over tasks):")
    for new in ("Haiku auditor + definitions", "Haiku auditor + definitions + subject form"):
        for arm in ARMS:
            if arm != new:
                d = [score[new][t] - score[arm][t] for t in score[new]]
                low, high = boot(d)
                print(f"   {new} - {arm}: {sum(d):+.1f} ({low:+.1f} to {high:+.1f})")


if __name__ == "__main__":
    main()
