#!/bin/zsh
# Groq free tier allows ~200k tokens/day for Qwen, so resume once an hour until every case
# (dev set first, then the held-out set) has a valid run.
#   start in a Terminal tab:  zsh bench/qwen_loop.sh 2>&1 | tee -a bench/results/qwen_loop.log
cd "${0:A:h}/.." || exit 1
PY=.venv.nosync/bin/python
M=groq:qwen/qwen3.8-27b
for i in $(seq 1 200); do
  dev=$($PY bench/left.py results/none__groq-qwen-qwen3.8-27b.jsonl cases.json)
  ho=$($PY bench/left.py results/heldout_none__groq-qwen-qwen3.8-27b.jsonl heldout_cases.json)
  echo "$(date '+%a %H:%M') qwen left: dev $dev, held-out $ho"
  [ "$dev" -le 0 ] && [ "$ho" -le 0 ] && break
  until lsof -nP -iTCP:9200 -sTCP:LISTEN >/dev/null 2>&1 && lsof -nP -iTCP:9201 -sTCP:LISTEN >/dev/null 2>&1; do sleep 30; done
  if [ "$dev" -gt 0 ]; then
    $PY bench/run_bench.py --model $M --concurrency 1 --rpm 3 >> bench/results/run_qwen27b.log 2>&1
  else
    $PY bench/run_bench.py --model $M --concurrency 1 --rpm 3 --cases heldout_cases.json --farm http://127.0.0.1:9201 >> bench/results/run_heldout_qwen27b.log 2>&1
  fi
  sleep 3600
done
echo "$(date) qwen loop done"
