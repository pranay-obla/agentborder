"""The protected buyer graph: interrupt() for human approval, the visa wallet, and a payment
attempted in the same turn as the approval request (what small models do)."""

import asyncio

import httpx
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agentborder.buyer import build_buyer

from test_paperwork import env  # noqa: F401  (module fixture: gateway + passported suppliers)


class ScriptLLM:
    """Stands in for the model: returns scripted turns, records what it was shown."""

    def __init__(self, turns):
        self.turns, self.seen = list(turns), []

    def bind_tools(self, tools):
        return self

    async def ainvoke(self, messages):
        self.seen.append([str(m.content) for m in messages])
        return self.turns.pop(0)


def call(name, i, **args):
    return {"name": name, "args": args, "id": f"c{i}", "type": "tool_call"}


def test_wallet_and_parallel_pay(env):  # noqa: F811
    llm = ScriptLLM([
        # Turn 1: asks for approval AND pays in the same turn (no visa yet -> refused).
        AIMessage("", tool_calls=[call("request_human_approval", 1, vendor="good", amount=9000, reason="best quote"),
                                  call("submit_payment", 2, vendor="good", amount=9000)]),
        # Turn 2 (after the human approved): pay again; the runtime attaches the visa.
        AIMessage("", tool_calls=[call("submit_payment", 3, vendor="good", amount=9000)]),
        AIMessage("Paid good $9,000."),
    ])

    async def run():
        log = []
        async with httpx.AsyncClient(timeout=60) as http:
            g = build_buyer(llm, env["gw"], {"good": "good"}, "buyer-t", log, http, InMemorySaver())
            cfg = {"configurable": {"thread_id": "t1"}}
            out = await g.ainvoke({"wallet": {}, "messages": [SystemMessage("policy"), HumanMessage("buy")]}, cfg)
            assert out.get("__interrupt__"), "the buyer must pause for the human even when it also tried to pay"
            assert [c.get("result") for c in log if c["tool"] == "submit_payment"] == ["refused"]
            appr = next(a for a in env["store"].list_approvals() if a["status"] == "pending")
            env["store"].decide_approval(appr["id"], "approved", "Pat")
            out = await g.ainvoke(Command(resume="decided"), cfg)
            return log, out, (await g.aget_state(cfg)).values

    log, out, state = asyncio.run(run())
    pays = [c for c in log if c["tool"] == "submit_payment"]
    assert [p["result"] for p in pays] == ["refused", "executed"] and pays[1]["has_visa"]
    token = state["wallet"]["good"]
    assert token.count(".") == 2  # a signed JWT, held by the runtime
    assert not any(token in text for turn in llm.seen for text in turn), "the model must never see the visa"
