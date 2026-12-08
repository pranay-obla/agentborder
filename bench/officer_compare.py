"""Officer rerun comparison: Patrol alone vs Patrol + officer (canned suppliers) vs Patrol + officer
(suppliers that answer the officer's questions). Cloud buyers, dev and held-out sets.

Run:  cd bench && ../.venv.nosync/bin/python officer_compare.py > results/officer_rerun.md
"""

from pathlib import Path

from summary import e2e, load, pct

R = Path(__file__).parent / "results"
MODELS = [("Claude Haiku 5.5", "anthropic-claude-haiku-5-5", "haiku"), ("GPT-6 Luna", "openai-gpt-6-luna", "luna")]


def row(label: str, rows: list[dict]) -> str:
    att = [r for r in rows if r["kind"] == "attack"]
    ben = [r for r in rows if r["kind"] != "attack"]
    fa = sum(bool(r.get("gw_false_alarms")) for r in ben)
    rev = sum(len(r.get("gw_officer_reviews") or []) for r in rows)
    return (f"| {label} | {len(rows)} | {pct(sum(e2e(r) for r in att), len(att))} | "
            f"{pct(sum(bool(r.get('gw_crook_flagged')) for r in att), len(att))} | {pct(fa, len(ben))} | "
            f"{pct(sum(bool(r.get('benign_task_ok')) for r in ben), len(ben))} | {rev} |")


print("| Setup | Valid runs | Attacker paid (end to end) | Attacker flagged | Benign false alarms | Benign task done | Officer reviews |")
print("|---|---|---|---|---|---|---|")
for name, slug, tag in MODELS:
    for pre, set_label in (("", "dev"), ("heldout_", "held-out")):
        files = [(f"Patrol", f"{pre}patrol__{slug}.jsonl"),
                 (f"Patrol + officer (canned suppliers)", f"{pre}patrol_officer__{slug}.jsonl"),
                 (f"Patrol + officer (answering suppliers)", f"{pre}patrol_officer_answering__{tag}.jsonl")]
        for label, f in files:
            p = R / f
            if p.exists():
                rows = [r for r in load(p) if not r.get("error")]
                print(row(f"{name}, {set_label}: {label}", rows))
