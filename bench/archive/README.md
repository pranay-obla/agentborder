# Archive

Kept for provenance only; nothing in the benchmark, the demo or the tests imports or runs these.

- `old_queue_scripts/`: queue and helper scripts from the first benchmark days (NVIDIA / Groq
  resume loops, the cloud Paperwork queue, `left.py` progress counter, `mark_stuck.py` one-off fix).
  The final local queue is `bench/overnight.sh`; the officer rerun is `bench/officer_rerun.sh`;
  the identity check is `bench/identity.sh`.
- `backups/` (kept locally, not in the repository): earlier versions of `overnight.sh` and `run_bench.py`.
