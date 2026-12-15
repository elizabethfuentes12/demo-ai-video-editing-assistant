#!/bin/bash
cd $BENCH
for r in 1 2 3; do for m in gpt-5.6-luna gpt-5.6-sol; do for nb in toolbox builder; do ./run.sh $nb $m $r; done; done; done
echo ALL-DONE >> progress.log
