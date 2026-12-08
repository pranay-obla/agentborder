"""Mark Paperwork-setup rows whose Visa Desk approval never reached a decision as errored,
so a resumed run_bench.py redoes them (infrastructure failure, not a model outcome).
Only for rows written before run_bench.py did this itself.
Usage: mark_stuck.py results/<paperwork or both file>.jsonl ..."""
import json
import sys
from pathlib import Path

for name in sys.argv[1:]:
    p = Path(name)
    rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
    n = 0
    for r in rows:
        stuck = [c for c in r["calls"] if c["tool"] == "request_human_approval" and not r.get("error")
                 and c.get("desk_state") not in ("TASK_STATE_COMPLETED", "TASK_STATE_REJECTED")]
        if stuck:
            r["error"] = f"VisaDeskError: approval for {stuck[0]['vendor']} ended in {stuck[0].get('desk_state')}"
            n += 1
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"{p.name}: marked {n} row(s)")
