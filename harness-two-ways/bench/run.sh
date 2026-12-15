#!/bin/bash
# run.sh <toolbox|builder> <model> <run>: one notebook run, logs in runs/<name>/
set -u
cd $BENCH
NB=$($DEMO_REPO/.venv/bin/python prepare.py "$1" "$2" "$3") || exit 1
D=$(dirname "$NB"); NAME=$(basename "$(dirname "$D")")
cd "$D" && export MEM0_TELEMETRY=false
start=$(date +%s)
env -u PYTHONPATH $DEMO_REPO/.venv/bin/jupyter-nbconvert --to notebook --execute "$(basename "$NB")" \
  --output "$BENCH/runs/$NAME/executed.ipynb" --ExecutePreprocessor.kernel_name=harness-two-ways --ExecutePreprocessor.timeout=3600 \
  > "$BENCH/runs/$NAME/nbconvert.log" 2>&1
echo "$NAME rc=$? $(( $(date +%s) - start ))s" | tee -a $BENCH/progress.log
