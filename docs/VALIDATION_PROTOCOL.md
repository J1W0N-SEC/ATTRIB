# Independent validation protocol (pre-registered 2026-11-28)

Purpose: measure attribution against something other than the heuristic labels the
pipeline was partly shown. Everything below is fixed **before** any new inference or
adjudication. Changing it after seeing results is not allowed; if a change is
unavoidable (for example a case cannot be reproduced at all), record it in the change
log at the end with the reason, and report the original and changed results.

## Sample

- Population: the 517 use-of-uninitialized-value cases (`artifacts/ground_truth_uuv517.json`).
- Rule: stratify by heuristic label only, 12 `Dependency_Specific` + 12
  `Main_Project_Specific`, each stratum ordered by
  `sha256("ATTRIB-validation-2026-11-28:<localId>")`, first 12 taken. No model output is
  consulted. Implemented in `code/select_validation_sample.py`; `--check` confirms that
  `docs/validation/sample_2026-11-28.csv` matches the rule.
- Size: 24 cases (11 projects; ImageMagick 7, matio 5). 24 is small: a 95% interval on
  a per-stratum proportion is roughly ±20-30 points. The aim is to find out whether the
  heuristic labels and the pipeline are usable at all, not to produce a headline number.
- The heuristic label is used for sampling only and is never shown to the adjudicator
  or the model.

## Independent truth: adjudication

One adjudicator (the author) labels each case **before** seeing the heuristic label or
any model output (old or new). The sample file lists ids only, in hash order, so the
strata cannot be inferred from it.

Evidence allowed per case: the OSS-Fuzz report and stack trace, the fix commit(s) and
diff, the project's dependency manifest (`srcmap.json`), the upstream repositories'
history (including later upstream fixes), and optionally reproducing the crash in the
ARVO container.

Labels (one per case):

| Label | Meaning |
| --- | --- |
| `MAIN` | The defect is in the main project's own code and the fix corrects it there. |
| `DEP-FIXED` | The defect is in a dependency and was fixed there (including a dependency version bump). |
| `DEP-WORKAROUND` | The defect is in a dependency; the main project changed its own code or build to avoid it, and the dependency code was not changed by that fix. |
| `CALLER-CONTRACT` | The dependency behaves as documented and the main project violated its API contract (for example passed uninitialized data). Counted as `MAIN`. |
| `UNCLEAR` | The evidence does not settle ownership. |

For scoring, `DEP-FIXED` and `DEP-WORKAROUND` count as `Dependency_Specific`; `MAIN` and
`CALLER-CONTRACT` as `Main_Project_Specific`. For every case record the evidence links
and one sentence of reasoning (`docs/validation/adjudication_2026-11-28.csv`, columns:
`localId,label,evidence,reasoning,minutes`).

A second adjudicator is optional. If one is available, they label the same 24 blind to
the first adjudicator, and Cohen's kappa is reported before any disagreement is resolved.

## What is compared

1. Heuristic labels vs adjudicated truth: how good is the reference used so far?
2. New label-free run (`--withhold-labels --sample-file docs/validation/sample_2026-11-28.csv`)
   vs adjudicated truth, for Stage 1 (per-case answers) and the final output.
3. The stored historical outputs vs adjudicated truth, reported separately and marked as
   label-informed (Stage 3 saw heuristic labels).

## Scoring rule (same for every stage and run)

- Denominator: all 24 cases. `UNCLEAR` cases are excluded from accuracy and listed separately.
- A missing or `Unknown` model answer is wrong for accuracy and is neither a
  Dependency nor a Main prediction (it does not enter precision denominators).
  Coverage (answered / total) is reported next to every result.
- Report per-class precision and recall with counts, balanced accuracy, coverage, and
  the always-Main baseline.
- Stage comparisons only within one run.
- Report every result, including ones that look bad. No case is dropped after scoring.

## Run settings to record

Model id as returned by the API, date, `reasoning_effort` actually used (the code tries
`medium` and falls back to the provider default), code commit, sample file hash, the
output file, and the number of LLM calls and tokens billed.

## Change log

- 2026-11-28: protocol and sample fixed.
