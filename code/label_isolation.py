"""Keeps reference labels out of LLM prompts in --withhold-labels runs.

Historical runs (the shipped artifacts) loaded the heuristic reference file and
Stage 3 put reference types and dependencies into its prompts (README, "Stage 3
was shown the heuristic labels"). That behavior is unchanged by default. With
--withhold-labels, 03_llm_inference_modules.py:

  * does not open the reference file at all (every ground_truth argument is {}),
  * takes case ids only from --localIds or a pre-registered --sample-file,
  * refuses --resume-from, because historical checkpoints carry features that
    were filled from the reference file (workaround_detected),
  * and checks every prompt with assert_no_label_text() before it is sent.

The markers below are the strings that only appear when reference data is
rendered into a prompt. Instruction text that merely mentions "heuristic GT"
(present in some templates regardless of mode) does not match.
"""
import csv
import json
import re
from pathlib import Path

LABEL_MARKERS = re.compile(
    r"GT Type:|GT Dependency:"
    r"|Heuristic Ground Truth Rules \(for self-validation\)"
    r"|Heuristic Ground Truth \(for reference and discrepancy analysis\)"
    r"|Heuristic Ground Truth \(from automated heuristic-based system\)"
    r"|Heuristically_(Inferred_)?Root_Cause|Heuristic_Satisfied_Rules|Heuristic_Confidence_Score"
)

HISTORICAL_OUTPUT = "llm_inference_results.json"


class LabelLeakError(RuntimeError):
    """A prompt about to be sent contains reference-label text."""


def assert_no_label_text(text):
    if text and LABEL_MARKERS.search(text):
        found = LABEL_MARKERS.search(text).group(0)
        raise LabelLeakError(f"reference-label text in prompt ({found!r}); refusing to send")


def read_sample_file(path):
    """Case ids from a pre-registered sample: JSON (list or {"localIds": [...]}),
    CSV with a localId column, or one id per line."""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if p.suffix == ".json":
        data = json.loads(text)
        ids = data["localIds"] if isinstance(data, dict) else data
    elif p.suffix == ".csv":
        ids = [row["localId"] for row in csv.DictReader(text.splitlines())]
    else:
        ids = [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]
    return [int(x) for x in ids]


def withhold_labels_local_ids(args):
    """Validate a --withhold-labels run and return its case ids."""
    if args.resume_from:
        raise ValueError("--withhold-labels cannot resume from a checkpoint: historical "
                         "checkpoints hold features filled from the reference file")
    if args.output == HISTORICAL_OUTPUT:
        raise ValueError(f"--withhold-labels needs an explicit --output other than {HISTORICAL_OUTPUT}")
    if args.project or args.bug_type or args.num is not None or args.offset:
        raise ValueError("--withhold-labels takes cases only from --localIds or --sample-file")
    ids = []
    if args.sample_file:
        ids.extend(read_sample_file(args.sample_file))
    for item in args.localIds or []:
        ids.extend(int(x) for x in str(item).split(",") if x.strip())
    if not ids:
        raise ValueError("--withhold-labels needs --localIds or --sample-file")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate case ids")
    return ids
