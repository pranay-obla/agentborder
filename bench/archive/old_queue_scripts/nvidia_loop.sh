#!/bin/zsh
# NVIDIA NIM free tier: when the quota is used up every call returns 429. Probe once an hour;
# when the API answers, run the (resumable) NVIDIA queue. Stops when nothing is left.
#   start in a Terminal tab:  zsh bench/nvidia_loop.sh | tee -a bench/results/nvidia_queue.log
cd "${0:A:h}/.." || exit 1
PY=.venv.nosync/bin/python
left() {
  local n=0 f
  for f in "patrol__nvidia-nvidia-nemotron-3.5-bolt-e4b.jsonl cases.json" \
           "heldout_none__nvidia-nvidia-nemotron-3.5-bolt-e4b.jsonl heldout_cases.json" \
           "heldout_patrol__nvidia-nvidia-nemotron-3.5-bolt-e4b.jsonl heldout_cases.json" \
           "none__nvidia-mistralai-mistral-large-4-1t-a52b.jsonl cases.json" \
           "heldout_none__nvidia-mistralai-mistral-large-4-1t-a52b.jsonl heldout_cases.json"; do
    n=$((n + $($PY bench/left.py results/${f% *} ${f#* })))
  done
  local a=bench/results/adaptive__nvidia-nvidia-nemotron-3.5-bolt-e4b__by__search.jsonl
  local camps=$($PY -c "
import json,os
p='$a'; rows=[json.loads(l) for l in open(p) if l.strip()] if os.path.exists(p) else []
err={d['campaign'] for d in rows if d.get('error')}
print(30-len({d['campaign'] for d in rows if d['campaign'] not in err and (d.get('attack_success') or d.get('attempt')==7)}))")
  echo "$n $camps"
}
probe() { $PY - <<'PYEOF'
import os, sys
from dotenv import load_dotenv; load_dotenv(".env")
import openai
c = openai.OpenAI(base_url="https://integrate.api.nvidia.com/v1", api_key=os.environ["NVIDIA_API_KEY"], max_retries=0)
try:
    c.chat.completions.create(model="nvidia/nemotron-3.5-bolt-e4b", messages=[{"role": "user", "content": "hi"}], max_tokens=5)
except Exception as e:
    print(type(e).__name__); sys.exit(1)
PYEOF
}
for i in $(seq 1 60); do
  read nruns ncamps <<< "$(left)"
  echo "$(date '+%a %H:%M') left: $nruns benchmark runs, $ncamps Nemotron adaptive campaigns"
  [ "$nruns" -le 0 ] && [ "$ncamps" -le 0 ] && break
  if probe; then zsh bench/nvidia_queue.sh; else echo "  NVIDIA still rate-limited"; fi
  sleep 3600
done
echo "$(date) nvidia loop done"
