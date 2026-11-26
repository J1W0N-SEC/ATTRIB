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

| Slice | Cases (Main / Dep) | Type accuracy | Main F1 | Dependency P / R / F1 | Sub-group type match |
| --- | --- | --- | --- | --- | --- |
| Full | 517 (448 / 69) | 86.65% | 0.922 | 0.500 / 0.594 / 0.543 | 70.40% (88/125) |
| Pilot | 52 (43 / 9) | 65.38% | 0.750 | 0.304 / 0.778 / 0.438 | 64.29% (9/14) |

Running stages 01 to 03 again needs `arvo.db` (set `ARVO_DB_PATH`), an ARVO checkout
(set `ARVO_ROOT`, default `~/ARVO`) and `OPENAI_API_KEY`. Stage 03 samples with
temperature 0.7, so a new run will not reproduce the shipped outputs exactly.

## Limits of the evaluation

- **The labels are heuristic, not human-verified.** Ground truth comes from the rule
  set in stage 02. The metrics measure agreement with those rules, not correctness of
  the attribution. Only two cases were reviewed by hand (see
  `docs/02_BUILD_GROUND_TRUTH_SUMMARY.md`).
- **The classes are imbalanced.** 86.65% of the 517 cases are labelled
  `Main_Project_Specific`, so always predicting that class scores the same 86.65% type
  accuracy. Dependency-class precision, recall and F1 are the numbers that show whether
  the method adds anything.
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

## My role

I framed the attribution problem, designed the heuristic labelling rules and the
staged LLM pipeline, ran the experiments, and analyzed where the synthesis stage went
wrong. Much of the code was written with AI coding assistants under my direction; I
reviewed it, debugged the pipeline and verified the reported numbers.

Author: Jiwon Hwang
