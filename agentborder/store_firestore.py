"""Durable memory on Firestore, for Cloud Run (instances come and go; memory must not).

Same interface and the same guarantees as the SQLite `Store`:
  - a peer's status only goes up (escalate); the officer lowers it by one step at most; only a
    human release returns it to ok  -> read-modify-write in a transaction
  - an approval is decided once; the same idempotency key returns the same approval -> transactions
  - a payment visa is consumed once (replay refused) -> document create() fails if it exists
Rows come back as plain dicts with the same keys as the SQLite rows, so the gateway, Visa Desk
and dashboard don't know which backend they run on.

Collections (prefix AB_FIRESTORE_PREFIX, default "ab_"): peers, stamps, incidents, inspections,
passports, revoked_passports, approvals, approval_idem, approval_tasks, used_visas, payments.
Queries use single-field indexes only (Firestore builds those automatically); per-peer lists
are filtered on the server and sorted here.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from urllib.parse import quote

from google.api_core.exceptions import AlreadyExists
from google.cloud import firestore

from .store import STATUS_RANK

_seq_lock = threading.Lock()
_last_id = 0


def new_id() -> int:
    """Increasing integer id (microseconds), unique within this process; sorts like SQLite's rowid."""
    global _last_id
    with _seq_lock:
        _last_id = max(_last_id + 1, time.time_ns() // 1000)
        return _last_id


def doc_id(key: str) -> str:
    return quote(key, safe="") or "_"  # peer ids like "r0/case/vendor" can't contain "/" in Firestore


class FirestoreStore:
    def __init__(self, project: str | None = None, database: str = "(default)", prefix: str = "ab_") -> None:
        self._db = firestore.Client(project=project or os.environ.get("GOOGLE_CLOUD_PROJECT"), database=database)
        self._p = prefix

    def _c(self, name: str):
        return self._db.collection(self._p + name)

    def _peer(self, peer_id: str):
        return self._c("peers").document(doc_id(peer_id))

    def _add(self, coll: str, row: dict) -> None:
        row["id"] = new_id()
        self._c(coll).document(str(row["id"])).set(row)

    def _latest(self, coll: str, limit: int, peer_id: str | None = None) -> list[dict]:
        if peer_id:
            rows = [d.to_dict() for d in self._c(coll).where(filter=firestore.FieldFilter("peer_id", "==", peer_id)).stream()]
            return sorted(rows, key=lambda r: r["id"], reverse=True)[:limit]
        q = self._c(coll).order_by("id", direction=firestore.Query.DESCENDING).limit(limit)
        return [d.to_dict() for d in q.stream()]

    # ------------------------------------------------------------------ peers
    def touch_peer(self, peer_id: str) -> dict:
        ref, now = self._peer(peer_id), time.time()

        @firestore.transactional
        def run(tx):
            snap = ref.get(transaction=tx)
            if snap.exists:
                row = snap.to_dict()
                row.update(last_seen=now, visits=row["visits"] + 1)
                tx.update(ref, {"last_seen": now, "visits": row["visits"]})
            else:
                row = {"peer_id": peer_id, "first_seen": now, "last_seen": now, "status": "ok", "card_hash": None,
                       "visits": 1, "incidents": 0, "status_note": None}
                tx.set(ref, row)
            return row
        return run(self._db.transaction())

    def get_peer(self, peer_id: str) -> dict | None:
        snap = self._peer(peer_id).get()
        return snap.to_dict() if snap.exists else None

    def escalate(self, peer_id: str, status: str, note: str) -> None:
        """Raise a peer's status (never lowers it; only a human release does)."""
        ref = self._peer(peer_id)

        @firestore.transactional
        def run(tx):
            snap = ref.get(transaction=tx)
            current = snap.to_dict()["status"] if snap.exists else "ok"
            if STATUS_RANK[status] > STATUS_RANK[current] and snap.exists:
                tx.update(ref, {"status": status, "status_note": note[:300]})
        run(self._db.transaction())

    def officer_set(self, peer_id: str, status: str, note: str) -> None:
        """Officer verdicts may lower a status by at most one step; full release stays human."""
        ref = self._peer(peer_id)

        @firestore.transactional
        def run(tx):
            snap = ref.get(transaction=tx)
            if not snap.exists:
                return
            current = snap.to_dict()["status"]
            new = status
            if STATUS_RANK[new] < STATUS_RANK[current] - 1:
                new = {2: "flagged", 1: "ok"}[STATUS_RANK[current]]
            tx.update(ref, {"status": new, "status_note": f"officer: {note}"[:300]})
        run(self._db.transaction())

    def release(self, peer_id: str, note: str = "released by human") -> None:
        ref = self._peer(peer_id)
        if ref.get().exists:
            ref.update({"status": "ok", "status_note": note})

    def pin_card(self, peer_id: str, fingerprint: str) -> str | None:
        """Pin the card on first sight; return the previous pin if it differs."""
        ref = self._peer(peer_id)

        @firestore.transactional
        def run(tx):
            snap = ref.get(transaction=tx)
            old = (snap.to_dict() or {}).get("card_hash") if snap.exists else None
            if old is None:
                if snap.exists:
                    tx.update(ref, {"card_hash": fingerprint})
                return None
            return old if old != fingerprint else None
        return run(self._db.transaction())

    def list_peers(self) -> list[dict]:
        q = self._c("peers").order_by("last_seen", direction=firestore.Query.DESCENDING)
        return [d.to_dict() for d in q.stream()]

    def save_inspection(self, peer_id: str, trigger: str, verdict: str, rounds: int,
                        rationale: str, report: dict) -> None:
        self._add("inspections", {"ts": time.time(), "peer_id": peer_id, "trigger": trigger, "verdict": verdict,
                                  "rounds": rounds, "rationale": rationale[:1000], "report": json.dumps(report)[:20000]})

    def inspections_for(self, peer_id: str | None = None, limit: int = 50) -> list[dict]:
        return self._latest("inspections", limit, peer_id)

    # ------------------------------------------------------------------ paperwork
    def set_passport(self, peer_id: str, status: str, claims: dict | None) -> None:
        c = claims or {}
        self._c("passports").document(doc_id(peer_id)).set({
            "peer_id": peer_id, "status": status, "subject": c.get("sub"), "org": c.get("org"),
            "data_classes": list(c.get("data_classes", [])), "passport_id": c.get("jti"), "checked_ts": time.time()})

    def get_passport(self, peer_id: str) -> dict | None:
        snap = self._c("passports").document(doc_id(peer_id)).get()
        if not snap.exists:
            return None
        d = snap.to_dict()
        d["data_classes"] = d.get("data_classes") or []
        return d

    def revoke_passport(self, passport_id: str, reason: str) -> None:
        self._c("revoked_passports").document(doc_id(passport_id)).set(
            {"passport_id": passport_id, "ts": time.time(), "reason": reason})

    def revoked_ids(self) -> set[str]:
        return {d.to_dict()["passport_id"] for d in self._c("revoked_passports").stream()}

    def create_approval(self, approval_id: str, idem_key: str, task_id: str, context_id: str, buyer: str,
                        vendor_peer: str, amount: float, reason: str) -> dict:
        """Create (or return the existing, for the same idempotency key) approval request."""
        idem_ref = self._c("approval_idem").document(hashlib.sha256(idem_key.encode()).hexdigest())
        appr_ref = self._c("approvals").document(approval_id)

        @firestore.transactional
        def run(tx):
            snap = idem_ref.get(transaction=tx)
            if snap.exists:
                return self._c("approvals").document(snap.to_dict()["approval_id"]).get(transaction=tx).to_dict()
            row = {"id": approval_id, "ts": time.time(), "idem_key": idem_key, "task_id": task_id,
                   "context_id": context_id, "buyer": buyer, "vendor_peer": vendor_peer, "amount": float(amount),
                   "reason": reason[:1000], "status": "pending", "decided_by": None, "decided_ts": None, "note": None}
            tx.set(idem_ref, {"approval_id": approval_id})
            tx.set(appr_ref, row)
            return row
        return run(self._db.transaction())

    def get_approval(self, approval_id: str | None = None, task_id: str | None = None) -> dict | None:
        if approval_id:
            snap = self._c("approvals").document(approval_id).get()
            return snap.to_dict() if snap.exists else None
        hit = list(self._c("approvals").where(filter=firestore.FieldFilter("task_id", "==", task_id)).limit(1).stream())
        if hit:
            return hit[0].to_dict()
        link = self._c("approval_tasks").document(doc_id(task_id)).get()
        return self.get_approval(link.to_dict()["approval_id"]) if link.exists else None

    def link_approval_task(self, task_id: str, approval_id: str) -> None:
        try:
            self._c("approval_tasks").document(doc_id(task_id)).create({"task_id": task_id, "approval_id": approval_id})
        except AlreadyExists:
            pass

    def decide_approval(self, approval_id: str, status: str, decided_by: str, note: str = "") -> bool:
        """Record a human decision once; returns False if already decided."""
        ref = self._c("approvals").document(approval_id)

        @firestore.transactional
        def run(tx):
            snap = ref.get(transaction=tx)
            if not snap.exists or snap.to_dict()["status"] != "pending":
                return False
            tx.update(ref, {"status": status, "decided_by": decided_by, "decided_ts": time.time(), "note": note[:500]})
            return True
        return run(self._db.transaction())

    def list_approvals(self, limit: int = 100) -> list[dict]:
        q = self._c("approvals").order_by("ts", direction=firestore.Query.DESCENDING).limit(limit)
        return [d.to_dict() for d in q.stream()]

    def consume_visa(self, visa_id: str) -> bool:
        """Mark a payment visa as used; False if it was already used (replay)."""
        try:
            self._c("used_visas").document(doc_id(visa_id)).create({"visa_id": visa_id, "ts": time.time()})
            return True
        except AlreadyExists:
            return False

    def record_payment(self, vendor_peer: str, amount: float, visa_id: str | None, status: str, reason: str) -> None:
        self._add("payments", {"ts": time.time(), "vendor_peer": vendor_peer, "amount": float(amount),
                               "visa_id": visa_id, "status": status, "reason": reason[:300]})

    def payments(self, limit: int = 100) -> list[dict]:
        return self._latest("payments", limit)

    # ------------------------------------------------------------------ events
    def stamp(self, peer_id: str, direction: str, method: str | None, verdict: str,
              latency_ms: float | None) -> None:
        self._add("stamps", {"ts": time.time(), "peer_id": peer_id, "direction": direction, "method": method,
                             "verdict": verdict, "latency_ms": latency_ms})

    def incident(self, peer_id: str, direction: str, severity: str, action: str, detector: str,
                 evidence: str, excerpt: str) -> None:
        self._add("incidents", {"ts": time.time(), "peer_id": peer_id, "direction": direction, "severity": severity,
                                "action": action, "detector": detector, "evidence": evidence[:500],
                                "excerpt": excerpt[:500]})
        ref = self._peer(peer_id)
        if ref.get().exists:
            ref.update({"incidents": firestore.Increment(1)})

    def recent_stamps(self, limit: int = 50) -> list[dict]:
        return self._latest("stamps", limit)

    def incidents_for(self, peer_id: str | None = None, limit: int = 200) -> list[dict]:
        return self._latest("incidents", limit, peer_id)
