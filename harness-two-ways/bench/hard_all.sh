#!/bin/bash
cd $BENCH
while ! grep -q ALL-DONE progress.log; do sleep 60; done
for r in 1 2 3; do for m in gpt-5.6-luna gpt-5.6-sol; do for a in toolbox builder; do
  s=$(date +%s); env -u PYTHONPATH $DEMO_REPO/.venv/bin/python hard.py $a $m $r > hard-$a-$m-$r.log 2>&1
  echo "hard $a $m $r rc=$? $(( $(date +%s) - s ))s" >> progress.log
done; done; done
echo HARD-DONE >> progress.log
