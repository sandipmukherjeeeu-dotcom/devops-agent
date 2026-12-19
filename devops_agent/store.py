import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

def timestamp():
    return datetime.now(timezone.utc).isoformat()

def ident():
    return uuid.uuid4().hex

class Store:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS snapshots(asset TEXT PRIMARY KEY, observed_at TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, created_at TEXT NOT NULL, actor TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id), created_at TEXT NOT NULL, actor TEXT NOT NULL, state TEXT NOT NULL, payload TEXT NOT NULL, decided_by TEXT, decision_note TEXT, decided_at TEXT);
                CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT NOT NULL, actor TEXT NOT NULL, event TEXT NOT NULL, object_id TEXT NOT NULL);
            """)
    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def audit(db, actor, event, object_id):
        db.execute("INSERT INTO audit(time,actor,event,object_id) VALUES(?,?,?,?)", (timestamp(),actor,event,object_id))

    def save_snapshot(self, snapshot, actor):
        data = snapshot.model_dump_json()
        with self.connect() as db:
            changed = db.execute("""INSERT INTO snapshots VALUES(?,?,?)
                        ON CONFLICT(asset) DO UPDATE SET observed_at=excluded.observed_at,payload=excluded.payload
                        WHERE excluded.observed_at >= snapshots.observed_at""",
                        (snapshot.asset,snapshot.observed_at.isoformat(),data)).rowcount
            if not changed:
                raise ValueError("new snapshot is older than existing evidence")
            self.audit(db,actor,"snapshot.saved",snapshot.asset)
    def snapshot(self,asset):
        from .models import Snapshot
        with self.connect() as db:
            row = db.execute("SELECT payload FROM snapshots WHERE asset=?",(asset,)).fetchone()
        return Snapshot.model_validate_json(row["payload"]) if row else None
    def assets(self):
        with self.connect() as db:
            rows = db.execute("SELECT payload FROM snapshots ORDER BY asset LIMIT 200").fetchall()
        return [json.loads(r["payload"]) for r in rows]
    def save_run(self, result, actor):
        run_id = ident()
        now = timestamp()
        with self.connect() as db:
            db.execute("INSERT INTO runs VALUES(?,?,?,?)",(run_id,now,actor,json.dumps(result)))
            self.audit(db,actor,"run.completed",run_id)
        return {"id":run_id,"created_at":now,"actor":actor,**result}
    def runs(self, limit=50):
        with self.connect() as db:
            rows = db.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall()
        return [self.run_row(r) for r in rows]
    @staticmethod
    def run_row(row):
        d=dict(row)
        return {k:v for k,v in d.items() if k!="payload"} | json.loads(d["payload"])
    def run(self, run_id):
        with self.connect() as db:
            row=db.execute("SELECT * FROM runs WHERE id=?",(run_id,)).fetchone()
        return self.run_row(row) if row else None
    def save_plan(self, run_id, plan, actor):
        plan_id=ident()
        with self.connect() as db:
            db.execute("INSERT INTO plans(id,run_id,created_at,actor,state,payload) VALUES(?,?,?,?,?,?)",
                       (plan_id,run_id,timestamp(),actor,"pending",json.dumps(plan)))
            self.audit(db,actor,"plan.proposed",plan_id)
        return self.plan(plan_id)
    @staticmethod
    def plan_row(row):
        d=dict(row)
        return {k:v for k,v in d.items() if k!="payload"} | json.loads(d["payload"])
    def plan(self, plan_id):
        with self.connect() as db:
            row=db.execute("SELECT * FROM plans WHERE id=?",(plan_id,)).fetchone()
        return self.plan_row(row) if row else None
    def plans(self,limit=50):
        with self.connect() as db:
            rows=db.execute("SELECT * FROM plans ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall()
        return [self.plan_row(r) for r in rows]
    def decide(self, plan_id, approve, note, actor):
        state="approved_for_review" if approve else "rejected"
        with self.connect() as db:
            changed=db.execute("UPDATE plans SET state=?,decided_by=?,decision_note=?,decided_at=? WHERE id=? AND state='pending' AND actor<>?",
                               (state,actor,note,timestamp(),plan_id,actor)).rowcount
            if not changed:
                raise ValueError("plan not pending, missing, or approver matches proposer")
            self.audit(db,actor,"plan."+state,plan_id)
        return self.plan(plan_id)
    def events(self,limit=100):
        with self.connect() as db:
            rows=db.execute("SELECT * FROM audit ORDER BY seq DESC LIMIT ?",(limit,)).fetchall()
        return [dict(r) for r in rows]
