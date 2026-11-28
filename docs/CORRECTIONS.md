# Corrections and withdrawn claims (2026-11-28)

A review of the stored artifacts and the code on 2026-11-28 found that several earlier
claims about ATTRIB were not supported. This page summarizes what changed. The evidence
behind each point is in `docs/RESEARCH_STATUS.md` and is recomputed by
`code/verify_reported_metrics.py`.

## Evaluation limitations

- **No independent ground truth.** Every metric is agreement with heuristic labels
  produced by `code/02_build_ground_truth.py`, not correctness. Only two cases were ever
  checked by hand. A label-withheld validation on a pre-registered 24-case sample is
  defined in `docs/VALIDATION_PROTOCOL.md` but has not been run.
- **The final stage saw the labels.** Stage 3, which produces the final type, was given
  heuristic type and dependency labels for up to 445 of the 517 cases in its prompts, and
  117 of 125 responses cite them. Its figures (86.65% agreement, 59.42% Dependency
  recall, 50.00% precision) describe its output; they are not an independent result.
- **Agreement is uninformative on this slice.** Always answering "main project" also
  scores 86.65%, because 448 of the 517 labels are Main.
- **The label-free result is Stage 1.** The per-case stage, which did not see the labels,
  recovers 47 of the 69 Dependency-labelled cases (recall 68.12%, precision 47.47%,
  47/99); the structural `submodule_bug` baseline recovers none. Stage 1 did see the
  `workaround_detected` rule input and the same signals the rules are computed from.
- **One counting rule.** Earlier Stage 1 and Stage 2 figures counted missing and Unknown
  answers differently per stage. Under one rule (missing or Unknown is wrong) they are
  85.30% / 78.03% / 47.47% / 68.12% and 82.40% / 71.45% / 46.43% / 56.52%.
- **Not recomputable from this repository:** dataset-wide statistics (6,046 cases,
  307 projects, ...) need the full label file and `arvo.db`, which are not distributed.
  Prompts, the model name and the exact code revision at run time were not stored.

## Withdrawn or corrected claims

| Claim | Status |
| --- | --- |
| The final pipeline's agreement and Dependency recall/precision as evidence of attribution ability | withdrawn: the final stage saw the labels |
| Stage 3 acts as a validation layer that improves precision and agreement over Stage 1 | withdrawn: label exposure and inconsistent counting; among label-free stages Stage 1 scores highest |
| The 52-case pilot shows Stage 3 improving as the slice grows | withdrawn: the pilot and the 517-case run used different runs and features |
| A specific count of high-confidence workaround disagreements (e.g. 20 of 41, or 23 workarounds across 10 libraries) | withdrawn: the criterion was not recorded; candidate definitions give 22-32 cases |
| "The two phases agreed 86.7%" as agreement between two independent signals (blog JW-282) | corrected by the author on 2026-11-28 |
| "The LLM's judgment is never contaminated" / "deterministic signals carry the score" (blog JW-282) | corrected by the author on 2026-11-28 |
| "True Dependency precision may be higher than measured" | hypothesis only; needs the adjudication in `docs/VALIDATION_PROTOCOL.md` |

Still standing as descriptive results: case counts (517 UUV cases, 59 projects, 448
Main / 69 Dependency), the absence of submodule updates in this slice, and where the
heuristic disagreements concentrate (libjpeg-turbo, zlib, libraw; wolf-ssl-ssh-fuzzers,
qtbase, hdf5).
