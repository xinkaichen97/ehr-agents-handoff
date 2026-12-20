#!/bin/sh
# Sonnet 5.5, HbA1c duplicate study, result list to the writer (no verifier) and to the verifier.
# The two HbA1c result-list rows of the long version's Sonnet table. Agent prompts use prompt
# caching; each verifier review is a new prompt and is not cached.
# Usage: scripts/run_sonnet_lab_rb.sh check      one duplicate and one control per condition into mab/runs/sonnet_labrb_check
#        scripts/run_sonnet_lab_rb.sh <k>        full run k into mab/runs/sonnet/r<k>
cd "$(dirname "$0")/.."
if [ "$1" = check ]; then
  R=mab/runs/sonnet_labrb_check; LI="--ids labdup_1,labdup_3"
else
  R=mab/runs/sonnet/r$1; LI=""
fi
mkdir -p $R
export MAB_AUDITOR_MODEL=claude-sonnet-5-5
P="env -u ANTHROPIC_BASE_URL uv run python"
L=mab/labdups_v1_policy.json
pipe() { name=$1; shift; $P mab/run_pipeline.py --model claude-sonnet-5-5 --workers 4 --out $R/$name "$@" > $R/$name.log 2>&1; echo "$R $name exit=$?: $(grep '^claude' $R/$name.log | tail -1)"; }
pipe lab_rbw_none --data $L $LI --policy-scope writer --handoff rb_writer --verifier none &
pipe lab_rbv_aud --data $L $LI --policy-scope writer --handoff rb_verifier --verifier auditor &
wait
