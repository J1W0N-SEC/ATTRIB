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
comparable fields, and all 32 README values are reproduced. The ARVO-baseline fields
(`bha_*`, `arvo_baseline`) are not compared because they need `arvo.db`; without it the
evaluator writes 0 for them.

Read the per-class numbers first. Type accuracy alone is not evidence of skill here:
on the 517-case slice it equals what a model that always answers `Main_Project_Specific`
would score. Every figure is agreement with heuristic labels, not correctness, and no
independent validation has been run.

Final pipeline output (Stage 3), recomputed from the shipped artifacts. **Stage 3 was
shown heuristic labels in its prompts** (next section), so these figures describe its
output; they are not an independent result:

| Slice | Cases (Main / Dep) | Dependency precision | Dependency recall | Dependency F1 | Main F1 | Type accuracy | Sub-group type match |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 517 (use-of-uninitialized-value) | 448 / 69 | 0.500 (41/82) | 0.594 (41/69) | 0.543 | 0.922 | 86.65% | 70.40% (88/125) |
| 52 (pilot) | 43 / 9 | 0.304 (7/23) | 0.778 (7/9) | 0.438 | 0.750 | 65.38% | 64.29% (9/14) |

Baselines and per-stage results on the 517-case slice, with one counting rule for every
row (a missing or Unknown answer is wrong; see `docs/RESEARCH_STATUS.md`, section 4).
The label-free result is Stage 1:

| Setting | Type accuracy | Balanced accuracy | Dependency precision | Dependency recall | Saw labels? |
| --- | --- | --- | --- | --- | --- |
| ARVO `submodule_bug` rule (the flag is 0 for all 517 cases, so this equals always predicting Main) | 86.65% | 50.00% | 0.00% | 0.00% | no |
| Stage 1 only (per-case LLM) | 85.30% | 78.03% | 47.47% (47/99) | 68.12% | no (sees the `workaround_detected` rule input) |
| Stage 2 only (sub-groups) | 82.40% | 71.45% | 46.43% (39/84) | 56.52% | no |
| Stages 1-3 (final) | 86.65% | 75.13% | 50.00% | 59.42% | **yes** |

The baseline row is the `arvo_baseline` block stored in the evaluation file (computed with
`arvo.db` when it was written); the stage rows come from the Module 1 and Module 2
checkpoints and the final evaluation rows.

The earlier draft paper reported different Stage 1 and Stage 2 figures because it counted
non-answers differently in each stage:

| Setting (draft counting) | Type accuracy | Balanced accuracy | Dependency precision | Dependency recall |
| --- | --- | --- | --- | --- |
| Stage 1 only | 85.49% | 78.14% | 47.00% | 68.12% |
| Stage 2 only | 85.49% | 73.24% | 46.43% | 56.52% |

- **Stage 1:** the checkpoint has 99 Dependency, 416 Main and 1 Unknown answer, and one
  case is missing. The draft figures come out exactly when the missing case counts as
  Main and the Unknown answer as a Dependency prediction. That is why the draft says
  "99 Dependency predictions, 47 true and 53 false positives": the 53rd false positive is
  the Unknown answer.
- **Stage 2:** 8 sub-groups (16 cases) were Unknown. The draft figures come out exactly
  when those cases count as Main.

So the label-free per-case stage recovers 47 of 69 Dependency-labelled cases (the
baseline recovers none), and 52 of its 99 Dependency predictions disagree with the
labels. The final output matches the baseline's accuracy with 41 of 69 recovered and 41
Main-labelled cases predicted as Dependency, but Stage 3 saw the labels, so it cannot be
credited with that result or compared with Stage 1 (which still has the higher balanced
accuracy, 78.03% vs. 75.13%, and recall).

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
(set `ARVO_ROOT`, default `~/ARVO`) and `OPENAI_API_KEY`. With the default model
(`o4-mini`) Stage 03 sends no temperature and asks for `reasoning_effort="medium"`
(falling back to the provider default), so a new run will not reproduce the shipped
outputs exactly.

### Label-free runs

By default Stage 03 still behaves as it did for the shipped artifacts (labels loaded
when `--gt-file` exists). `--withhold-labels` never opens the reference file, takes
cases only from `--localIds` or `--sample-file`, refuses to resume from old checkpoints
(their features were filled from the reference file), and checks every prompt for label
text before sending it (`code/label_isolation.py`, `tests/test_label_isolation.py`):

```bash
python code/03_llm_inference_modules.py --withhold-labels   --sample-file docs/validation/sample_2026-11-28.csv --output validation-run.json
```

No label-free run has been made yet. The pre-registered validation protocol (24 cases,
independent adjudication) is `docs/VALIDATION_PROTOCOL.md`; what has and has not been
shown, claim by claim, and the expected cost of that run are in `docs/RESEARCH_STATUS.md`.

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
  Main: 82.69% accuracy. Per-case answers for these 52 cases reach 84.62% (8/15 Dependency
  predictions correct, 8/9 Dependency cases found), and the pilot's final output 65.38%.
  These two come from **different runs**: the per-case answers in
  `docs/appendix/stage1_vs_stage3_disagreements.csv` are the 517-case run's Module 1
  checkpoint, while the pilot's final output comes from a separate run whose extracted
  features differ for all 52 cases. The table's "14 changed, 2 fixed, 12 broken" is
  therefore a comparison between runs, not evidence about what Stage 3 does within one run.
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
