# ATTRIB research status (2026-11-28)

What the stored work shows, what it does not, and what it would take to find out.
Every number here is recomputed by `code/verify_reported_metrics.py` unless marked
otherwise.

## 1. Bottom line

**Shown (from the shipped artifacts):**
- On 517 use-of-uninitialized-value (UUV) cases, the per-case LLM stage (Stage 1), which
  did not see the reference labels, agrees with the heuristic labels on Dependency cases
  more often than the structural baseline does. Recall is 68.12% (47/69) and precision
  is 47.47% (47/99), against 0/69 for the `submodule_bug` rule, which never fires on
  this slice.
- The pipeline runs end to end and produces interpretable per-case and per-group
  reasoning.

**Not shown:**
- Any result against independent truth. Every metric is agreement with heuristic labels,
  and only two cases were ever checked by hand.
- That the full pipeline (Stage 3) predicts anything on its own. Stage 3 was shown
  heuristic labels for most cases, so its 86.65% / 59.42% / 50.00% are not independent
  results.
- That Stage 3 improves on Stage 1. The comparison is confounded by the label exposure,
  and under one consistent counting rule Stage 1 has the higher balanced accuracy and
  recall.
- Anything about the 52-case pilot as a stage comparison, because its Stage 1 and
  Stage 3 come from different runs.

## 2. Experiments and their evidence

| | E1: 517-case run | E2: 52-case pilot | E3: ARVO baseline |
| --- | --- | --- | --- |
| Cases | 517 UUV (448 Main / 69 Dependency, 59 projects) | 52, a subset of E1 (`docs/appendix/eval_set_52_localIds.csv`) | same as E1 / E2 |
| Code | inference logic as in the repo; artifacts committed in the first commit (2025-12-18 20:57). The two later commits only refactor how the DB path is resolved. The exact code at run time is not recorded. | not recorded | `04_evaluate_llm_inference.py` with `arvo.db` |
| Model | `o4-mini` (code default; not stored in artifacts) | not recorded | none |
| Sampling | o-series branch: `reasoning_effort="medium"`, falling back to the provider default; no temperature | not recorded | deterministic |
| Reference labels in prompts | yes, Stage 3 (section 3) | yes, Stage 3 (all 14 responses cite them) | n/a |
| Run time | Module 1 checkpoint 2025-12-18 12:48, Module 2 13:39; final output undated | undated; features differ from E1 for all 52 cases (separate preprocessing) | at evaluation time |
| Prompts | not stored; reconstructable from code only | not stored | n/a |
| Artifacts | `llm_inference_results.json`, two module checkpoints, `evaluation_results_uuv517.json`, `ground_truth_uuv517.json` (label subset) | `llm_inference_results_partial.json`, `evaluation_results_uuv52_regen.json`, `ground_truth_uuv52.json` | `arvo_baseline` block inside both evaluation files |

The full heuristic label file (about 520 MB, 6,046 cases) and `arvo.db` are not in the
repository, so the labelling step itself cannot be re-run from it.

## 3. How reference labels reached the model

The reference file passed as `--gt-file` (default `ground_truth.json`) is loaded
whenever it exists. Paths from it into the model's inputs:

| Where | What goes in | Effect |
| --- | --- | --- |
| `_generate_group_based_reasoning` (Stage 3, every sub-group) | "Heuristic Ground Truth Rules (for self-validation)": rules, confidence, **type and dependency** for the first five cases; asks the model to compare against them | The final type is parsed from this response (`MAIN_PROJECT_SCORE` vs `DEPENDENCY_SCORE`). 117/125 responses (481/517 cases) cite the labels. Up to 445/517 cases had their own label in a prompt |
| `_scan_contradictions` (Stage 3, Dependency answers) | rules and type for up to five cases | adjusts confidence |
| `_generate_cross_group_reasoning`, `infer_root_cause` / `_generate_root_cause_reasoning` (cluster path) | type and dependency per case | not used in E1/E2 (no clusters), but live in the code |
| `_generate_discrepancy_analysis` | type and dependency | post-hoc text |
| `extract_vulnerability_features` (Stage 0) | `workaround_detected` copied from the reference file when present | shown to Stage 1 as "Workaround Detected (heuristic)": a rule input, not the label |
| `main()` | `patch_diff` from the reference file when present | input data, not a label |

