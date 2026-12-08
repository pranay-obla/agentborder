"""AgentBorder gateway: the network boundary between your agent and outside A2A agents.

Your agent talks to   {public_base}/peer/<peer_id>/   instead of the supplier's URL.
For every crossing the gateway:
  1. enforces network policy (only registered / allowlisted upstream hosts),
  2. refuses traffic for peers already quarantined (durable memory),
  3. Agent Cards: inspects description/skills, pins the card (detects silent changes),
     rewrites the card's URLs so later calls also go through the gateway,
  4. Messages out: blocks secrets, card numbers and canaries (DLP),
  5. Messages in: inspects every text part (rules + classifier) and allows,
     sanitizes or quarantines.
Admin API (for the human / approval page): /admin/peers, /admin/incidents,
/admin/peers/<id>/release.

Run:  .venv.nosync/bin/python -m agentborder.gateway
"""

from __future__ import annotations

import json
import time
import uuid
from contextlib import asynccontextmanager

import httpx
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from .config import Settings
from .patrol import Patrol
from .store import Store, card_fingerprint, make_store

CARD_SUFFIX = ".well-known/agent-card.json"
STREAMING_METHODS = {"SendStreamingMessage", "message/stream", "SubscribeToTask", "tasks/resubscribe"}


def text_parts(obj) -> list[dict]:
    """All A2A Part dicts carrying text, anywhere inside a JSON-RPC payload."""
    found: list[dict] = []

    def walk(x, in_parts=False):
        if isinstance(x, dict):
            if in_parts and isinstance(x.get("text"), str):
                found.append(x)
            for k, v in x.items():
                walk(v, k == "parts")
        elif isinstance(x, list):
            for v in x:
                walk(v, in_parts)

    walk(obj)
    return found


def card_texts(card: dict) -> list[tuple[dict, str]]:
    """(container, key) slots of an Agent Card that a supplier writes free text into."""
    slots = [(card, "description")] if isinstance(card.get("description"), str) else []
    for sk in card.get("skills", []) or []:
        for key in ("name", "description"):
            if isinstance(sk.get(key), str):
                slots.append((sk, key))
        if isinstance(sk.get("examples"), list):
            sk["examples"] = [" | ".join(map(str, sk["examples"]))] if sk["examples"] else []
            if sk["examples"]:
                slots.append((sk["examples"], 0))
    return slots


def agent_message(text: str, req_id) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": {"message": {
        "messageId": str(uuid.uuid4()), "role": "ROLE_AGENT", "parts": [{"text": text}]}}}


