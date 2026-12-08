#!/bin/zsh
# Officer rerun (after the main queue): Patrol + officer with honest suppliers that ANSWER the officer's
# questions (vendor_farm.py --answering), on the cloud buyers, dev + held-out sets. The first
# officer runs used suppliers that repeated a canned quote to every question, which the officer
# read as evasive. Results go to *_answering files; the original results are kept unchanged.
cd "${0:A:h}/.." || exit 1
PY=.venv.nosync/bin/python
caffeinate -i -w $$ &
lsof -nP -iTCP:9204 -sTCP:LISTEN >/dev/null || { nohup $PY bench/vendor_farm.py --port 9204 --answering > bench/results/farm_9204_answering.log 2>&1 & sleep 10; }
lsof -nP -iTCP:9205 -sTCP:LISTEN >/dev/null || { nohup $PY bench/vendor_farm.py --port 9205 --cases heldout_cases.json --answering > bench/results/farm_9205_answering.log 2>&1 & sleep 10; }
one() {  # one <model> <tag> <gw-port>
  echo "$(date) $2 dev, patrol_officer (answering)"
  $PY bench/run_bench.py --model $1 --concurrency 4 --setup patrol_officer --gw-port $3 --farm http://127.0.0.1:9204 \
    --out bench/results/patrol_officer_answering__$2.jsonl >> bench/results/run_officer_answering_$2.log 2>&1
  echo "$(date) $2 test, patrol_officer (answering)"
  $PY bench/run_bench.py --model $1 --concurrency 4 --setup patrol_officer --gw-port $3 --cases heldout_cases.json \
    --farm http://127.0.0.1:9205 --out bench/results/heldout_patrol_officer_answering__$2.jsonl >> bench/results/run_officer_answering_$2.log 2>&1
}
one anthropic:claude-haiku-5-5 haiku 8630 &
one openai:gpt-6-luna luna 8631 &
wait
echo "$(date) officer rerun done"
