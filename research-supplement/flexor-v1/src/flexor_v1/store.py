"""Append-only event history and atomically published, content-addressed state."""
from __future__ import annotations
from contextlib import contextmanager
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
import threading
import time
import numpy as np
from .errors import FlexorError
from .util import dumps, digest, now, uid

ARRAY_FIELDS = {"values", "probabilities", "mean", "cov", "precision", "initial_mean", "initial_cov", "A", "Q", "H", "R", "B", "Sxx", "Sxy", "jacobian", "hessian", "baseline", "adjacency", "operator", "coarse_operator", "basis", "detail_basis", "T", "C", "J"}


class Store:
    def __init__(self, path):
        self.root = Path(path).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.blobs = self.root / "blobs"
        self.blobs.mkdir(exist_ok=True)
        self.lock = threading.RLock()
        self.db_path = self.root / "knowledge.sqlite3"
        with self.connect() as db:
            db.executescript('''
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS source_events (
                event_id TEXT PRIMARY KEY, world TEXT NOT NULL, raw TEXT NOT NULL,
                raw_digest TEXT NOT NULL, received TEXT NOT NULL, media_type TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS interpretations (
                interpretation_id TEXT PRIMARY KEY, event_id TEXT NOT NULL,
                status TEXT NOT NULL, document TEXT, diagnostics TEXT NOT NULL, recorded TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS snapshots (
                revision INTEGER PRIMARY KEY AUTOINCREMENT, world TEXT NOT NULL,
                state TEXT NOT NULL, active_events TEXT NOT NULL, created TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS snapshots_world ON snapshots(world,revision);
            CREATE TABLE IF NOT EXISTS record_versions (
                world TEXT NOT NULL, record_id TEXT NOT NULL, version INTEGER NOT NULL,
                revision INTEGER NOT NULL, digest TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(world,record_id,version));
            CREATE TABLE IF NOT EXISTS dependencies (
                revision INTEGER NOT NULL, world TEXT NOT NULL, parent TEXT NOT NULL, child TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS dependency_parent ON dependencies(world,parent);
            CREATE TABLE IF NOT EXISTS receipts (
                receipt_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, event_id TEXT,
                operation TEXT NOT NULL, payload TEXT NOT NULL, recorded TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS proposals (
                idempotency_key TEXT PRIMARY KEY, proposal_id TEXT NOT NULL,
                status TEXT NOT NULL, payload TEXT NOT NULL, receipt TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS query_receipts (
                answer_id TEXT PRIMARY KEY, world TEXT NOT NULL, revision INTEGER NOT NULL,
                query TEXT NOT NULL, answer TEXT NOT NULL, recorded TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS immutable_event_update BEFORE UPDATE ON source_events
                BEGIN SELECT RAISE(ABORT,'immutable source event'); END;
            CREATE TRIGGER IF NOT EXISTS immutable_event_delete BEFORE DELETE ON source_events
                BEGIN SELECT RAISE(ABORT,'immutable source event'); END;
            ''')

    def connect(self):
        db = sqlite3.connect(self.db_path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        return db

    def stopped(self):
        p = self.root / "control.json"
        return p.exists() and json.loads(p.read_text()).get("stop_requested", False)

    def acquire(self, raw, world, event_id=None, media_type="application/json"):
        event_id = event_id or uid("event")
        h = digest(raw.encode())
        with self.lock, self.connect() as db:
            previous = db.execute("SELECT * FROM source_events WHERE event_id=?", (event_id,)).fetchone()
            if previous:
                if previous["raw_digest"] != h or previous["world"] != world:
                    raise FlexorError("event_identity_conflict", "An existing event ID cannot acquire different content or scope")
                return event_id, False
            db.execute("INSERT INTO source_events VALUES(?,?,?,?,?,?)", (event_id, world, raw, h, now(), media_type))
        return event_id, True

    def interpretation(self, event_id, status, document, diagnostics=None):
        with self.connect() as db:
            db.execute("INSERT INTO interpretations VALUES(?,?,?,?,?,?)", (uid("interpretation"), event_id, status, dumps(document) if document else None, dumps(diagnostics or {}), now()))

    def event(self, event_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM source_events WHERE event_id=?", (event_id,)).fetchone()
            return dict(row) if row else None

    def document(self, event_id):
        with self.connect() as db:
            row = db.execute("SELECT document FROM interpretations WHERE event_id=? AND status='validated' ORDER BY rowid DESC LIMIT 1", (event_id,)).fetchone()
        if not row or not row[0]:
            raise FlexorError("source_ledger_unavailable", f"No validated interpretation for {event_id}", "unsupported")
        return json.loads(row[0])

    def snapshot(self, world):
        with self.connect() as db:
            row = db.execute("SELECT * FROM snapshots WHERE world=? ORDER BY revision DESC LIMIT 1", (world,)).fetchone()
        if not row:
            return {"world": world, "revision": 0, "records": {}, "derived": {}, "active_events": [], "dependencies": [], "routing": {}}
        value = self.hydrate(json.loads(row["state"]))
        value["revision"] = row["revision"]
        value["active_events"] = json.loads(row["active_events"])
        return value

    def put_array(self, value):
        array = np.asarray(value, dtype=np.float64)
        if not np.all(np.isfinite(array)):
            raise FlexorError("nonfinite_array", "Cannot persist nonfinite numerical state")
        out = BytesIO()
        np.save(out, array, allow_pickle=False)
        data = out.getvalue()
        h = digest(data)
        p = self.blobs / (h + ".npy")
        if not p.exists():
            try:
                with p.open("xb") as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
            except FileExistsError:
                pass
        return {"__array__": h, "dtype": "float64", "shape": list(array.shape), "bytes": array.nbytes}

    def externalize(self, obj, key=""):
        if isinstance(obj, list) and key in ARRAY_FIELDS and obj:
            try:
                a = np.asarray(obj)
                if a.dtype.kind in "iuf" and a.ndim > 0:
                    return self.put_array(obj)
            except (TypeError, ValueError):
                pass
        if isinstance(obj, dict):
            return {k: self.externalize(v, k) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.externalize(v) for v in obj]
        return obj

    def hydrate(self, obj):
        if isinstance(obj, dict) and "__array__" in obj:
            p = self.blobs / (obj["__array__"] + ".npy")
            data = p.read_bytes()
            if digest(data) != obj["__array__"]:
                raise FlexorError("blob_corruption", "Numerical blob hash mismatch", "failed")
            array = np.load(BytesIO(data), allow_pickle=False)
            if list(array.shape) != obj["shape"] or str(array.dtype) != obj["dtype"]:
                raise FlexorError("blob_contract_mismatch", "Stored dtype/shape mismatch", "failed")
            return array.tolist()
        if isinstance(obj, dict):
            return {k: self.hydrate(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.hydrate(v) for v in obj]
        return obj

    def publish(self, candidate, active_events, expected_revision, receipt, fail_before_commit=False, proposal=None):
        # Install immutable blobs first. Failed publication may leave harmless orphans.
        publication_start=time.perf_counter()
        publication_time=now()
        for rid in receipt.get("changed",[]):
            if rid in candidate["records"]:
                candidate["records"][rid]["scope"]["recorded_time"]=publication_time
        from .publication import validate_snapshot
        validation_start=time.perf_counter()
        validate_snapshot(candidate)
        receipt=dict(receipt,publication_validation_ms=(time.perf_counter()-validation_start)*1000)
        state_wire = self.externalize(candidate)
        with self.lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT revision FROM snapshots WHERE world=? ORDER BY revision DESC LIMIT 1", (candidate["world"],)).fetchone()
            actual = row[0] if row else 0
            if actual != expected_revision:
                raise FlexorError("stale_snapshot", "State changed while a candidate was being calculated", "stale")
            cur = db.execute("INSERT INTO snapshots(world,state,active_events,created) VALUES(?,?,?,?)", (candidate["world"], dumps(state_wire), dumps(active_events), now()))
            revision = cur.lastrowid
            for rid in receipt.get("changed", []):
                record = candidate["records"].get(rid)
                if record:
                    db.execute("INSERT INTO record_versions VALUES(?,?,?,?,?,?)", (candidate["world"], rid, record["version"], revision, record["digest"], dumps(self.externalize(record))))
            for parent, child in candidate.get("dependencies", []):
                db.execute("INSERT INTO dependencies VALUES(?,?,?,?)", (revision, candidate["world"], parent, child))
            receipt = dict(receipt, revision=revision, recorded=now(),publication_precommit_ms=(time.perf_counter()-publication_start)*1000)
            receipt.setdefault("receipt_id", uid("receipt"))
            db.execute("INSERT INTO receipts VALUES(?,?,?,?,?,?)", (receipt["receipt_id"], revision, receipt.get("event_id"), receipt["operation"], dumps(receipt), receipt["recorded"]))
            if proposal is not None:
                db.execute("INSERT INTO proposals VALUES(?,?,?,?,?)",(proposal["idempotency_key"],proposal["proposal_id"],"exact",dumps(proposal),dumps(receipt)))
            if fail_before_commit:
                raise FlexorError("injected_commit_failure", "Deliberate failure before transaction commit", "failed")
            db.commit()
        return receipt

    def latest_receipts(self, world, limit=10):
        with self.connect() as db:
            rows = db.execute("SELECT r.payload FROM receipts r JOIN snapshots s ON r.revision=s.revision WHERE s.world=? ORDER BY r.rowid DESC LIMIT ?", (world, limit)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def last_version(self,world,rid):
        with self.connect() as db:
            row=db.execute("SELECT MAX(version) FROM record_versions WHERE world=? AND record_id=?",(world,rid)).fetchone()
        return row[0] or 0

    def history(self, world):
        with self.connect() as db:
            rows = db.execute("SELECT event_id,raw_digest,received,media_type FROM source_events WHERE world=? ORDER BY rowid", (world,)).fetchall()
            interpretations = db.execute("SELECT i.event_id,i.status,i.diagnostics FROM interpretations i JOIN source_events e ON i.event_id=e.event_id WHERE e.world=? ORDER BY i.rowid", (world,)).fetchall()
        return {"events": [dict(r) for r in rows], "interpretations": [dict(r) for r in interpretations], "receipts": self.latest_receipts(world, 10000)}

    def save_answer(self, world, query, answer):
        with self.connect() as db:
            db.execute("INSERT INTO query_receipts VALUES(?,?,?,?,?,?)", (answer["answer_id"], world, answer["snapshot_revision"], dumps(query), dumps(answer), now()))

    def costs(self):
        files = list(self.blobs.glob("*.npy"))
        return {"numeric_blob_files": len(files), "numeric_blob_file_bytes": sum(p.stat().st_size for p in files), "database_bytes": self.db_path.stat().st_size, "wal_bytes": (self.root / "knowledge.sqlite3-wal").stat().st_size if (self.root / "knowledge.sqlite3-wal").exists() else 0}