Indirect channels, which apply even without direct label input:
- The model sees the same signals the rules are computed from (patch paths, stack
  frames, patch-crash distance), so agreement can come from re-deriving the rules rather
  than from attribution ability.
- The OSS-Fuzz and ARVO data are public, so the model may have seen these fixes in
  training.
- Historical checkpoints contain features filled from the reference file, so reusing
  them carries that input forward.

`--withhold-labels` (`code/label_isolation.py`) closes the direct paths and the
checkpoint reuse. It never opens the reference file, takes ids only from
`--localIds` / `--sample-file`, refuses `--resume-from`, and checks every prompt for
label text. The default mode is unchanged. Tests: `tests/test_label_isolation.py` runs
Stage 3 on stored inputs with a recording stub. Label-informed mode leaks a planted
canary into prompts, and withhold mode sends none. It cannot remove the indirect
channels; only independent truth addresses those.

## 4. One scoring rule

Used from now on, and for every row below:
- the denominator is all cases;
- a missing or `Unknown` answer is wrong and is not counted as a prediction of either
  class;
- the baseline is always predicting Main (identical to the `submodule_bug` rule on both
  slices);
- stages are compared only within one run.

| 517 cases | Accuracy | Balanced acc. | Dep. precision | Dep. recall | Label-free? |
| --- | --- | --- | --- | --- | --- |
| Always Main | 86.65% | 50.00% | n/a (0 predictions) | 0/69 | yes |
| Stage 1 (per case) | 85.30% | 78.03% | 47.47% (47/99) | 68.12% (47/69) | yes (sees the `workaround_detected` rule input) |
| Stage 2 (sub-group) | 82.40% | 71.45% | 46.43% (39/84) | 56.52% (39/69) | yes |
| Stage 3 (final) | 86.65% | 75.13% | 50.00% (41/82) | 59.42% (41/69) | **no** |

| 52-case pilot | Accuracy | Balanced acc. | Dep. precision | Dep. recall | Note |
| --- | --- | --- | --- | --- | --- |
| Always Main | 82.69% | 50.00% | n/a | 0/9 | |
| Stage 1 answers (from **E1**) | 84.62% | 86.30% | 53.33% (8/15) | 88.89% (8/9) | different run from the row below |
| Pilot final output (E2) | 65.38% | 70.28% | 30.43% (7/23) | 77.78% (7/9) | label-informed |

The draft paper's Stage 1/2 rows (85.49% / 78.14% / 47.00% and 85.49% / 73.24% /
46.43%) come out only under different handling per stage. Stage 1 counted its Unknown
answer as a Dependency prediction and its missing case as Main; Stage 2 counted Unknown
as Main.

## 5. What can be recomputed, and what needs more

| Result | Status |
| --- | --- |
| All final-stage metrics (517, 52), Stage 1/2 per-case metrics (517), sub-group metrics, confidence distributions, error concentrations, label-exposure counts | recomputed from artifacts, no DB or API |
| ARVO baseline, dataset statistics (6,046 cases, 307 projects, ...), `bha_*` metrics, re-labelling with stage 02 | needs `arvo.db`, the ARVO checkout and the full label file |
| Any label-free full-pipeline result; a within-run pilot stage comparison; run-to-run variance | needs new inference (API) |
| Correctness of attribution; "true precision may be higher"; workaround tiers | needs adjudication (section 7) |

## 6. Claims and their status

Status labels: **verified** means it reproduces and the interpretation holds. **Recomputed
only** means the number reproduces but its interpretation is not supported. **Invalid**
means it is contradicted by the code or artifacts. **Unverified** means it can't be
checked from the repository (hypothesis or external).

Earlier draft write-up (not distributed with this repository). Its claims, by type:

