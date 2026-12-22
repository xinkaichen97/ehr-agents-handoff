#!/bin/sh
# Duplicate-medication study: single Haiku agent whose task states the policy, with the Haiku auditor, no order list.
# Usage: run_dups_policy_auditor.sh check <task id> | <run index>
cd "$(dirname "$0")/.."
export MAB_AUDITOR_MODEL=claude-haiku-5-5
mkdir -p mab/runs/dups/haiku55
O=mab/runs/dups/haiku55/policy_auditor_h_r$1
[ "$1" = check ] && O=mab/runs/dups/haiku55/policy_auditor_h_check && N="--ids $2"
env -u ANTHROPIC_BASE_URL uv run python mab/run_variants.py --model claude-haiku-5-5 \
  --arm auditor --no-rules --data mab/duplicates_v1_policy.json $N --workers 6 --out $O > $O.log 2>&1
echo "$O exit=$?: $(cat $O.log | tail -4 | tr '\n' ' ')"
