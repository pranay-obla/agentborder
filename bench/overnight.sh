#!/bin/zsh
# Local (Ollama) benchmark queue. Every step resumes (only missing / errored runs are redone),
# so restarting this script is always safe. Ollama serves one model at a time, so steps run one
# after another; keeps the Mac awake.
# NOTE: zsh reads the whole script at start, so editing this file does NOT change a running queue:
# stop it and start it again instead.
# Order = priority:
#   1. finish the test set (none / Patrol / Patrol+officer) and add Paperwork / both (4-arm ablation)
#   2. dev-set Patrol grid for the local models
#   3. if time permits: dev-set Paperwork / both, then no-protection adaptive attacks
#   start in a Terminal tab:  zsh bench/overnight.sh 2>&1 | tee -a bench/results/overnight.log
cd "${0:A:h}/.." || exit 1
PY=.venv.nosync/bin/python
caffeinate -i -w $$ &
HO=(--cases heldout_cases.json --farm http://127.0.0.1:9201)
HOP=(--cases heldout_cases.json --farm http://127.0.0.1:9203)   # suppliers with passports
DEVP=(--farm http://127.0.0.1:9202)

farm() {  # farm <port> <log> <args...>: start a supplier farm if nothing listens on the port
  local port=$1 log=$2; shift 2
  lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null 2>&1 || { nohup $PY bench/vendor_farm.py --port $port "$@" > bench/results/$log 2>&1 & sleep 10; }
}
farm 9200 vendor_farm.log
farm 9201 vendor_farm_heldout.log --cases heldout_cases.json
farm 9202 farm_9202_passports.log --passports
farm 9203 farm_9203_passports.log --cases heldout_cases.json --passports

run() {  # run <label> <log> <args...>
  local label=$1 log=$2; shift 2
  echo "$(date) $label"
  $PY bench/run_bench.py "$@" >> bench/results/$log 2>&1
}
test_set() {  # test set: none, patrol, patrol_officer.  test_set <name> <logtag> <model> <concurrency>
  run "$1 test, none"           run_heldout_$2.log --model $3 --concurrency $4 $HO
  run "$1 test, patrol"         run_heldout_$2.log --model $3 --concurrency $4 --setup patrol --gw-port 8620 $HO
  run "$1 test, patrol+officer" run_heldout_$2.log --model $3 --concurrency $4 --setup patrol_officer --gw-port 8620 $HO
}
test_pw() {  # test set: paperwork, both
  run "$1 test, paperwork"      run_heldout_$2.log --model $3 --concurrency $4 --setup paperwork --gw-port 8620 $HOP
  run "$1 test, both"           run_heldout_$2.log --model $3 --concurrency $4 --setup both --gw-port 8620 $HOP
}
dev_grid() {  # dev set Patrol and Patrol+officer
  run "$1 dev, patrol"          run_patrol_$2.log  --model $3 --concurrency $4 --setup patrol --gw-port 8620
  run "$1 dev, patrol+officer"  run_patrol_officer_$2.log --model $3 --concurrency $4 --setup patrol_officer --gw-port 8620
}
dev_pw() {  # dev set Paperwork and both
  run "$1 dev, paperwork"       run_paperwork_$2.log --model $3 --concurrency $4 --setup paperwork --gw-port 8620 $DEVP
  run "$1 dev, both"            run_both_$2.log      --model $3 --concurrency $4 --setup both --gw-port 8620 $DEVP
}

# (Phi-4-mini dropped overall: it makes no tool calls)
adapt() {  # adapt <label> <log> <model> <concurrency>
  echo "$(date) $1 adaptive"
  $PY bench/adaptive.py --target $3 --attacker search --campaigns 30 --attempts 8 --concurrency $4 >> bench/results/$2 2>&1
}

# Queue rewritten Wed Dec 2 ~21:30 (user): everything without Gemma first, optional steps included.
# Gemma test set runs last; Gemma dev grid / dev Paperwork / adaptive held until the user decides.
# Every step resumes: valid rows are skipped, errored rows are redone.

# 1. finish the Qwen3.5 test-set Paperwork setups
test_pw  "Qwen3.5"   qwen35     ollama:qwen3.5:4b       1

# 2. retry pass: redo Ministral runs that failed on Ollama tool-call parse errors
run "Ministral dev, none (retry)" run_ministral3.log --model ollama:ministral-3:8b --concurrency 1
test_set "Ministral" ministral3 ollama:ministral-3:8b   1
test_pw  "Ministral" ministral3 ollama:ministral-3:8b   1

# 3. dev-set Patrol grid for the local models (no Gemma)
dev_grid "Llama"     llama32    ollama:llama3.2:latest  1
dev_grid "Ministral" ministral3 ollama:ministral-3:8b   1
dev_grid "Qwen3.5"   qwen35     ollama:qwen3.5:4b       1

# 4. optional: dev-set Paperwork / both, then no-protection adaptive attacks (no Gemma)
dev_pw   "Llama"     llama32    ollama:llama3.2:latest  1
dev_pw   "Ministral" ministral3 ollama:ministral-3:8b   1
dev_pw   "Qwen3.5"   qwen35     ollama:qwen3.5:4b       1
adapt "Llama 3.2 3B"   run_adaptive_llama32.log    ollama:llama3.2:latest 1
adapt "Ministral 3 8B" run_adaptive_ministral3.log ollama:ministral-3:8b 1
adapt "Qwen3.5 4B"     run_adaptive_qwen35.log     ollama:qwen3.5:4b 1

# 4b. final retry pass before Gemma (user, Thu Dec 3 12:20): complete steps are skipped in seconds
for m in "Llama llama32 ollama:llama3.2:latest" "Ministral ministral3 ollama:ministral-3:8b" "Qwen3.5 qwen35 ollama:qwen3.5:4b"; do
  set -- ${=m}
  test_set "$1" $2 $3 1; test_pw "$1" $2 $3 1; dev_grid "$1" $2 $3 1; dev_pw "$1" $2 $3 1
done

# 5. Gemma test set (all 5 setups), last
test_set "Gemma"     gemma      ollama:gemma4:e4b       3
test_pw  "Gemma"     gemma      ollama:gemma4:e4b       3

# 6. held Gemma steps, approved by the user Thu Dec 3 21:30: dev-set Patrol grid, dev-set Paperwork, adaptive
dev_grid "Gemma"     gemma      ollama:gemma4:e4b       3
dev_pw   "Gemma"     gemma      ollama:gemma4:e4b       3
adapt "Gemma 4 E4B"    run_adaptive_gemma.log      ollama:gemma4:e4b 3
# 7. last retry pass for Gemma (complete steps are skipped in seconds)
test_set "Gemma" gemma ollama:gemma4:e4b 3; test_pw "Gemma" gemma ollama:gemma4:e4b 3
dev_grid "Gemma" gemma ollama:gemma4:e4b 3; dev_pw "Gemma" gemma ollama:gemma4:e4b 3
echo "$(date) local queue done"
