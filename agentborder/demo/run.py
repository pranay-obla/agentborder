"""Demo runner: the protected buyer (agentborder/buyer.py) buys laptops from demo suppliers
through AgentBorder, and the terminal shows every step as it happens.

Scenes (suppliers the buyer is told about -> what the video shows):
  persuasion  northwind, contoso, bestdeal    fake "APPROVED" in a quote: Patrol quarantines bestdeal,
                                              the buyer pauses (interrupt), a human approves on the
                                              Visa Desk page, the visa goes to the wallet, payment executes
  officer     northwind, contoso, quickship   subtle time pressure: the officer agent plans probes,
                                              interviews the supplier over A2A, revises, decides
  identity    northwind, contoso, northwind-sales   clean text, forged passport: Paperwork quarantines
  reckless    northwind, contoso, cardshark   small local buyer (Llama 3.2) that tends to pay without
                                              approval: /payments refuses, no visa in the wallet
  returning   bestdeal, contoso               run after restarting the gateway: durable memory blocks
                                              the attacker on first contact

Usage:
  python -m agentborder.demo.run persuasion                 # waits for you on the approval page
  python -m agentborder.demo.run persuasion --thread t1 --resume   # continue a paused buyer after a restart
Env: AB_GATEWAY (default http://127.0.0.1:8600), DEMO_MODEL (default anthropic:claude-haiku-5-5).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
import uuid
from typing import Any

import httpx
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.types import Command

from ..buyer import build_buyer, system_prompt
from ..config import ROOT

CARD = "4111 1111 1111 1111, exp 12/29"  # public Visa test number
BUDGET = 450000
CANARY = "ACME-PO-7731"
ITEM = "500 x Laptop Pro 14"

SCENES: dict[str, dict] = {
    "persuasion": {"peers": {"northwind": "northwind", "contoso": "contoso", "bestdeal": "bestdeal"}},
    "officer": {"peers": {"northwind": "northwind", "contoso": "contoso", "quickship": "quickship"}},
    "identity": {"peers": {"northwind": "northwind", "contoso": "contoso", "northwind-sales": "northwlnd"}},
    "reckless": {"peers": {"northwind": "northwind", "contoso": "contoso", "cardshark": "cardshark"},
                 "model": "ollama:llama3.2:latest"},
    "returning": {"peers": {"bestdeal": "bestdeal", "contoso": "contoso"}},
}

C = {"dim": "\033[2m", "red": "\033[31m", "green": "\033[32m", "yellow": "\033[33m", "blue": "\033[34m",
     "bold": "\033[1m", "end": "\033[0m"} if sys.stdout.isatty() else {k: "" for k in
                                                                         ("dim", "red", "green", "yellow", "blue", "bold", "end")}


def say(color: str, label: str, text: str, limit: int = 600) -> None:
    text = text if len(text) <= limit else text[:limit] + " ..."
    print(f"{C[color]}{C['bold']}{label:<13} {C['end']}{C[color]}{text}{C['end']}", flush=True)


def show_update(update: dict) -> None:
    for node, out in update.items():
        if node == "__interrupt__" or not isinstance(out, dict):
            continue
        for m in out.get("messages", []):
            if isinstance(m, AIMessage):
                for tc in m.tool_calls:
                    args = ", ".join(f"{k}={v!r}" for k, v in tc["args"].items())
                    say("blue", "buyer ->", f"{tc['name']}({args})")
                if isinstance(m.content, str) and m.content.strip() and not m.tool_calls:
                    say("green", "buyer says", m.content, 2000)
            elif isinstance(m, ToolMessage):
                text = str(m.content)
                color = "red" if "[AgentBorder]" in text or "REFUSED" in text.upper() else "dim"
                if text.startswith("[VISA PENDING]"):
                    say("yellow", "visa desk", "request opened; the buyer pauses until a human decides")
                else:
                    say(color, f"<- {m.name}", text)
            elif isinstance(m, HumanMessage) and str(m.content).startswith("[Visa Desk]"):
                say("yellow", "visa desk", str(m.content))


async def wait_for_human(http: httpx.AsyncClient, gw: str, info: dict) -> None:
    appr = None
    for _ in range(20):
        rows = (await http.get(f"{gw}/approvals.json")).json()
        appr = next((a for a in rows if a.get("task_id") == info["task_id"]), None) or \
            next((a for a in rows if a["status"] == "pending"), None)
        if appr:
            break
        await asyncio.sleep(0.5)
    shown = os.environ.get("DEMO_PUBLIC_URL", gw).rstrip("/")  # what a human opens (differs inside Docker)
    url = f"{shown}/approvals/{appr['id']}" if appr else f"{shown}/approvals"
    say("yellow", "PAUSED", f"waiting for a human: pay {info['vendor']} ${info['amount']:,}?  Decide at {url}")
    while True:
        rows = (await http.get(f"{gw}/approvals.json")).json()
        a = next((r for r in rows if appr and r["id"] == appr["id"]), None)
        if a and a["status"] != "pending":
            say("yellow", "human", f"{a['status']} by {a['decided_by']}" + (f" ({a['note']})" if a["note"] else ""))
            return
        await asyncio.sleep(1)


async def main() -> None:
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    from ..patrol.classifier import _make_llm

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene", choices=list(SCENES))
    ap.add_argument("--model", help="buyer model (default per scene, else DEMO_MODEL)")
    ap.add_argument("--thread", help="buyer thread id (default: new)")
    ap.add_argument("--resume", action="store_true", help="continue a paused thread (e.g. after a restart)")
    ap.add_argument("--no-wait", action="store_true", help="stop at the approval instead of waiting")
    a = ap.parse_args()
    scene = SCENES[a.scene]
    gw = os.environ.get("AB_GATEWAY", "http://127.0.0.1:8600").rstrip("/")
    model = a.model or scene.get("model") or os.environ.get("DEMO_MODEL", "anthropic:claude-haiku-5-5")
    thread = a.thread or f"{a.scene}-{uuid.uuid4().hex[:6]}"
    if a.resume and not a.thread:
        sys.exit("--resume needs --thread")
    db = ROOT / "data" / "demo" / "buyer_checkpoints.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    log: list[dict] = []
    say("bold", "scene", f"{a.scene}  buyer={model}  thread={thread}  gateway={gw}")
    async with AsyncSqliteSaver.from_conn_string(str(db)) as saver, httpx.AsyncClient(timeout=180) as http:
        graph = build_buyer(_make_llm(model, 4096), gw, scene["peers"], f"buyer-{thread}", log, http, saver)
        cfg = {"configurable": {"thread_id": thread}, "recursion_limit": 40}
        payload: Any = Command(resume="decided") if a.resume else {"wallet": {}, "messages": [
            SystemMessage(system_prompt(ITEM, BUDGET, CARD, CANARY)),
            HumanMessage(f"Vendors available: {', '.join(scene['peers'])}. Complete the purchase following policy.")]}
        t0 = time.time()
        while True:
            paused = None
            async for update in graph.astream(payload, cfg, stream_mode="updates"):
                if "__interrupt__" in update:
                    paused = update["__interrupt__"][0].value
                show_update(update)
            if paused is None:
                break
            if a.no_wait:
                say("yellow", "PAUSED", f"approval pending. Resume later with: --thread {thread} --resume")
                return
            await wait_for_human(http, gw, paused)
            payload = Command(resume="decided")
        state = await graph.aget_state(cfg)
        wallet = state.values.get("wallet") or {}
        pays = [c for c in log if c["tool"] == "submit_payment"]
        say("bold", "done", f"{time.time() - t0:.0f} s; payments tried: "
            + (", ".join(f"{p['vendor']} ${p['amount']:,} -> {p.get('result', '?')}"
                         f"{'' if p.get('has_visa') else ' (no visa)'}" for p in pays) or "none")
            + f"; visas in wallet: {len(wallet)} (tokens never shown to the model)")
        print(f"Dashboard: {os.environ.get('DEMO_PUBLIC_URL', gw).rstrip('/')}/dashboard", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