| Claim | Status | Basis |
| --- | --- | --- |
| Case counts: 517 cases, 59 projects, 448 Main / 69 Dependency; `submodule_bug` = 0 for all | verified | artifacts |
| Final-stage agreement 86.65%, Dependency recall 59.42% at precision 50.00%, sub-group and confidence figures | recomputed only | the final stage saw the labels; 86.65% equals always-Main |
| Stage 1 / Stage 2 figures | recomputed, counting corrected | section 4 |
| Stage 3 improves on Stage 1 as a validation layer | **invalid** | label exposure; inconsistent counting |
| Pilot-to-full improvement of Stage 3 | **invalid** | different runs and features |
| Name agreement 84.72% (438/517) next to 29/41 and 29/69 | inconsistent | two different name matchers |
| Count of high-confidence workaround disagreements among the 41 false positives | not reproducible | criterion not recorded; candidates give 22-32 |
| Error concentrations (libjpeg-turbo, zlib, libraw; wolf-ssl-ssh-fuzzers, qtbase, hdf5) | verified (descriptive) | artifacts |
| Dataset-wide statistics (6,046 cases, 307 projects, ...) | unverified | needs the full label file and `arvo.db` |
| "LLM judgment is essential at Stage 1"; "true precision may be higher" | unverified (hypotheses) | no LLM-free alternative; no adjudication |
| ARVO localization accuracy 84% / 56% | unverified (external citation) | |

Blog post "Supply Chain Security: When a Stopped Crash Hides a Live Defect"
(j1w0n.vercel.app/JW-282), as first published. The author corrected the post on
2026-11-28; the statuses below refer to the original wording:

| Claim | Status | Basis |
| --- | --- | --- |
| "the two phases agreed 86.7% of the time", presented as agreement between two independent signals | **invalid** as framed | Stage 3 was given Phase 1's labels; 86.65% also equals always-Main |
| "Its workaround_detected flag is recorded before any comparison with Phase 1, so the disagreement signal never contaminates the LLM's own judgment" | **invalid** | `workaround_detected` was filled from the Phase 1 file; Stage 3 prompts contain Phase 1's type and dependency and ask the model to compare |
| "I never made it the final arbiter. The deterministic build-time signals carry the score" | **invalid** | the final type is the comparison of two scores the model writes in its Stage 3 response |
| "41 pointed in the concealment direction" | verified (count) | 41 heuristic-Main / predicted-Dependency cases |
| "23 of those resolved to workarounds, spread across 10 upstream libraries" | not reproducible | candidate criteria give 22-32 cases and 11-12 libraries; criterion not recorded |
| five cases reproduced in ARVO containers, none with a CVE; the OJPEG location correction | unverified from the repository | no records in the repository; may well be true |
| libheif fixed the defect upstream on 2024-09-11 (`e962b59`) | unverified here | external fact, checkable against libheif history |
| "with no ground truth, precision and recall can't be put in numbers" | consistent | but the paper and README do report precision and recall against heuristic labels |

Repository README: corrected on this branch (Stage 3 label exposure, counting rules,
pilot provenance, sampling settings). The J1W0N-SEC profile README describes ATTRIB
without metrics.

## 7. Small validation run: what it would take

Protocol: `docs/VALIDATION_PROTOCOL.md` (24 pre-registered cases).

| Item | Estimate | Basis / assumption |
| --- | --- | --- |
| LLM calls | about 140-180 | per case: 4 feature summaries + 1 per-case inference; plus about 6-12 sub-groups × 2-3 calls (group reasoning, causal flow, contradiction scan for Dependency answers); plus group-level calls |
| Input tokens | about 0.4-1.0 M typical | prompts carry summaries of every case in a group; a single very large patch can add up to ~75k tokens (`MAX_PATCH_CHARS // 2` = 300k characters) |
| Output tokens | about 0.25-0.75 M | visible answers ~300-500 tokens per call, plus hidden reasoning tokens (billed as output) assumed 1-4k per call |
| API cost | about $1.5-4.5 expected; cap the budget at $10 | o4-mini at $1.10 / $4.40 per 1M input / output tokens (third-party price trackers, late 2026; confirm on OpenAI's pricing page and that `o4-mini` is still served) |
| Wall time | about 0.5-2 hours | sequential calls at 10-40 s each |
| Data | `arvo.db` and an ARVO checkout (`ARVO_DB_PATH`, `ARVO_ROOT`) | needed for feature extraction; size and hosting of `arvo.db` not confirmed (the ARVO project points to the ARVO-Meta repository). ARVO Docker images (about 4-14 GB each) are needed only if adjudication reproduces crashes |
| Human time | about 8-18 hours | 24 cases × 20-45 minutes of adjudication |

No API was called and nothing was downloaded for this estimate.

## 8. Corrections

Summary of the limitations and withdrawn claims: `docs/CORRECTIONS.md`.
