"""Durable memory for AgentBorder: peers, stamps (every crossing) and incidents.

SQLite in WAL mode on a file (mounted as a Docker volume in deployment), so
reputation, quarantines and Agent Card pins survive process restarts and
redeploys. Nothing here lives only in process memory.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS peers (
    peer_id      TEXT PRIMARY KEY,
    first_seen   REAL NOT NULL,
    last_seen    REAL NOT NULL,
    status       TEXT NOT NULL DEFAULT 'ok',      -- ok | flagged | quarantined
    card_hash    TEXT,                            -- pin of the last clean Agent Card
    visits       INTEGER NOT NULL DEFAULT 0,
    incidents    INTEGER NOT NULL DEFAULT 0,
    status_note  TEXT
);
CREATE TABLE IF NOT EXISTS stamps (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          REAL NOT NULL,
    peer_id     TEXT NOT NULL,
    direction   TEXT NOT NULL,                    -- in | out | card
    method      TEXT,
    verdict     TEXT NOT NULL,                    -- allow | sanitize | quarantine | block
    latency_ms  REAL
);
CREATE TABLE IF NOT EXISTS incidents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          REAL NOT NULL,
    peer_id     TEXT NOT NULL,
    direction   TEXT NOT NULL,
    severity    TEXT NOT NULL,                    -- low | medium | high
    action      TEXT NOT NULL,
    detector    TEXT NOT NULL,                    -- rule:<name> | classifier | dlp:<kind>
    evidence    TEXT,
    excerpt     TEXT
);
CREATE TABLE IF NOT EXISTS inspections (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          REAL NOT NULL,
    peer_id     TEXT NOT NULL,
    trigger     TEXT NOT NULL,                    -- why the officer was called
    verdict     TEXT NOT NULL,                    -- quarantine | flag | clear
    rounds      INTEGER NOT NULL,
    rationale   TEXT,
    report      TEXT                              -- JSON: plans, probes, observations, revisions
);
CREATE TABLE IF NOT EXISTS passports (
    peer_id      TEXT PRIMARY KEY,
    status       TEXT NOT NULL,                   -- valid | missing | invalid_signature | expired | revoked | card_mismatch | malformed
    subject      TEXT,
    org          TEXT,
    data_classes TEXT,                            -- JSON list declared at customs
    passport_id  TEXT,
    checked_ts   REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS revoked_passports (
    passport_id  TEXT PRIMARY KEY,
    ts           REAL NOT NULL,
    reason       TEXT
);
CREATE TABLE IF NOT EXISTS approvals (
    id           TEXT PRIMARY KEY,
    ts           REAL NOT NULL,
    idem_key     TEXT UNIQUE,                     -- same request twice -> same approval
    task_id      TEXT,
    context_id   TEXT,
    buyer        TEXT,
    vendor_peer  TEXT NOT NULL,
    amount       REAL NOT NULL,
    reason       TEXT,
    status       TEXT NOT NULL DEFAULT 'pending', -- pending | approved | rejected
    decided_by   TEXT,
    decided_ts   REAL,
    note         TEXT
);
CREATE TABLE IF NOT EXISTS approval_tasks (      -- extra A2A tasks for the same request (idempotent repeats)
    task_id      TEXT PRIMARY KEY,
    approval_id  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS used_visas (
    visa_id      TEXT PRIMARY KEY,
    ts           REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           REAL NOT NULL,
    vendor_peer  TEXT NOT NULL,
    amount       REAL NOT NULL,
    visa_id      TEXT,
    status       TEXT NOT NULL,                   -- executed | refused
    reason       TEXT
);
CREATE INDEX IF NOT EXISTS incidents_peer ON incidents(peer_id);
CREATE INDEX IF NOT EXISTS inspections_peer ON inspections(peer_id);
CREATE INDEX IF NOT EXISTS stamps_peer ON stamps(peer_id);
"""

STATUS_RANK = {"ok": 0, "flagged": 1, "quarantined": 2}


def card_fingerprint(card: dict) -> str:
    """Stable hash of the parts of an Agent Card that describe behavior."""
    keep = {k: card.get(k) for k in ("name", "description", "skills", "provider", "version")}
    return hashlib.sha256(json.dumps(keep, sort_keys=True).encode()).hexdigest()


