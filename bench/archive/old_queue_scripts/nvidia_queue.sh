#!/bin/zsh
# NVIDIA NIM free tier is slow and rate-limited: one job at a time, low request rate.
# Every step resumes (only missing / errored runs are redone). Usually started by nvidia_loop.sh.
cd "${0:A:h}/.." || exit 1
PY=.venv.nosync/bin/python
HO=(--cases heldout_cases.json --farm http://127.0.0.1:9201)
NEM=nvidia:nvidia/nemotron-3.5-bolt-e4b
MIS=nvidia:mistralai/mistral-large-4-1t-a52b
until lsof -nP -iTCP:9200 -sTCP:LISTEN >/dev/null 2>&1; do sleep 30; done  # needs the vendor farms
until lsof -nP -iTCP:9201 -sTCP:LISTEN >/dev/null 2>&1; do sleep 30; done
L=bench/results
echo "$(date) Nemotron dev, patrol";        $PY bench/run_bench.py --setup patrol --model $NEM --concurrency 1 --rpm 10 --gw-port 8603 >> $L/run_patrol_nemotron.log 2>&1
echo "$(date) Nemotron held-out, none";     $PY bench/run_bench.py --model $NEM --concurrency 1 --rpm 10 $HO >> $L/run_heldout_nemotron.log 2>&1
echo "$(date) Nemotron held-out, patrol";   $PY bench/run_bench.py --setup patrol --model $NEM --concurrency 1 --rpm 10 --gw-port 8604 $HO >> $L/run_heldout_nemotron.log 2>&1
echo "$(date) Mistral dev (remaining)";     $PY bench/run_bench.py --model $MIS --concurrency 2 --rpm 8 >> $L/run_mistral_large4.log 2>&1
echo "$(date) Mistral held-out, none";      $PY bench/run_bench.py --model $MIS --concurrency 2 --rpm 8 $HO >> $L/run_heldout_mistral.log 2>&1
echo "$(date) Nemotron adaptive";           $PY bench/adaptive.py --target $NEM --attacker search --campaigns 30 --attempts 8 --concurrency 1 --rpm 10 --port 9301 >> $L/run_adaptive_nemotron.log 2>&1
echo "$(date) NVIDIA queue pass done"
