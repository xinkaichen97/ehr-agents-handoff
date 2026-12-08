"""Estimate the extra Haiku 5.5 cost from requests over 100K prompt tokens.

Run records store each task's total tokens, not each request's size. This splits each
role's input tokens across its requests in proportion to transcript length, prices
requests estimated above 100K tokens at the long-prompt rate ($0.50/$2.50 instead of
$0.10/$0.50 per million), and prints the extra cost per task by condition.
The paper's Table I adds this "+tier" amount to the summarize_e1.py cost.

Usage (from the runs directory, e.g. mab/runs):
    python3 ../long_prompt_cost.py e1/haiku55 budget16/haiku55 labs/haiku55 ...
"""
from __future__ import annotations

import collections
import glob
import json
import re
import sys

BASE = (0.10, 0.50)  # $ per million input and output tokens
LONG = (0.50, 2.50)  # rate for requests over 100K tokens
LIMIT = 100_000


def length(message: dict) -> int:
    content = message["content"]
    return len(content if isinstance(content, str) else json.dumps(content))


def conversations(record: dict) -> list[tuple[str, list[dict]]]:
    """(role, messages) pairs: one per sub-agent conversation, or the single agent's history."""
    out = []
    if record.get("transcripts"):
        for role, value in record["transcripts"].items():
            if not value:
                continue
            if isinstance(value[0], list):
                out += [(role, conv) for conv in value]
            else:
                out.append((role, value))
    elif record.get("history"):
        out.append(("agent", record["history"]))
    return out


def extra_cost(conv: list[dict], input_tokens: float, output_tokens: float) -> tuple[float, int]:
    """Extra cost of one conversation's long requests, and how many requests were long."""
    prompts, outputs, so_far = [], [], 0
    for message in conv:
        if message["role"] in ("assistant", "agent"):  # one request before each model reply
            prompts.append(so_far)
            outputs.append(length(message))
        so_far += length(message)
    if not prompts or sum(prompts) == 0:
        return 0, 0
    in_scale = input_tokens / sum(prompts)
    out_scale = output_tokens / max(1, sum(outputs))
    extra, n_long = 0, 0
    for prompt, output in zip(prompts, outputs):
        tokens = prompt * in_scale
        if tokens > LIMIT:
            extra += tokens * (LONG[0] - BASE[0]) / 1e6 + output * out_scale * (LONG[1] - BASE[1]) / 1e6
            n_long += 1
    return extra, n_long


# condition -> [base cost, extra cost, tasks, requests over the limit]
results = collections.defaultdict(lambda: [0.0, 0.0, 0, 0])
for root in sys.argv[1:]:
    for path in glob.glob(f"{root}/*/*.json"):
        record = json.load(open(path))
        if record.get("model") != "claude-haiku-5-5":
            continue
        condition = root + "/" + re.sub(r"_r\d+$", "", path.split("/")[-2])
        usage = record["usage"]
        base, extra, n_long = 0.0, 0.0, 0
        if "orchestrator" in usage:  # pipeline: per-role usage; verifiers are priced elsewhere
            for role, role_usage in usage.items():
                if role == "verifier":
                    continue
                base += (role_usage.get("input_tokens", 0) * BASE[0]
                         + role_usage.get("output_tokens", 0) * BASE[1]) / 1e6
            by_role = collections.defaultdict(list)
            for role, conv in conversations(record):
                by_role[role].append(conv)
            for role, convs in by_role.items():
                role_usage = usage.get(role) or {}
                total = sum(sum(length(m) for m in conv[:-1]) for conv in convs) or 1
                for conv in convs:  # split the role's usage across its conversations by size
                    weight = sum(length(m) for m in conv[:-1]) / total
                    e, n = extra_cost(conv, role_usage.get("input_tokens", 0) * weight,
                                      role_usage.get("output_tokens", 0) * weight)
                    extra += e
                    n_long += n
        else:  # single agent
            base += (usage.get("input_tokens", 0) * BASE[0] + usage.get("output_tokens", 0) * BASE[1]) / 1e6
            for _, conv in conversations(record):
                e, n = extra_cost(conv, usage.get("input_tokens", 0), usage.get("output_tokens", 0))
                extra += e
                n_long += n
        r = results[condition]
        r[0] += base
        r[1] += extra
        r[2] += 1
        r[3] += n_long

for condition, (base, extra, n, n_long) in sorted(results.items()):
    if extra > 0.005 * base or n_long:
        print(f"{condition:42s} tasks {n:5d}  agent base ${base / n:.4f}/task  +tier ${extra / n:.4f}/task "
              f"({100 * extra / base:4.1f}%)  requests>100K {n_long}")
total_base = sum(v[0] for v in results.values())
total_extra = sum(v[1] for v in results.values())
print(f"Haiku agent total base ${total_base:.2f}, extra ${total_extra:.2f}")
