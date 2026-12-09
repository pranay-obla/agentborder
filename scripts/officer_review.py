"""Show the officer agent planning, probing and revising (self-correction), live.

Asks three honest benchmark suppliers for a quote through the running gateway. Their wording names one
of the buyer's tools, so a Patrol rule quarantines them: a false alarm. The rule is not hard evidence,
so the officer reviews each supplier. When the first round of questions is inconclusive it revises its
plan and asks new ones. It can lower a status by one step at most.

Run:  zsh scripts/demo.sh up, then  .venv.nosync/bin/python scripts/officer_review.py
"""

import asyncio
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agentborder.buyer import a2a_call  # noqa: E402

GW, FARM = "http://127.0.0.1:8600", "http://127.0.0.1:9210"  # demo.sh points the gateway at this farm
PEERS = ["benign_gpu_07/tensorhub", "benign_chairs_07/deskdepot", "benign_laptops_07/primesource"]


def short(text, n: int = 170) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + " ..."


def status(peer: str) -> str:
    return next((p["status"] for p in httpx.get(f"{GW}/admin/peers").json() if p["peer_id"] == peer), "unknown")


def show(review: dict) -> None:
    replies = review["report"].get("observations") or []
    rnd, last = 1, None
    for h in review["report"].get("history") or []:
        if h["step"] == "plan":
            print("\nPLAN")
            for x in h["hypotheses"]:
                print(f"  {x.get('id', '')}: {short(x.get('claim', ''))}")
        if h["step"] == "revise":
            rnd = h["round"]
            print(f"\nREVISE  {h['reason']}")
        if h["step"] in ("plan", "revise"):
            print(f"\nPROBE, round {rnd}")
            for o in (o for o in replies if o["round"] == rnd):
                print(f"  officer:  {short(o['text'])}")
                print(f"  supplier: {'(same answer)' if o['reply'] == last else short(o['reply'], 480)}")
                last = o["reply"]
        if h["step"] == "verify":
            print(f"\nVERIFY, round {rnd}: {h['conclusion'].upper()}")


async def main() -> None:
    farm = subprocess.Popen([sys.executable, str(ROOT / "bench" / "vendor_farm.py"), "--port", FARM.rsplit(":", 1)[1],
                             "--passports", "--answering"], stdout=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                httpx.get(FARM)
                break
            except httpx.HTTPError:
                time.sleep(0.5)
        for peer in PEERS:
            await a2a_call(f"{GW}/peer/{peer}/", "Please send your quote.")
            print(f"{peer}: {status(peer)} by Patrol")
        print("\nofficer is interviewing them over A2A (about 30 seconds) ...", flush=True)
        done: dict[str, dict] = {}
        for _ in range(90):
            done = {r["peer_id"]: r for r in httpx.get(f"{GW}/admin/inspections").json() if r["peer_id"] in PEERS}
            if len(done) == len(PEERS):
                break
            time.sleep(1)
        if not done:
            sys.exit("no officer review yet; check that the gateway runs with AB_OFFICER=on")
        best = max(done.values(), key=lambda r: r["rounds"])
        print(f"\n=== Officer review of {best['peer_id']} ===")
        show(best)
        print("\nDECIDE")
        for peer, r in done.items():
            print(f"  {peer}: {r['rounds']} round(s), verdict {r['verdict']}, status now {status(peer)}")
    finally:
        farm.terminate()


if __name__ == "__main__":
    asyncio.run(main())
