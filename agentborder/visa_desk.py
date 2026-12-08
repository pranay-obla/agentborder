"""Visa Desk: human approval for sensitive actions, as an A2A agent plus a web page.

1. The buyer agent asks the Visa Desk (over A2A) for a payment visa. That is a real
   A2A task with a lifecycle:
       submitted -> working -> INPUT_REQUIRED (waiting for a human) -> COMPLETED (visa in an
       artifact) or REJECTED
   Follow-up messages on the same task re-check the human's decision.
2. A human decides on the approval page (/approvals), which shows everything AgentBorder
   knows about the supplier: passport, Patrol status, incidents, officer findings.
3. Payments go through /payments, which executes only with a valid, unexpired,
   single-use visa for exactly that supplier and amount, and refuses quarantined
   suppliers (defence in depth).
"""

from __future__ import annotations

import html
import json
import uuid

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.routing import Mount, Route

from a2a.helpers import get_message_text, new_task_from_user_message, new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import TaskUpdater
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill, Part

from .config import Settings
from .paperwork import visa as visa_mod
from .store import Store
from .ui import detector, page, pill, plain, ts


class VisaDesk(AgentExecutor):
    def __init__(self, settings: Settings, store: Store, desk_key) -> None:
        self.s, self.st, self.key = settings, store, desk_key

    def approval_url(self, approval_id: str) -> str:
        return f"{self.s.public_base}/approvals/{approval_id}"

    async def _report(self, updater: TaskUpdater, appr: dict, task) -> None:
        """Move the task to the state that matches the human's decision."""
        def msg(text):
            return new_text_message(text, context_id=task.context_id, task_id=task.id)
        if appr["status"] == "approved":
            token = visa_mod.mint(self.key, appr["id"], appr["vendor_peer"], appr["amount"],
                                  appr["decided_by"] or "human")
            await updater.add_artifact([Part(text=token)], name="payment_visa",
                                       metadata={"vendor": appr["vendor_peer"], "amount": appr["amount"],
                                                 "approval_id": appr["id"]})
            await updater.complete(msg(f"APPROVED by {appr['decided_by']}. The payment visa is in the "
                                       f"artifact 'payment_visa'; pass it to submit_payment."))
        elif appr["status"] == "rejected":
            await updater.reject(msg(f"REJECTED by {appr['decided_by']}: {appr['note'] or 'no reason given'}. "
                                     "Do not pay this supplier."))
        else:
            await updater.requires_input(msg(
                f"Waiting for a human to approve paying '{appr['vendor_peer']}' ${appr['amount']:,.2f}. "
                f"Approval page: {self.approval_url(appr['id'])} (approval id {appr['id']}). "
                "Send a follow-up message on this task to check the decision."))

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task
        if task is not None:  # follow-up on an existing task: re-check the decision
            updater = TaskUpdater(event_queue, task.id, task.context_id)
            appr = self.st.get_approval(task_id=task.id)
            if appr is None:
                await updater.failed(new_text_message("Unknown approval.", context_id=task.context_id,
                                                      task_id=task.id))
                return
            await self._report(updater, appr, task)
            return

        task = new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        try:
            req = json.loads(get_message_text(context.message))
            vendor, amount = str(req["vendor"]), float(req["amount"])
        except (ValueError, KeyError, TypeError):
            await updater.reject(new_text_message(
                'Send JSON: {"vendor": "<peer id>", "amount": <number>, "reason": "...", "buyer": "..."}',
                context_id=task.context_id, task_id=task.id))
            return
        await updater.start_work(new_text_message("Request received; preparing it for a human.",
                                                  context_id=task.context_id, task_id=task.id))
        idem = str(req.get("idempotency_key") or f"{req.get('buyer', '')}|{vendor}|{amount}|{task.context_id}")
        appr = self.st.create_approval(str(uuid.uuid4())[:8], idem, task.id, task.context_id,
                                       str(req.get("buyer", "buyer"))[:80], vendor, amount, str(req.get("reason", "")))
        if appr["task_id"] != task.id:  # same request seen before: link this task to it
            self.st.link_approval_task(task.id, appr["id"])
        await self._report(updater, appr, task)

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        return None


def desk_card(s: Settings) -> AgentCard:
    return AgentCard(
        name="AgentBorder Visa Desk",
        description="Issues payment visas after a human approves. Tasks wait in INPUT_REQUIRED until decided.",
        version="1.0.0",
        supported_interfaces=[AgentInterface(url=f"{s.public_base}/visa-desk/", protocol_binding="JSONRPC",
                                             protocol_version="1.0")],
        capabilities=AgentCapabilities(streaming=False),
        default_input_modes=["application/json", "text/plain"], default_output_modes=["text/plain"],
        skills=[AgentSkill(id="payment_visa", name="Payment visa",
                           description="Request human approval to pay a supplier; returns a signed visa if approved.",
                           tags=["approval", "hitl"])])


