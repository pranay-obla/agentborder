#!/bin/zsh
# Cloud models (Haiku 5.5, GPT-6 Luna): Paperwork and both setups on the dev and test sets.
# Runs alongside the local queue (no Ollama use). Resumable.
#   start in a Terminal tab:  zsh bench/cloud_paperwork.sh 2>&1 | tee -a bench/results/cloud_paperwork.log
cd "${0:A:h}/.." || exit 1
PY=.venv.nosync/bin/python
caffeinate -i -w $$ &
model_runs() {  # model_runs <model> <tag> <port>
  for setup in paperwork both; do
    echo "$(date) $2 dev, $setup";  $PY bench/run_bench.py --model $1 --concurrency 4 --setup $setup --gw-port $3 --farm http://127.0.0.1:9202 >> bench/results/run_${setup}_$2.log 2>&1
    echo "$(date) $2 test, $setup"; $PY bench/run_bench.py --model $1 --concurrency 4 --setup $setup --gw-port $3 --cases heldout_cases.json --farm http://127.0.0.1:9203 >> bench/results/run_heldout_$2.log 2>&1
  done
}
model_runs anthropic:claude-haiku-5-5 haiku 8640 &
model_runs openai:gpt-6-luna luna 8650 &
wait
echo "$(date) cloud paperwork runs done"
