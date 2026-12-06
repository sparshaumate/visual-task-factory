#!/usr/bin/env bash
# End-to-end demo of the Visual Task Factory. Usage: bash run_demo.sh [N_TASKS] [SEED]
set -euo pipefail
N="${1:-60}"; SEED="${2:-7}"; OUT="${OUT_DIR:-tasks}"
echo "== 1/5 generate $N tasks (seed $SEED)";  python -m vtf generate --n "$N" --seed "$SEED" --out "$OUT"
echo "== 2/5 independent validation";            python -m vtf validate --tasks "$OUT"
echo "== 3/5 mutation test the validator";       python -m vtf mutate --tasks "$OUT"
echo "== 4/5 harness sanity: oracle must be 100%, nop must be 0%"
python -m vtf evaluate --tasks "$OUT" --provider oracle
python -m vtf evaluate --tasks "$OUT" --provider nop
if [ -n "${ANTHROPIC_API_KEY:-}" ]; then
  echo "== 5/5 evaluate real model: ${VTF_MODEL:-claude-sonnet-5-5}"
  python -m vtf evaluate --tasks "$OUT" --provider anthropic --model "${VTF_MODEL:-claude-sonnet-5-5}"
else
  echo "== 5/5 skipped: set ANTHROPIC_API_KEY to evaluate a real model"
fi
