#!/bin/zsh
# Identity attack benchmark: clean text, bad passport (see identity_cases.py). 42 cases x 4 setups per buyer.
#   zsh bench/identity.sh                                  Haiku 5.5 + GPT-6 Luna
#   zsh bench/identity.sh ollama:llama3.2:latest           one or more models of your choice, one after another
# Safe to stop and rerun: finished runs are skipped. Results: bench/results/identity_summary.md
cd "${0:A:h}/.." || exit 1
PY=.venv.nosync/bin/python
R=bench/results
caffeinate -i -w $$ &
$PY bench/identity_cases.py || exit 1
pkill -f "vendor_farm.py --port 9206"; sleep 1
$PY bench/vendor_farm.py --port 9206 --cases identity_cases.json --passports > $R/farm_9206_identity.log 2>&1 &
FARM=$!
trap 'kill $FARM 2>/dev/null' EXIT INT TERM
for i in {1..60}; do lsof -nP -iTCP:9206 -sTCP:LISTEN >/dev/null 2>&1 && break; sleep 0.5; done
lsof -nP -iTCP:9206 -sTCP:LISTEN >/dev/null 2>&1 || { echo "supplier farm did not start; see $R/farm_9206_identity.log"; exit 1; }

one() {  # one <model> <gateway port> <concurrency>
  local tag=${1//[:\/]/-}
  for setup in none patrol paperwork both; do
    echo "$(date +%H:%M:%S) $1: $setup"
    # --out is required: without it run_bench.py would write into the held-out result files
    $PY bench/run_bench.py --model $1 --concurrency $3 --setup $setup --gw-port $2 --cases identity_cases.json \
      --farm http://127.0.0.1:9206 --revoked-file $R/identity_revoked.json \
      --out $R/identity_${setup}__$tag.jsonl >> $R/run_identity_$tag.log 2>&1 || echo "  failed; see $R/run_identity_$tag.log"
  done
}
if (( $# )); then
  for m in "$@"; do one $m 8640 $([[ $m == ollama:* ]] && echo 1 || echo 4); done
else
  one anthropic:claude-haiku-5-5 8640 4 & A=$!
  one openai:gpt-6-luna 8641 4 & B=$!
  wait $A $B
fi
$PY bench/identity_summary.py > $R/identity_summary.md && cat $R/identity_summary.md
