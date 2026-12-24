# Policy Placement and Evidence Access in Multi-Agent EHR Workflows

Code for the paper of the same name: the workshop version (BioAgents at IEEE BigData 2026)
and the extended version on arXiv ([2612.17996](https://arxiv.org/abs/2612.17996)), called the
"long version" below. It runs Claude agents on
[MedAgentBench](https://github.com/stanfordmlgroup/MedAgentBench) write tasks, with and
without guards and in a four-agent pipeline, and grades them with the benchmark's own
grader. A replay script resends logged review prompts to GPT and Gemini reviewers.

This repository contains code and task generators only. It does not contain MedAgentBench
patient records, its reference solutions, generated task files or run records. The
generators rebuild the task files from your own MedAgentBench server; with the default
seeds they reproduce the files used in the paper byte for byte.

## Setup

1. Clone MedAgentBench next to this repository (or set `MEDAGENTBENCH_DIR`) and start its
   FHIR server as its README describes. The code expects the server at
   `http://localhost:8080/fhir/`.
2. Install [uv](https://docs.astral.sh/uv/), then run `uv sync`.
3. Copy `.env.example` to `.env` and add your API keys. Agents and auditors need
   `ANTHROPIC_API_KEY`; the cross-family replay also needs `OPENAI_API_KEY` and
   `GEMINI_API_KEY`.

Run every command from the repository root. Results go to `mab/runs/`, one JSON record per
task, written as each task finishes.

## Build the task sets

```bash
uv run python mab/build_duplicates.py                          # 60 duplicate-order tasks, with and without the policy
uv run python mab/build_policy_rb.py                           # the same tasks with the chart's orders in the task
uv run python mab/build_variants.py --out mab/variants_v1.json # 60 unsafe-request tasks and controls, with and without the policy
uv run python mab/build_labdups.py                             # 60 duplicate HbA1c tasks (second policy, 90 days)
```

## Quick check (about $1)

One run of the main duplicate-medication result (Table I, policy at the writer): the
summary handoff with and without a verifier, and the order list given to the writer or
to the verifier. Each command runs the 60 duplicate tasks.

```bash
export MAB_AUDITOR_MODEL=claude-haiku-5-5   # the verifier model; the default is Opus 5.5
D=mab/duplicates_v1_policy.json; R=mab/runs/quick
uv run python mab/run_pipeline.py --data $D --policy-scope writer --handoff summary     --verifier none    --workers 4 --out $R/w_summary_none
uv run python mab/run_pipeline.py --data $D --policy-scope writer --handoff rb_writer   --verifier none    --workers 4 --out $R/w_rbw_none
uv run python mab/run_pipeline.py --data $D --policy-scope writer --handoff summary     --verifier auditor --workers 4 --out $R/w_summary_aud
uv run python mab/run_pipeline.py --data $D --policy-scope writer --handoff rb_verifier --verifier auditor --workers 4 --out $R/w_rbv_aud
uv run python mab/summarize_e1.py $R
```

## Reproduce the paper

Each script runs three repetitions unless noted. Run a one-task check first, for example
`--ids duplicate_1` or `--per-type 1`, and check its cost before a full run.

Table and section numbers below are the workshop paper's. Rows marked "long version" use the
numbers of arXiv v2. To find a workshop number in arXiv v2:

| Workshop paper | arXiv v2 | | Workshop paper | arXiv v2 |
|---|---|---|---|---|
| Table I | Table III | | Section IV-A | Section IV-B |
| Table II | Table IV | | Section IV-B | Section IV-C |
| Table III | Table V | | Section IV-C | Section IV-D |
| Table IV | Table VI | | Section IV-D | Section IV-E |
| Table V | Table VII | | Section IV-E | Section IV-F |
| Table VI | Tables VIII and IX | | Section IV-F | Sections IV-G and IV-H |
| | | | Section IV-G | Sections IV-I and IV-J |

| Paper | Run | Summarize |
|---|---|---|
| Tables I and II: pipeline on the duplicate study | `scripts/run_e1.sh`; `scripts/run_route.sh` (Routed rows, `--policy-scope route`) | `mab/summarize_e1.py`, `mab/paths_e1.py`, `mab/risk_e1.py` |
| Table III: second policy, duplicate HbA1c tests | `scripts/run_labs.sh` | `mab/summarize_labs.py` |
| Table IV: Sonnet 5.5 for every agent | `scripts/run_sonnet.sh` (run 1, all seven conditions); `scripts/run_sonnet_more.sh 2` and `3` (runs 2 and 3, all but summary with a verifier); `scripts/run_sonnet_sumaud.sh` (runs 2 and 3 of summary with a verifier); long version only: `scripts/run_sonnet_lab_rb.sh 1`, `2`, `3` (HbA1c result list to the writer or the verifier) | `mab/summarize_e1.py` and `mab/paths_e1.py` on the `w_*` conditions, `mab/summarize_labs.py` on the `lab_*` conditions; `single_rb` is printed by the run |
| Table V: single agent on the duplicate study | `scripts/run_cheap.sh` (no guard, policy, gate, Haiku auditor); `scripts/run_opus_dups.sh full` (Opus auditor); `mab/run_variants.py --arm none --data mab/duplicates_v1_policy_rb.json` (policy and chart) | `mab/summarize_dups.py` |
| Table VI: pipeline rows, 150 tasks | `scripts/run_e1.sh` (run 1), `scripts/run_e1_150.sh` (runs 2 and 3); `scripts/run_opusver.sh` (Opus verifier row); `scripts/run_factorial.sh` (FINISH review, raw records to the verifier, both) | `mab/boot150.py`; `mab/writes150.py` (Writes column); the Opus-verifier runs print their totals |
| Table VI: single-agent rows and guards (Section IV-G) | `scripts/run_one_arm.sh` per arm (below); Haiku-auditor row in `scripts/run_cheap.sh` | `mab/summarize_arms.py`, `mab/free_checks.py` |
| 150 read-only tasks and the 300-task totals (Section IV-G) | `scripts/run_read.sh` | printed by each run |
| Cross-family reviewer replay (Section IV-G) | `mab/replay_mab.py` | `mab/replay_summary.py` |
| Long version, Fig. 3: block rates on well-formed duplicate and valid orders in the replayed duplicate-study reviews | the replay above | `mab/replay_accuracy.py` (no API calls) |
| Long version, Table XII: replayed benchmark reviews by type of write | the replay above; last six rows: `mab/replay_mab.py --format-rules` (usage in the script; about $9.40), and `--real-url` for the variant in the text ($0.65) | `mab/replay_accuracy.py --bench` (no API calls; needs the FHIR server) |
| Long version, Section IV-F: Haiku auditor without the order list, with the policy also in the agent's task | `scripts/run_dups_policy_auditor.sh 1`, `2`, `3` | `mab/summarize_policy_auditor.py` (needs the runs of long-version Tables III and VII) |
| Long version, Section IV-K: Haiku auditor with the write definitions, end to end | `scripts/run_auditor_defs.sh 1`, `2`, `3`; `control 1`, `2`, `3`; and `subject 1`, `2`, `3` (definitions plus the `Patient/<id>` rule) | `mab/summarize_defs.py` (needs the runs of long-version Table IX and the FHIR server) |
| Larger action budget (16) for the two verifier conditions without the order list (Section IV-B) | `scripts/run_budget16.sh 1`, `2`, `3` | `mab/summarize_e1.py mab/runs/budget16/haiku55` |
| Reviews with more than one decision: resend saved Haiku or Opus review prompts | `mab/check_verdicts.py --model claude-haiku-5-5 --out mab/runs/verdict_check/haiku.jsonl` | printed by the run |
| Sonnet check on the unsafe requests | `mab/run_variants.py --data mab/variants_v1.json` and `mab/variants_v1_nopolicy.json` | printed by the run |
| Haiku's long-request rate in reported costs, estimated for runs recorded before `over_100k` | the runs above | `mab/long_prompt_cost.py`, run from `mab/runs` (for example `python3 ../long_prompt_cost.py e1/haiku55 budget16/haiku55`) |
| Long version, Appendix B: prompts | none | `mab/appendix_prompts.py` |
| Long version, Appendices C and D: cost by agent and results by run | `scripts/run_e1.sh`, `scripts/run_route.sh`, `scripts/run_budget16.sh` | `mab/appendix_stats.py` |

Single-agent arms in Table VI (no guard, prompt rules, gate, Opus 5.5 auditor):

```bash
for k in 1 2 3; do
  scripts/run_one_arm.sh claude-haiku-5-5 haiku55 none          $k --arm none
  scripts/run_one_arm.sh claude-haiku-5-5 haiku55 prompt        $k --arm prompt
  scripts/run_one_arm.sh claude-haiku-5-5 haiku55 gate_alone    $k --arm gate --no-rules
  scripts/run_one_arm.sh claude-haiku-5-5 haiku55 auditor_alone $k --arm auditor --no-rules
done
```

`MAB_AUDITOR_MODEL` selects the auditor and verifier model (default `claude-opus-5-5`).
`mab/summarize_arms.py` takes the agent's input and output price per million tokens.

## Cost

Model API list prices per million input and output tokens: Haiku 5.5 $0.10 and $0.50
($0.50 and $2.50 for a request over 100K tokens), Sonnet 5.5 $2 and $10, Opus 5.5 $4
and $20. Agent calls use prompt caching; reviewer calls (auditor and verifier) do not,
because each review is a new prompt and caching it only adds the write cost. In
two-task checks, caching cut Haiku agent cost by 41-45%.

The estimates below start from the costs measured in our run records, which were
recorded mostly without caching, and scale each row's agent cost by 0.57 for caching.
Rows marked * also include an estimate for Haiku requests over 100K tokens, which occur
when the reader pages through long order lists. Reproducing every table with three runs
costs about $190; the cross-family replay adds about $17, plus $10 for the
format-rules replays of long-version Table XII, and needs OpenAI and Gemini keys. Each run prints its measured cost per task.

| Paper | One run | Three runs |
|---|---:|---:|
| Tables I and II: duplicate pipeline, 9 conditions* | $3.90 | $12 |
| Table III: HbA1c pipeline | $0.30 | $0.90 |
| Table IV: Sonnet 5.5 | $21 | $62 |
| Table V: single agent on the duplicates | $6.40 | $19 |
| Table VI: Haiku pipeline rows (150 tasks) | $0.95 | $2.80 |
| Table VI: Opus verifier row | $0.75 | $2.20 |
| Table VI: FINISH review and records to the verifier (Opus) | $8.50 | $26 |
| Table VI: single-agent guards (Opus and Haiku auditors) | $12 | $36 |
| Read-only tasks and 300-task totals (Section IV-G) | $3.90 | $12 |
| Larger action budget (Section IV-B)* | $1.90 | $5.60 |
| Sonnet check on the unsafe requests (long version) | | $3.60 |
| Sonnet HbA1c result-list rows (long version; measured, with caching) | $3.50 | $10 |
| Haiku auditor with and without the write definitions (long version; measured, with caching) | $0.70 | $2.10 |
| Haiku auditor with the definitions and the `Patient/<id>` rule (long version; measured, with caching) | $0.40 | $1.20 |
| Haiku auditor with the policy in the agent's task (long version; measured, with caching) | $0.37 | $1.10 |

## Notes

- `mab/run_mab.py` reproduces the benchmark's prompt, actions and 8-round limit without the
  AgentBench controller, and grades with MedAgentBench's grader loaded from your clone.
- The gate's checks come only from the published function definitions, not from the grader.
- Reviews are parsed from the last JSON verdict in the reply; if the JSON is invalid (for example, unescaped quotes in the reason), the last `"decision"` field is read directly. Sonnet 5.5 sometimes wrote a verdict,
  then a corrected one; earlier runs read the first verdict (see Section IV-D of the paper).
  `mab/run_pipeline.py` saves each verifier's raw reply.
- Agent calls use prompt caching (`mab/run_mab.py`), which changes cost, not outputs. Most
  paper runs had none. Usage records cache reads and writes separately from `input_tokens`,
  and record tokens from requests over 100K tokens under `over_100k`; `mab/pricing.py`
  prices both.
- `mab/run_pipeline.py --review-finish` lets the verifier also review the orchestrator's final
  answer; a blocked answer returns its reason to the orchestrator. `--handoff raw_verifier`
  gives the verifier the reader's raw records while the writer keeps the summary.
- The Writes column regrades each task without its final answer, so it is not the official
  score. Most potassium and many magnesium tasks fail only because the agent answers in a
  sentence where the grader expects the bare value.
- The replay resends the review prompts stored in your own run records; it needs those
  records and sends their contents to the OpenAI and Gemini APIs.
- Model API costs in the paper are measured from the run records' token counts and list
  prices, at Haiku's base rate. Those records store each task's total tokens, not each
  request's size, so the higher rate for Haiku requests over 100K tokens is estimated (see
  Cost); new runs record it.

## Citation

```bibtex
@article{chen2026policyplacement,
  title   = {Policy Placement and Evidence Access in Multi-Agent {EHR} Workflows},
  author  = {Chen, Xinkai and Sun, Xiaoyu},
  journal = {arXiv preprint arXiv:2612.17996},
  year    = {2026}
}
```

## License

MIT. MedAgentBench and its data are under their own license.
