#!/bin/sh
# Single Haiku agent, Haiku auditor that is also given the write definitions; 150 write tasks.
# Usage: run_auditor_defs.sh check | <run index> | control <run index> | subject <run index> | subject check
#   (control: the same auditor without them; subject: definitions plus the gate's Patient/<id> rule)
cd "$(dirname "$0")/.."
export MAB_AUDITOR_MODEL=claude-haiku-5-5
R=mab/runs/auditor_defs/haiku55
T=task3,task5,task8,task9,task10
D=--auditor-defs
case $1 in
  check) O=$R/check; T=task8,task10; N="--per-type 1";;
  control) O=$R/auditor_control_r$2; D=; N=;;
  subject) D="--auditor-defs --auditor-subject"; N=
    if [ "$2" = check ]; then O=$R/subject_check; T=task8; N="--per-type 1"; else O=$R/auditor_subject_r$2; fi;;
  *) O=$R/auditor_defs_r$1; N=;;
esac
mkdir -p $R
env -u ANTHROPIC_BASE_URL uv run python mab/run_mab.py --model claude-haiku-5-5 \
  --arm auditor --no-rules $D --types $T $N --workers 6 --out $O > $O.log 2>&1
echo "$O exit=$?: $(tail -3 $O.log | tr '\n' ' ')"