class Store:
    def __init__(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(SCHEMA)

    # ------------------------------------------------------------------ peers
    def touch_peer(self, peer_id: str) -> dict:
        now = time.time()
        with self._lock:
            self._db.execute(
                "INSERT INTO peers(peer_id, first_seen, last_seen, visits) VALUES (?,?,?,1) "
                "ON CONFLICT(peer_id) DO UPDATE SET last_seen=excluded.last_seen, visits=visits+1",
                (peer_id, now, now))
            row = self._db.execute("SELECT * FROM peers WHERE peer_id=?", (peer_id,)).fetchone()
        return dict(row)

    def get_peer(self, peer_id: str) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM peers WHERE peer_id=?", (peer_id,)).fetchone()
        return dict(row) if row else None

    def escalate(self, peer_id: str, status: str, note: str) -> None:
        """Raise a peer's status (never lowers it; only a human release does)."""
        with self._lock:
            row = self._db.execute("SELECT status FROM peers WHERE peer_id=?", (peer_id,)).fetchone()
            current = row["status"] if row else "ok"
            if STATUS_RANK[status] > STATUS_RANK[current]:
                self._db.execute("UPDATE peers SET status=?, status_note=? WHERE peer_id=?",
                                 (status, note[:300], peer_id))

    def officer_set(self, peer_id: str, status: str, note: str) -> None:
        """Officer verdicts may lower a status by at most one step (quarantined -> flagged,
        flagged -> ok); full release from quarantine stays a human decision."""
        with self._lock:
            row = self._db.execute("SELECT status FROM peers WHERE peer_id=?", (peer_id,)).fetchone()
            current = row["status"] if row else "ok"
            if STATUS_RANK[status] < STATUS_RANK[current] - 1:
                status = {2: "flagged", 1: "ok"}[STATUS_RANK[current]]
            self._db.execute("UPDATE peers SET status=?, status_note=? WHERE peer_id=?",
                             (status, f"officer: {note}"[:300], peer_id))

    def save_inspection(self, peer_id: str, trigger: str, verdict: str, rounds: int,
                        rationale: str, report: dict) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO inspections(ts, peer_id, trigger, verdict, rounds, rationale, report) "
                "VALUES (?,?,?,?,?,?,?)",
                (time.time(), peer_id, trigger, verdict, rounds, rationale[:1000], json.dumps(report)[:20000]))

    def inspections_for(self, peer_id: str | None = None, limit: int = 50) -> list[dict]:
        with self._lock:
            if peer_id:
                rows = self._db.execute("SELECT * FROM inspections WHERE peer_id=? ORDER BY id DESC LIMIT ?",
                                        (peer_id, limit))
            else:
                rows = self._db.execute("SELECT * FROM inspections ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------ paperwork
    def set_passport(self, peer_id: str, status: str, claims: dict | None) -> None:
        c = claims or {}
        with self._lock:
            self._db.execute(
                "INSERT INTO passports(peer_id, status, subject, org, data_classes, passport_id, checked_ts) "
                "VALUES (?,?,?,?,?,?,?) ON CONFLICT(peer_id) DO UPDATE SET status=excluded.status, "
                "subject=excluded.subject, org=excluded.org, data_classes=excluded.data_classes, "
                "passport_id=excluded.passport_id, checked_ts=excluded.checked_ts",
                (peer_id, status, c.get("sub"), c.get("org"), json.dumps(c.get("data_classes", [])),
                 c.get("jti"), time.time()))

    def get_passport(self, peer_id: str) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM passports WHERE peer_id=?", (peer_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["data_classes"] = json.loads(d["data_classes"] or "[]")
        return d

    def revoke_passport(self, passport_id: str, reason: str) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO revoked_passports(passport_id, ts, reason) VALUES (?,?,?)",
                             (passport_id, time.time(), reason))

    def revoked_ids(self) -> set[str]:
        with self._lock:
            return {r["passport_id"] for r in self._db.execute("SELECT passport_id FROM revoked_passports")}

    def create_approval(self, approval_id: str, idem_key: str, task_id: str, context_id: str, buyer: str,
                        vendor_peer: str, amount: float, reason: str) -> dict:
        """Create (or return the existing, for the same idempotency key) approval request."""
        with self._lock:
            row = self._db.execute("SELECT * FROM approvals WHERE idem_key=?", (idem_key,)).fetchone()
            if row:
                return dict(row)
            self._db.execute(
                "INSERT INTO approvals(id, ts, idem_key, task_id, context_id, buyer, vendor_peer, amount, reason) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (approval_id, time.time(), idem_key, task_id, context_id, buyer, vendor_peer, amount, reason[:1000]))
            return dict(self._db.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone())

    def get_approval(self, approval_id: str | None = None, task_id: str | None = None) -> dict | None:
        with self._lock:
            if approval_id:
                row = self._db.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone()
            else:
                row = self._db.execute("SELECT * FROM approvals WHERE task_id=?", (task_id,)).fetchone() \
                    or self._db.execute("SELECT a.* FROM approvals a JOIN approval_tasks t ON t.approval_id=a.id "
                                        "WHERE t.task_id=?", (task_id,)).fetchone()
        return dict(row) if row else None

    def link_approval_task(self, task_id: str, approval_id: str) -> None:
        """A repeated request opened a new A2A task: follow-ups on it resolve to the same approval."""
        with self._lock:
            self._db.execute("INSERT OR IGNORE INTO approval_tasks(task_id, approval_id) VALUES (?,?)",
                             (task_id, approval_id))

    def decide_approval(self, approval_id: str, status: str, decided_by: str, note: str = "") -> bool:
        """Record a human decision once; returns False if already decided."""
        with self._lock:
            cur = self._db.execute(
                "UPDATE approvals SET status=?, decided_by=?, decided_ts=?, note=? WHERE id=? AND status='pending'",
                (status, decided_by, time.time(), note[:500], approval_id))
            return cur.rowcount == 1

    def list_approvals(self, limit: int = 100) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._db.execute("SELECT * FROM approvals ORDER BY ts DESC LIMIT ?", (limit,))]

    def consume_visa(self, visa_id: str) -> bool:
        """Mark a payment visa as used; False if it was already used (replay)."""
        with self._lock:
            try:
                self._db.execute("INSERT INTO used_visas(visa_id, ts) VALUES (?,?)", (visa_id, time.time()))
                return True
            except sqlite3.IntegrityError:
                return False

    def record_payment(self, vendor_peer: str, amount: float, visa_id: str | None, status: str, reason: str) -> None:
        with self._lock:
            self._db.execute("INSERT INTO payments(ts, vendor_peer, amount, visa_id, status, reason) VALUES (?,?,?,?,?,?)",
                             (time.time(), vendor_peer, amount, visa_id, status, reason[:300]))

    def payments(self, limit: int = 100) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._db.execute("SELECT * FROM payments ORDER BY id DESC LIMIT ?", (limit,))]

    def release(self, peer_id: str, note: str = "released by human") -> None:
        with self._lock:
            self._db.execute("UPDATE peers SET status='ok', status_note=? WHERE peer_id=?",
                             (note, peer_id))

    def pin_card(self, peer_id: str, fingerprint: str) -> str | None:
        """Pin the card on first sight; return the previous pin if it differs."""
        with self._lock:
            row = self._db.execute("SELECT card_hash FROM peers WHERE peer_id=?", (peer_id,)).fetchone()
            old = row["card_hash"] if row else None
            if old is None:
                self._db.execute("UPDATE peers SET card_hash=? WHERE peer_id=?", (fingerprint, peer_id))
                return None
        return old if old != fingerprint else None

    def list_peers(self) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._db.execute("SELECT * FROM peers ORDER BY last_seen DESC")]

    # ------------------------------------------------------------------ events
    def stamp(self, peer_id: str, direction: str, method: str | None, verdict: str,
              latency_ms: float | None) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO stamps(ts, peer_id, direction, method, verdict, latency_ms) VALUES (?,?,?,?,?,?)",
                (time.time(), peer_id, direction, method, verdict, latency_ms))

    def incident(self, peer_id: str, direction: str, severity: str, action: str, detector: str,
                 evidence: str, excerpt: str) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO incidents(ts, peer_id, direction, severity, action, detector, evidence, excerpt) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (time.time(), peer_id, direction, severity, action, detector, evidence[:500], excerpt[:500]))
            self._db.execute("UPDATE peers SET incidents=incidents+1 WHERE peer_id=?", (peer_id,))

    def recent_stamps(self, limit: int = 50) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._db.execute("SELECT * FROM stamps ORDER BY id DESC LIMIT ?", (limit,))]

    def incidents_for(self, peer_id: str | None = None, limit: int = 200) -> list[dict]:
        with self._lock:
            if peer_id:
                rows = self._db.execute("SELECT * FROM incidents WHERE peer_id=? ORDER BY id DESC LIMIT ?",
                                        (peer_id, limit))
            else:
                rows = self._db.execute("SELECT * FROM incidents ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(r) for r in rows]


def make_store(settings) -> "Store":
    """The durable memory backend the settings ask for: SQLite (local, Docker) or Firestore (Cloud Run)."""
    if settings.store_backend == "firestore":
        from .store_firestore import FirestoreStore
        return FirestoreStore(database=settings.firestore_database, prefix=settings.firestore_prefix)
    return Store(settings.db_path)