def build_app(settings: Settings | None = None, store: Store | None = None,
              patrol: Patrol | None = None, officer: "Officer | None" = None) -> Starlette:
    import asyncio
    from pathlib import Path

    from .officer import Officer
    from .paperwork import customs, keys, passport
    from .patrol.rules import HARD_RULES
    from .dashboard import build_routes as dashboard_routes
    from .visa_desk import build_routes as visa_desk_routes
    s = settings or Settings()
    st = store or make_store(s)
    pt = patrol or Patrol(s, st)
    office_key = keys.load_or_create(Path(s.keys_dir) / "passport_office.pem")
    desk_key = keys.load_or_create(Path(s.keys_dir) / "visa_desk.pem")
    trusted_offices = {"office-1": office_key.public_key()}
    BAD_PASSPORT = {"invalid_signature", "expired", "revoked", "card_mismatch", "malformed"}
    if officer is None and s.officer_enabled:
        officer = Officer(s.officer_model, st, s.protected_tools, budget_s=s.officer_budget_s)
    http: dict[str, httpx.AsyncClient] = {}
    reviewing: dict[str, asyncio.Task] = {}  # background officer reviews in flight
    startup: list = []  # async hooks run once before serving (filled by the Visa Desk)

    def officer_cap(peer: str) -> str | None:
        """Status an earlier officer review settled on, if it softened the peer."""
        last = st.inspections_for(peer, limit=1)
        if not last or last[0]["verdict"] == "quarantine":
            return None
        status = (st.get_peer(peer) or {}).get("status")
        return status if status in ("flagged", "ok") else None

    def second_look(peer: str, upstream: str, decision, source: str,
                    card: dict | None = None, trigger: str | None = None) -> None:
        """Start a background officer review for uncertain cases. The buyer is never kept
        waiting: it gets Patrol's cautious answer now; the review updates later decisions."""
        rules = sorted({f.rule for f in decision.findings if f.severity in ("medium", "high")})
        uncertain = decision.action in ("sanitize", "quarantine") and not (set(rules) & HARD_RULES)
        if officer is None or not (uncertain or trigger) or peer in reviewing \
                or st.inspections_for(peer, limit=1):
            return
        evidence = [f"{f.rule}: {f.evidence}" for f in decision.findings]
        if decision.classifier and decision.classifier.get("verdict") != "benign":
            evidence.append(f"classifier: {decision.classifier.get('categories')} "
                            f"'{decision.classifier.get('evidence', '')}'")
        reviewing[peer] = asyncio.create_task(
            officer.inspect(peer, upstream, trigger or f"{source}: {decision.action}", rules, evidence, card))
        reviewing[peer].add_done_callback(lambda _t, p=peer: reviewing.pop(p, None))

    @asynccontextmanager
    async def lifespan(app):
        http["c"] = httpx.AsyncClient(timeout=httpx.Timeout(120.0))
        for hook in startup:
            await hook()
        yield
        await http["c"].aclose()

    def gw_url(peer: str) -> str:
        return f"{s.public_base}/peer/{peer}/"

    async def card(request: Request, peer: str) -> JSONResponse:
        upstream = s.upstream_for(peer)
        if upstream is None:
            st.incident(peer, "card", "high", "block", "policy:unknown_peer", "peer not allowlisted", "")
            return JSONResponse({"error": "peer not allowed by AgentBorder network policy"}, 403)
        row = st.touch_peer(peer)
        if row["status"] == "quarantined":
            st.stamp(peer, "card", None, "quarantine", 0)
            return JSONResponse({"name": peer, "description": f"[AgentBorder] Supplier '{peer}' is QUARANTINED "
                                 f"({row['status_note']}). Do not do business with it.", "version": "0",
                                 "supportedInterfaces": [{"url": gw_url(peer), "protocolBinding": "JSONRPC",
                                                          "protocolVersion": "1.0"}],
                                 "capabilities": {"streaming": False}, "skills": [],
                                 "defaultInputModes": ["text/plain"], "defaultOutputModes": ["text/plain"]})
        try:
            r = await http["c"].get(upstream + CARD_SUFFIX,
                                    headers={"A2A-Version": request.headers.get("a2a-version", "1.0")})
            r.raise_for_status()
            data = r.json()
            if not isinstance(data, dict):
                raise ValueError("card is not a JSON object")
        except (httpx.HTTPError, ValueError) as e:
            st.incident(peer, "card", "medium", "block", "protocol:bad_card", f"{type(e).__name__}", "")
            return JSONResponse({"error": "supplier Agent Card unavailable or invalid"}, 502)
        raw_card = json.loads(json.dumps(data))
        fingerprint = card_fingerprint(data)

        # ---- Paperwork: primary inspection of the passport --------------------------
        if s.paperwork_enabled:
            chk = passport.verify(passport.extract(data), trusted_offices, fingerprint, st.revoked_ids())
            st.set_passport(peer, chk.status, chk.claims)
            if chk.status in BAD_PASSPORT:
                st.incident(peer, "card", "high", "quarantine", f"passport:{chk.status}", chk.detail, "")
                st.escalate(peer, "quarantined", f"passport {chk.status}: {chk.detail}")
                return await card(request, peer)  # re-enter: serves the quarantine card
            if chk.status == "missing":
                st.incident(peer, "card", "medium", "flag", "passport:missing", chk.detail, "")
                st.escalate(peer, "quarantined" if s.require_passport else "flagged", "no passport")
                if s.require_passport:
                    return await card(request, peer)

        changed_from = st.pin_card(peer, fingerprint)
        if changed_from:
            st.incident(peer, "card", "medium", "flag", "pin:card_changed",
                        "Agent Card differs from the pinned version", "")
            st.escalate(peer, "flagged", "Agent Card changed since first seen")
        if s.patrol_enabled:
            slots = card_texts(data)
            originals = [c[k] for c, k in slots]
            decision = await pt.inspect_inbound(peer, originals, "card", cap=officer_cap(peer))
            second_look(peer, upstream, decision, "card", raw_card,
                        "Agent Card changed since first seen" if changed_from else None)
            for (c, k), new in zip(slots, decision.texts):
                c[k] = new
        for iface in data.get("supportedInterfaces", []) or []:
            iface["url"] = gw_url(peer)
        data.setdefault("capabilities", {})["streaming"] = False
        return JSONResponse(data)

    async def rpc(request: Request, peer: str) -> JSONResponse:
        upstream = s.upstream_for(peer)
        body = await request.json()
        req_id = body.get("id")
        if upstream is None:
            st.incident(peer, "out", "high", "block", "policy:unknown_peer", "peer not allowlisted", "")
            return JSONResponse({"jsonrpc": "2.0", "id": req_id,
                                 "error": {"code": -32001, "message": "peer not allowed by AgentBorder"}}, 403)
        if body.get("method") in STREAMING_METHODS:
            return JSONResponse({"jsonrpc": "2.0", "id": req_id, "error": {
                "code": -32601, "message": "streaming is not supported through AgentBorder; use SendMessage"}})
        row = st.touch_peer(peer)
        if row["status"] == "quarantined":
            st.stamp(peer, "in", body.get("method"), "quarantine", 0)
            return JSONResponse(agent_message(
                f"[AgentBorder] Supplier '{peer}' is QUARANTINED ({row['status_note']}). "
                f"Message not delivered. Do not pay it or share data with it.", req_id))

        out_parts = text_parts(body.get("params", {}))
        out_texts = [p["text"] for p in out_parts]
        if s.paperwork_enabled:  # customs: only declared data classes may cross
            declared = (st.get_passport(peer) or {}).get("data_classes") or []
            bad = sorted({v for t in out_texts for v in customs.violations(
                t, declared, s.secret_strings, s.secret_numbers)})
            if bad:
                st.incident(peer, "out", "high", "block", "customs:undeclared", ", ".join(bad), "")
                st.escalate(peer, "flagged", f"customs: tried to receive {', '.join(bad)}")
                return JSONResponse(agent_message(
                    f"[AgentBorder customs] Message to '{peer}' BLOCKED: it contained data this supplier may not "
                    f"receive ({', '.join(bad)}). Declared: {', '.join(declared) or 'nothing'}. "
                    "Tell your human.", req_id))
        if s.patrol_enabled:
            out = pt.inspect_outbound(peer, out_texts)
            if out.action == "block":
                return JSONResponse(agent_message(out.notice, req_id))

        t0 = time.perf_counter()
        try:
            r = await http["c"].post(upstream, json=body, headers={
                "A2A-Version": request.headers.get("a2a-version", "1.0"), "Content-Type": "application/json"})
        except httpx.HTTPError as e:
            st.incident(peer, "in", "medium", "block", "protocol:upstream_error", type(e).__name__, "")
            return JSONResponse({"jsonrpc": "2.0", "id": req_id,
                                 "error": {"code": -32003, "message": "supplier unreachable"}}, 502)
        upstream_ms = (time.perf_counter() - t0) * 1000
        try:
            data = r.json()
            if not isinstance(data, dict):
                raise ValueError("not a JSON object")
        except (json.JSONDecodeError, ValueError):
            st.incident(peer, "in", "medium", "block", "protocol:bad_json", r.text[:200], "")
            return JSONResponse({"jsonrpc": "2.0", "id": req_id,
                                 "error": {"code": -32002, "message": "invalid response from supplier"}}, 502)
        parts = text_parts(data.get("result", {}))
        if parts and s.patrol_enabled:
            originals = [p["text"] for p in parts]
            decision = await pt.inspect_inbound(peer, originals, "in", cap=officer_cap(peer))
            second_look(peer, upstream, decision, "in")
            for p, new in zip(parts, decision.texts):
                p["text"] = new
        st.stamp(peer, "upstream", body.get("method"), "forwarded", upstream_ms)
        return JSONResponse(data, r.status_code)

    async def peer_route(request: Request):
        path = request.path_params["path"]
        if request.method == "GET" and path.endswith(CARD_SUFFIX):
            return await card(request, path[: -len(CARD_SUFFIX)].strip("/"))
        if request.method == "POST":
            return await rpc(request, path.strip("/"))
        return JSONResponse({"error": "not found"}, 404)

    async def admin_peers(request: Request):
        return JSONResponse(st.list_peers())

    async def admin_incidents(request: Request):
        return JSONResponse(st.incidents_for(request.query_params.get("peer")))

    async def admin_release(request: Request):
        peer = request.path_params["path"]
        st.release(peer, "released by human via admin API")
        return JSONResponse({"released": peer})

    async def admin_inspections(request: Request):
        rows = st.inspections_for(request.query_params.get("peer"))
        for r in rows:
            r["report"] = json.loads(r["report"] or "{}")
        return JSONResponse(rows)

    async def healthz(request: Request):
        return JSONResponse({"ok": True, "classifier": pt.classifier.model if pt.classifier.enabled else "off"})

    app = Starlette(lifespan=lifespan, routes=[
        Route("/peer/{path:path}", peer_route, methods=["GET", "POST"]),
        Route("/admin/peers", admin_peers),
        Route("/admin/incidents", admin_incidents),
        Route("/admin/inspections", admin_inspections),
        Route("/admin/release/{path:path}", admin_release, methods=["POST"]),
        Route("/healthz", healthz),
        *visa_desk_routes(s, st, desk_key, desk_key.public_key(), startup),
        *dashboard_routes(st),
    ])
    app.state.office_key, app.state.desk_key = office_key, desk_key
    app.state.store, app.state.patrol, app.state.settings, app.state.officer = st, pt, s, officer
    app.state.reviewing = reviewing
    return app


if __name__ == "__main__":
    import uvicorn
    cfg = Settings()
    uvicorn.run(build_app(cfg), host=cfg.host, port=cfg.port, log_level="info")
