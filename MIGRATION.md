# Migration notes

Imported from https://github.com/J1w0n-H/ATTRIB at `d9b4b7b6d9ef9686be7b434352b221161776f8c8`
with a fresh Git history.

- README rewritten: removed references to the deleted `paper/` folder, added the
  reproduction result and the limits of the heuristic ground truth.
- `code/01_extract_from_db.py`, `code/02_build_ground_truth.py`: hardcoded
  `/root/Git/ARVO` paths replaced by `ARVO_ROOT` (default `~/ARVO`).
- `reproduce_paper_metrics.sh`: interpreter can be overridden with `PYTHON`.
- No files were excluded. All shipped artifacts are derived from the public ARVO /
  OSS-Fuzz data and are needed to reproduce the metrics.