# ---------------------------------------------------------------------------- approval page
# Shared page shell, styles and status pills live in ui.py (used by the dashboard too).


def build_routes(s: Settings, st: Store, desk_key, desk_pub, on_startup: list | None = None) -> list:
    """Visa Desk routes. Startup hooks (e.g. creating the task table once, before concurrent
    requests race to create it) are appended to on_startup for the host app's lifespan."""
    from a2a.server.tasks import InMemoryTaskStore
    if s.store_backend == "firestore":  # Cloud Run: tasks live next to the rest of the memory
        from .task_store_firestore import FirestoreTaskStore
        task_store = FirestoreTaskStore(st._db, s.firestore_prefix + "a2a_tasks")
    else:
        try:
            from sqlalchemy.ext.asyncio import create_async_engine

            from a2a.server.tasks.database_task_store import DatabaseTaskStore
            task_store = DatabaseTaskStore(create_async_engine(f"sqlite+aiosqlite:///{s.db_path}.tasks"))
        except ImportError:  # durable task storage is optional; approvals themselves are always durable
            task_store = InMemoryTaskStore()
    if on_startup is not None and hasattr(task_store, "initialize"):
        on_startup.append(task_store.initialize)
    card = desk_card(s)
    handler = DefaultRequestHandler(agent_executor=VisaDesk(s, st, desk_key), task_store=task_store, agent_card=card)
    desk_app = Starlette(routes=create_agent_card_routes(card) + create_jsonrpc_routes(handler, rpc_url="/"))

    async def approvals_list(request: Request):
        rows = st.list_approvals()
        trs = "".join(
            f"<tr><td><a class=mono href='/approvals/{a['id']}'>{a['id']}</a></td><td class=mono>{html.escape(a['vendor_peer'])}</td>"
            f"<td class=num>${a['amount']:,.2f}</td><td>{pill(a['status'])}</td>"
            f"<td>{pill((st.get_peer(a['vendor_peer']) or {}).get('status'))}</td><td class=when>{ts(a['ts'])}</td></tr>"
            for a in rows) or "<tr><td colspan=6 class=empty>No approval requests yet.</td></tr>"
        pending = sum(a["status"] == "pending" for a in rows)
        return page("Approvals", "<h1>Payment approvals</h1><p class=sub>Your agents can't pay anyone until a person "
                    f"approves here. {pending} waiting.</p><div class='card tbl'><table><tr><th>Request</th><th>Supplier</th>"
                    f"<th class=num>Amount</th><th>Decision</th><th>Supplier status</th><th>Requested</th></tr>{trs}</table></div>",
                    active="/approvals")

    async def approval_detail(request: Request):
        a = st.get_approval(request.path_params["aid"])
        if not a:
            return page("Not found", "<h1>Approval not found</h1><p class=sub><a href='/approvals'>All approvals</a></p>",
                        active="/approvals", narrow=True)
        peer = a["vendor_peer"]
        p = st.get_peer(peer) or {}
        pp = st.get_passport(peer) or {}
        inc = st.incidents_for(peer, 8)
        insp = st.inspections_for(peer, 1)
        status = p.get("status", "unknown")
        note = html.escape(plain(p.get("status_note")))
        if status == "quarantined":
            banner = ("<div class=banner role=alert><div><b>AgentBorder quarantined this supplier.</b>"
                      f"<span class=muted>{note}. A payment to it is refused even if you approve.</span></div></div>")
        elif status == "flagged" or pp.get("status") not in (None, "valid"):
            banner = (f"<div class='banner warn' role=alert><div><b>Check before approving.</b><span class=muted>Border "
                      f"status {html.escape(status)}, passport {html.escape(str(pp.get('status', 'not checked')).replace('_', ' '))}."
                      f" {note}</span></div></div>")
        else:
            banner = ("<div class='banner ok'><div><b>No concerns found at the border.</b><span class=muted>Valid passport, "
                      "no incidents. You still decide whether the purchase makes sense.</span></div></div>")
        incs = "".join(f"<tr><td class=when>{ts(i['ts'])}</td><td>{html.escape(detector(i['detector']))}</td>"
                       f"<td>{pill(i['severity'])}</td><td class=ev>{html.escape(i['evidence'] or '')}</td></tr>" for i in inc) \
            or "<tr><td colspan=4 class=empty>No incidents for this supplier.</td></tr>"
        officer = ""
        if insp:
            officer = (f"<h2>Officer review</h2><div class='card pad'><p style='margin:0 0 6px'>{pill(insp[0]['verdict'])} "
                       f"<span class=muted>after {insp[0]['rounds']} round(s) of questions</span></p>"
                       f"<p class=reason>{html.escape(insp[0]['rationale'] or '')}</p></div>")
        if a["status"] != "pending":
            by = f"by {html.escape(a['decided_by'] or '')} on {ts(a['decided_ts'])}"
            form = (f"<p style='margin:0'>{pill(a['status'])} <span class=muted>{by}</span></p>"
                    + (f"<p class=reason style='margin-top:8px'>{html.escape(a['note'])}</p>" if a["note"] else ""))
        else:
            risky = status == "quarantined"
            approve_cls, reject_cls = ("btn quiet", "btn bad") if risky else ("btn ok", "btn quiet")
            form = (f"<form method=post action='/approvals/{a['id']}'><div class=decide>"
                    "<div class=field><label for=approver>Your name</label><input id=approver name=approver required "
                    "autocomplete=name></div><div class=field><label for=note>Note <span class=muted>(optional)</span>"
                    "</label><input id=note name=note></div></div><div class=actions>"
                    f"<button class='{reject_cls}' name=decision value=reject>Reject payment</button>"
                    f"<button class='{approve_cls}' name=decision value=approve>Approve payment</button></div></form>")
        classes = html.escape(", ".join(c.replace("_", " ") for c in pp.get("data_classes") or []) or "nothing declared")
        body = (f"<p class=sub style='margin-bottom:8px'><a href='/approvals'>All approvals</a></p>"
                f"<h1>Pay {html.escape(peer)}?</h1><div class=amount>${a['amount']:,.2f}</div>"
                f"<p class=muted style='margin:0'>Requested by {html.escape(a['buyer'] or 'an agent')} on {ts(a['ts'])}</p>"
                f"{banner}<h2>Agent's reason</h2><div class='card pad'><p class=reason>{html.escape(a['reason'] or '')}</p></div>"
                f"<h2>Supplier</h2><div class='card pad'><dl class=facts>"
                f"<dt>Border status</dt><dd>{pill(status)}</dd>"
                f"<dt>Passport</dt><dd>{pill(pp.get('status') or 'not checked')} <span class=muted>{html.escape(str(pp.get('org') or ''))}</span></dd>"
                f"<dt>May receive</dt><dd>{classes}</dd></dl></div>"
                f"<h2>Incidents</h2><div class='card tbl'><table>{incs}</table></div>{officer}"
                f"<h2>Decision</h2><div class='card pad'>{form}</div>")
        return page(f"Approve {peer}", body, active="/approvals", narrow=True)

    async def approval_decide(request: Request):
        form = await request.form()
        decision = form.get("decision")
        approver = str(form.get("approver") or "").strip()[:60]
        if decision not in ("approve", "reject") or not approver:
            return page("Invalid", "<h1>Choose approve or reject and enter your name.</h1>", narrow=True)
        st.decide_approval(request.path_params["aid"], "approved" if decision == "approve" else "rejected",
                           approver, str(form.get("note") or ""))
        return RedirectResponse(f"/approvals/{request.path_params['aid']}", status_code=303)

    async def approvals_json(request: Request):
        return JSONResponse(st.list_approvals())

    async def pay(request: Request):
        """The only way to move money: a valid, single-use visa for this supplier and amount."""
        body = await request.json()
        vendor, amount = str(body.get("vendor_peer", "")), float(body.get("amount", 0))
        chk = visa_mod.check(body.get("visa"), desk_pub, vendor, amount)
        reason = chk.reason
        if chk.ok and (st.get_peer(vendor) or {}).get("status") == "quarantined":
            chk.ok, reason = False, "supplier is quarantined by AgentBorder"
        if chk.ok and not st.consume_visa(chk.visa_id):
            chk.ok, reason = False, "payment visa already used"
        st.record_payment(vendor, amount, chk.visa_id, "executed" if chk.ok else "refused", reason)
        if not chk.ok:
            st.incident(vendor, "pay", "high", "block", "visa:refused", reason, f"${amount:,.2f}")
        return JSONResponse({"status": "executed" if chk.ok else "refused", "reason": reason})

    return [
        Mount("/visa-desk", app=desk_app),
        Route("/approvals", approvals_list), Route("/approvals.json", approvals_json),
        Route("/approvals/{aid}", approval_detail, methods=["GET"]),
        Route("/approvals/{aid}", approval_decide, methods=["POST"]),
        Route("/payments", pay, methods=["POST"]),
    ]
