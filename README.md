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
```

This writes `artifacts/evaluation_recomputed_uuv517.json` and
`artifacts/evaluation_recomputed_uuv52.json`. Re-running it on 2026-11-26 (Python
3.14, numpy 2.x) matched every stored metric in `evaluation_results_uuv517.json` and
`evaluation_results_uuv52_regen.json`, except the ARVO-baseline (`bha_*`) fields,
which need `arvo.db` and read as 0 without it.

Read the per-class numbers first. Type accuracy alone is not evidence of skill here:
on the 517-case slice it equals what a model that always answers `Main_Project_Specific`
would score.

Recomputed from the shipped artifacts:

| Slice | Cases (Main / Dep) | Dependency precision | Dependency recall | Dependency F1 | Main F1 | Type accuracy | Sub-group type match |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 517 (use-of-uninitialized-value) | 448 / 69 | 0.500 (41/82) | 0.594 (41/69) | 0.543 | 0.922 | 86.65% | 70.40% (88/125) |
| 52 (pilot) | 43 / 9 | 0.304 (7/23) | 0.778 (7/9) | 0.438 | 0.750 | 65.38% | 64.29% (9/14) |

Baselines on the 517-case slice, as reported in the earlier draft paper (not
recomputed here, because the ARVO baseline needs `arvo.db`):

| Setting | Type accuracy | Balanced accuracy | Dependency precision | Dependency recall |
| --- | --- | --- | --- | --- |
| ARVO `submodule_bug` rule (the flag is 0 for all 517 cases, so this equals always predicting Main) | 86.65% | 50.00% | 0.00% | 0.00% |
| Stage 1 only (per-case LLM) | 85.49% | 78.14% | 47.00% | 68.12% |
| Stage 2 only (sub-groups) | 85.49% | 73.24% | 46.43% | 56.52% |
| Stages 1-3 (final) | 86.65% | 75.13% | 50.00% | 59.42% |

The draft also gives raw Stage 1 counts of 99 Dependency predictions with 47 true and 53
false positives, which do not add up (47 + 53 = 100). Stage 1 and 2 figures were not
recomputed.

So the final pipeline matches the baseline's accuracy while recovering 41 of 69
Dependency-labelled cases, at the cost of 41 Main-labelled cases predicted as
Dependency. Whether that trade is useful depends on how costly a missed upstream bug is
compared with a review candidate that turns out to be wrong. Half of the Dependency
predictions disagree with the labels, and the per-case stage alone has higher balanced
accuracy (78.14% vs. 75.13%) and recall; the later stages mainly trade recall for a
small precision gain.

Running stages 01 to 03 again needs `arvo.db` (set `ARVO_DB_PATH`), an ARVO checkout
(set `ARVO_ROOT`, default `~/ARVO`) and `OPENAI_API_KEY`. Stage 03 samples with
temperature 0.7, so a new run will not reproduce the shipped outputs exactly.

## Limits of the evaluation

- **The labels are heuristic, not human-verified.** Ground truth comes from the rule
  set in stage 02. The metrics measure agreement with those rules, not correctness of
  the attribution. Only two cases were reviewed by hand (see
  `docs/02_BUILD_GROUND_TRUTH_SUMMARY.md`).
- **The classes are imbalanced** (448 Main vs. 69 Dependency), so type accuracy is
  dominated by the majority class; see the baseline table above.
- **One bug type.** The 517-case slice is a single OSS-Fuzz bug type
  (use-of-uninitialized-value) where the submodule rule never fires, so the results may
  not carry over to other bug types.
- **Simple baselines are competitive.** On the 52-case slice, predicting a dependency
  bug only when ARVO's `submodule_bug` flag is set reaches 82.69% accuracy, and the
  per-case stage alone reaches 84.62%. The synthesis stage scored lower (65.38%): it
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

- **Verified from the repository history:** all commits in the original repository are by Jiwon Hwang (accounts `J1w0n-H` / `Jiwon Hwang`); the metric reproduction above was re-run on 2026-11-26.
- **Author's account, not verifiable from the repository:** framing the attribution problem, designing the heuristic labelling rules and the staged LLM pipeline, running the experiments and the error analysis.

Author: Jiwon Hwang
