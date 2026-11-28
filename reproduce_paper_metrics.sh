#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# The evaluator prints emoji; avoid UnicodeEncodeError on non-UTF-8 consoles (e.g. cp949).
export PYTHONIOENCODING="${PYTHONIOENCODING:-utf-8}"

${PYTHON:-python3} code/04_evaluate_llm_inference.py \
  --inference-file artifacts/llm_inference_results.json \
  --gt-file artifacts/ground_truth_uuv517.json \
  --output artifacts/evaluation_recomputed_uuv517.json

${PYTHON:-python3} code/04_evaluate_llm_inference.py \
  --inference-file artifacts/llm_inference_results_partial.json \
  --gt-file artifacts/ground_truth_uuv52.json \
  --output artifacts/evaluation_recomputed_uuv52.json

# Check every number reported in README.md against the shipped artifacts.
${PYTHON:-python3} code/verify_reported_metrics.py

echo "Wrote:"
echo "  artifacts/evaluation_recomputed_uuv517.json"
echo "  artifacts/evaluation_recomputed_uuv52.json"


