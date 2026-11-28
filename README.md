# ATTRIB: Root-Cause Attribution for OSS-Fuzz Vulnerabilities

When a fuzzer crashes inside a project, is the bug in the project's own code or in
one of the libraries it pulls in? ATTRIB classifies OSS-Fuzz vulnerabilities from the
[ARVO](https://github.com/n132/ARVO) dataset as `Main_Project_Specific` or
`Dependency_Specific`, and for dependency bugs names the responsible dependency.

The pipeline has four stages:

| Script | Role |
| --- | --- |
| `code/01_extract_from_db.py` | Pulls report, stack trace, patch and srcmap data for each case from `arvo.db` and an ARVO checkout |
| `code/02_build_ground_truth.py` | Labels each case with weighted heuristic rules (crash location, patched files, workaround patterns) |
| `code/03_llm_inference_modules.py` | LLM inference in three stages: per-case, per bug-type group, and a synthesis pass |
| `code/04_evaluate_llm_inference.py` | Scores inference output against the heuristic labels |

`docs/` has a detailed write-up of each stage (in Korean) and `docs/appendix/`
holds the 52-case comparison tables.

## Reproducing the reported metrics

The shipped artifacts contain the LLM outputs, so the metrics can be recomputed
without `arvo.db`, an ARVO checkout or any API key:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./reproduce_paper_metrics.sh          # or PYTHON=/path/to/python ./reproduce_paper_metrics.sh
python -m unittest discover -s tests -v   # README <-> artifact consistency checks
```

This writes `artifacts/evaluation_recomputed_uuv517.json` and
`artifacts/evaluation_recomputed_uuv52.json`, then runs `code/verify_reported_metrics.py`.
That script recomputes every number in this README directly from the per-case rows and
the stage checkpoints (without going through the evaluator), compares the recomputed
evaluation files with the stored ones, and exits non-zero if anything differs.

Last run 2026-11-28 (Python 3.14, numpy 2.x): both recomputed files match the stored
`evaluation_results_uuv517.json` and `evaluation_results_uuv52_regen.json` on all 54
comparable fields, and all 30 README values are reproduced. The ARVO-baseline fields
(`bha_*`, `arvo_baseline`) are not compared because they need `arvo.db`; without it the
evaluator writes 0 for them.

Read the per-class numbers first. Type accuracy alone is not evidence of skill here:
on the 517-case slice it equals what a model that always answers `Main_Project_Specific`
would score.

Recomputed from the shipped artifacts:

| Slice | Cases (Main / Dep) | Dependency precision | Dependency recall | Dependency F1 | Main F1 | Type accuracy | Sub-group type match |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 517 (use-of-uninitialized-value) | 448 / 69 | 0.500 (41/82) | 0.594 (41/69) | 0.543 | 0.922 | 86.65% | 70.40% (88/125) |
| 52 (pilot) | 43 / 9 | 0.304 (7/23) | 0.778 (7/9) | 0.438 | 0.750 | 65.38% | 64.29% (9/14) |

Baselines and per-stage results on the 517-case slice. These are the figures from the
earlier draft paper; each one is now reproduced from the shipped artifacts:

| Setting | Type accuracy | Balanced accuracy | Dependency precision | Dependency recall | Reproduced from |
| --- | --- | --- | --- | --- | --- |
| ARVO `submodule_bug` rule (the flag is 0 for all 517 cases, so this equals always predicting Main) | 86.65% | 50.00% | 0.00% | 0.00% | `arvo_baseline` block stored in the evaluation file (computed with `arvo.db` when it was written) |
| Stage 1 only (per-case LLM) | 85.49% | 78.14% | 47.00% | 68.12% | Module 1 checkpoint, with the draft's counting (below) |
| Stage 2 only (sub-groups) | 85.49% | 73.24% | 46.43% | 56.52% | Module 2 checkpoint, with the draft's counting (below) |
| Stages 1-3 (final) | 86.65% | 75.13% | 50.00% | 59.42% | final evaluation rows |

The draft counted non-answers differently in each stage:

- **Stage 1:** the checkpoint has 99 Dependency, 416 Main and 1 Unknown answer, and one
  case is missing. The draft figures come out exactly when the missing case counts as
  Main and the Unknown answer as a Dependency prediction. That is why the draft says
  "99 Dependency predictions, 47 true and 53 false positives": the 53rd false positive is
  the Unknown answer.
- **Stage 2:** 8 sub-groups (16 cases) were Unknown. The draft figures come out exactly
  when those cases count as Main.

Counting every Unknown or missing answer as wrong instead:

| Setting | Type accuracy | Balanced accuracy | Dependency precision | Dependency recall |
| --- | --- | --- | --- | --- |
| Stage 1 only | 85.30% | 78.03% | 47.47% (47/99) | 68.12% |
| Stage 2 only | 82.40% | 71.45% | 46.43% (39/84) | 56.52% |

So the final pipeline matches the baseline's accuracy while recovering 41 of 69
Dependency-labelled cases, at the cost of 41 Main-labelled cases predicted as
Dependency. Half of the Dependency predictions disagree with the labels. The per-case
stage alone has higher balanced accuracy (78.14% vs. 75.13%) and recall, so the later
stages mainly trade recall for a small precision gain. They do this even though Stage
3 had partial access to the labels, as described next.

### Stage 3 was shown the heuristic labels

Stages 1 and 2 do not receive the reference labels. The per-case prompt does include
stage 02's `workaround_detected` flag, which is one of the inputs to the labelling rules.

Stage 3 does receive them. When `--gt-file` loads (the default when the file exists),
`_generate_group_based_reasoning` adds a "Heuristic Ground Truth Rules (for
self-validation)" block to the prompt. That block lists the satisfied rules, the
heuristic type and the heuristic dependency for the first five cases of each
sub-group. The contradiction check adds the heuristic types as well. Every case's final
type is parsed from the response to that prompt. Under the stored grouping, the labels
of up to 445 of the 517 cases (38 of 52 in the pilot) appear in a Stage 3 prompt, and
every other case shares a sub-group with cases whose labels do.

The stored responses show the model used those labels. 117 of 125 Stage 3 responses,
covering 481 of 517 cases, refer to the heuristic GT or its rules (for example "Heuristic
GT Rule 1 already classified both as Main_Project_Specific"). In the 52-case pilot all 14
do. The Module 1 and 2 checkpoints contain no such references. The prompts themselves
were not stored. Which labels went into them is inferred from the shipped code and from
these references in the responses.

The Stage 3 numbers therefore measure agreement with labels the model was partly shown.
They are not an independent prediction result and should not be reported as one.
Stage 1 is the closest the shipped artifacts come to a label-free result.

Running stages 01 to 03 again needs `arvo.db` (set `ARVO_DB_PATH`), an ARVO checkout
(set `ARVO_ROOT`, default `~/ARVO`) and `OPENAI_API_KEY`. Stage 03 samples with
temperature 0.7, so a new run will not reproduce the shipped outputs exactly.

## Limits of the evaluation

- **Stage 3 was not blind to the labels** (see above). Only the Stage 1 and 2 results
  are free of label input.
- **The labels are heuristic, not human-verified.** Ground truth comes from the rule
  set in stage 02. The metrics measure agreement with those rules, not correctness of
  the attribution. Only two cases were reviewed by hand (see
  `docs/02_BUILD_GROUND_TRUTH_SUMMARY.md`).
- **The classes are imbalanced** (448 Main vs. 69 Dependency), so type accuracy is
  dominated by the majority class; see the baseline table above.
- **One bug type.** The 517-case slice is a single OSS-Fuzz bug type
  (use-of-uninitialized-value) where the submodule rule never fires, so the results may
  not carry over to other bug types.
- **Simple baselines are competitive.** On the 52-case slice, ARVO's `submodule_bug`
  flag is also 0 for every case, so the rule baseline is the same as always predicting
  Main: 82.69% accuracy. The per-case stage alone reaches 84.62%. The synthesis stage scored lower (65.38%): it
  changed 14 per-case answers, fixing 2 and breaking 12 (`docs/appendix/`).
- **The shipped ground-truth files are subsets.** `ground_truth_uuv517.json` and
  `ground_truth_uuv52.json` were extracted from the stored evaluation output because
  the full label file (about 520 MB) is not distributed. Reproduction therefore checks
  the scoring code and artifacts, not the labelling step.
- The evaluation covers OSS-Fuzz C/C++ projects in ARVO only.

## Repository notes

An earlier version of this repository contained a draft paper (`paper/paper_final.md`);
it was removed and is not part of this release. The included `LICENSE` is the ARVO
project's BSD 2-Clause license, retained because the pipeline builds on ARVO data and
tooling.

## Development process (AI-assisted)

Built with AI-assisted development: AI coding assistants generated much of the code
and documentation, which was then run, debugged and revised.

- **Verified from the repository history:** all commits in the original repository are by Jiwon Hwang (accounts `J1w0n-H` / `Jiwon Hwang`); the metric reproduction above was re-run on 2026-11-26 and 2026-11-28.
- **Author's account, not verifiable from the repository:** framing the attribution problem, designing the heuristic labelling rules and the staged LLM pipeline, running the experiments and the error analysis.

Author: Jiwon Hwang
