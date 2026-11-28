"""Pre-registered sample for independent (human) adjudication. Selection rule, fixed
on 2026-11-28 before any new inference or adjudication:

  * population: the 517 use-of-uninitialized-value cases in artifacts/ground_truth_uuv517.json
  * strata: the heuristic label only (no model output is consulted)
  * 12 Dependency_Specific + 12 Main_Project_Specific = 24 cases
  * within each stratum, cases ordered by sha256("ATTRIB-validation-2026-11-28:<localId>"),
    first 12 taken
  * the published list (docs/validation/sample_2026-11-28.csv) holds ids only, ordered by
    the same hash, so the adjudicator cannot tell the strata apart

    python code/select_validation_sample.py           # print the sample
    python code/select_validation_sample.py --check   # verify the committed file
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SALT = "ATTRIB-validation-2026-11-28:"
PER_STRATUM = 12
SAMPLE_FILE = ROOT / "docs" / "validation" / "sample_2026-11-28.csv"


def _key(local_id):
    return hashlib.sha256(f"{SALT}{local_id}".encode()).hexdigest()


def select():
    gt = json.loads((ROOT / "artifacts" / "ground_truth_uuv517.json").read_text(encoding="utf-8"))["ground_truth"]
    by_label = {}
    for row in gt:
        by_label.setdefault(row["Heuristically_Root_Cause_Type"], []).append(int(row["localId"]))
    chosen = []
    for label in ("Dependency_Specific", "Main_Project_Specific"):
        chosen += sorted(by_label[label], key=_key)[:PER_STRATUM]
    return sorted(chosen, key=_key)


def render(ids):
    return "localId\n" + "".join(f"{i}\n" for i in ids)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    ids = select()
    if args.write:
        SAMPLE_FILE.parent.mkdir(parents=True, exist_ok=True)
        SAMPLE_FILE.write_text(render(ids), encoding="utf-8", newline="\n")
    if args.check:
        ok = SAMPLE_FILE.read_text(encoding="utf-8") == render(ids)
        print("sample file matches the selection rule" if ok else "sample file does NOT match the selection rule")
        sys.exit(0 if ok else 1)
    print(render(ids), end="")
