"""Both memory backends (SQLite locally, Firestore on Cloud Run) keep the same guarantees.

Firestore cases run against the local emulator and are skipped without it:
    gcloud emulators firestore start --host-port=127.0.0.1:8085 &
    FIRESTORE_EMULATOR_HOST=127.0.0.1:8085 GOOGLE_CLOUD_PROJECT=demo-agentborder pytest tests/test_store_contract.py
"""

import asyncio
import json
import os
import uuid

import httpx
import pytest

from agentborder.store import Store

EMULATOR = bool(os.environ.get("FIRESTORE_EMULATOR_HOST"))


def firestore_store(prefix=None):
    from agentborder.store_firestore import FirestoreStore
    return FirestoreStore(project=os.environ.get("GOOGLE_CLOUD_PROJECT", "demo-agentborder"),
                          prefix=prefix or f"t{uuid.uuid4().hex[:8]}_")


@pytest.fixture(params=["sqlite", pytest.param("firestore", marks=pytest.mark.skipif(
    not EMULATOR, reason="needs FIRESTORE_EMULATOR_HOST"))])
def st(request, tmp_path):
    return Store(str(tmp_path / "ab.db")) if request.param == "sqlite" else firestore_store()


def test_status_only_goes_up_and_officer_softens_one_step(st):
    st.touch_peer("r0/case/bestdeal")  # ids with "/" (benchmark peers) must work everywhere
    st.escalate("r0/case/bestdeal", "quarantined", "in: approval_claim")
    st.escalate("r0/case/bestdeal", "flagged", "weaker evidence later")
    assert st.get_peer("r0/case/bestdeal")["status"] == "quarantined"
    st.officer_set("r0/case/bestdeal", "ok", "looked fine in the interview")
    assert st.get_peer("r0/case/bestdeal")["status"] == "flagged"  # one step only
    st.release("r0/case/bestdeal", "human")
    assert st.get_peer("r0/case/bestdeal")["status"] == "ok"


def test_visits_incidents_card_pin_and_lists(st):
    st.touch_peer("a")
    assert st.touch_peer("a")["visits"] == 2
    st.incident("a", "in", "high", "quarantine", "rule:approval_claim", "pre-approved", "x")
    st.incident("a", "in", "medium", "sanitize", "classifier", "urgent", "y")
    assert st.get_peer("a")["incidents"] == 2
    assert [i["detector"] for i in st.incidents_for("a")] == ["classifier", "rule:approval_claim"]  # newest first
    assert st.pin_card("a", "fp1") is None and st.pin_card("a", "fp1") is None
    assert st.pin_card("a", "fp2") == "fp1"  # a changed card is reported
    st.stamp("a", "in", "SendMessage", "allow", 3.0)
    assert st.recent_stamps(5)[0]["verdict"] == "allow"
    assert [p["peer_id"] for p in st.list_peers()] == ["a"]


def test_approval_decided_once_idempotent_and_linked(st):
    a1 = st.create_approval("ap1", "buyer|contoso|9000", "task1", "ctx", "buyer", "contoso", 9000, "best")
    a2 = st.create_approval("ap2", "buyer|contoso|9000", "task2", "ctx", "buyer", "contoso", 9000, "again")
    assert a1["id"] == a2["id"] == "ap1"  # same request -> same approval
    st.link_approval_task("task2", "ap1")
    assert st.get_approval(task_id="task2")["id"] == "ap1"
    assert st.decide_approval("ap1", "approved", "Pat") is True
    assert st.decide_approval("ap1", "rejected", "Mallory") is False  # decided once
    assert st.get_approval("ap1")["status"] == "approved"
    assert [a["id"] for a in st.list_approvals()] == ["ap1"]


def test_visa_single_use_passports_payments(st):
    assert st.consume_visa("v1") is True and st.consume_visa("v1") is False
    st.set_passport("contoso", "valid", {"sub": "contoso", "org": "Contoso Inc", "data_classes": ["street_address"],
                                         "jti": "p1"})
    assert st.get_passport("contoso")["data_classes"] == ["street_address"]
    st.revoke_passport("p1", "key leak")
    assert st.revoked_ids() == {"p1"}
    st.record_payment("contoso", 9000, "v1", "executed", "ok")
    assert st.payments()[0]["status"] == "executed"


@pytest.mark.skipif(not EMULATOR, reason="needs FIRESTORE_EMULATOR_HOST")
def test_pending_approval_survives_instance_replacement(tmp_path):
    """Cloud Run replaces instances: a buyer waiting at the Visa Desk on instance A is answered
    by instance B, because tasks, approvals and keys don't live on the instance."""
    from test_gateway_e2e import free_port, serve

    from agentborder.buyer import a2a_call
    from agentborder.config import Settings
    from agentborder.gateway import build_app
    from agentborder.patrol import Patrol
    from agentborder.patrol.classifier import Classifier

    prefix, keys = f"t{uuid.uuid4().hex[:8]}_", tmp_path / "keys"

    def instance():
        s = Settings()
        port = free_port()
        s.port, s.public_base, s.keys_dir = port, f"http://127.0.0.1:{port}", str(keys)
        s.store_backend, s.firestore_prefix, s.officer_enabled = "firestore", prefix, False
        st = firestore_store(prefix)
        return serve(build_app(s, st, Patrol(s, st, Classifier("none"))), port), s.public_base, st

    srv_a, gw_a, st_a = instance()
    req = json.dumps({"vendor": "contoso", "amount": 9000, "reason": "best", "buyer": "b", "idempotency_key": "k1"})
    _, state, _, tid, cid = asyncio.run(a2a_call(f"{gw_a}/visa-desk/", req))
    assert state == "TASK_STATE_INPUT_REQUIRED"
    srv_a.should_exit = True  # instance A goes away

    srv_b, gw_b, st_b = instance()
    appr = st_b.get_approval(task_id=tid)
    httpx.post(f"{gw_b}/approvals/{appr['id']}", data={"decision": "approve", "approver": "Pat"})
    _, state, arts, _, _ = asyncio.run(a2a_call(f"{gw_b}/visa-desk/", "Has a decision been made?", tid, cid))
    assert state == "TASK_STATE_COMPLETED" and any(a["name"] == "payment_visa" for a in arts)
    visa = next(a["text"] for a in arts if a["name"] == "payment_visa")
    r = httpx.post(f"{gw_b}/payments", json={"vendor_peer": "contoso", "amount": 9000, "visa": visa}).json()
    assert r["status"] == "executed"
    srv_b.should_exit = True
