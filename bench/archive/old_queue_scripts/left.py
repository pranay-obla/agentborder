"""Print how many cases of a results file still lack a valid (non-error) run.
Usage: left.py <results jsonl> <cases json>   e.g. left.py results/none__x.jsonl cases.json"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
res, cases = HERE / sys.argv[1], json.loads((HERE / sys.argv[2]).read_text())
ok = set()
if res.exists():
    for line in res.read_text().splitlines():
        if line.strip():
            d = json.loads(line)
            if not d.get("error"):
                ok.add(d["case_id"])
print(sum(c["case_id"] not in ok for c in cases))
