import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

def now():
    return datetime.now(timezone.utc).isoformat()

class TeamStore:
    """Persistent revision-based delivery state with atomic transitions."""
    def __init__(self,path):
        self.path=str(path)
        Path(self.path).parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS delivery_tickets(
              id TEXT PRIMARY KEY, version INTEGER NOT NULL, state TEXT NOT NULL,
              created_at TEXT NOT NULL, updated_at TEXT NOT NULL, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS delivery_events(
              seq INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT NOT NULL,
              at TEXT NOT NULL, actor TEXT NOT NULL, stage TEXT NOT NULL, detail TEXT NOT NULL);
            """)
    @contextmanager
    def db(self):
        conn=sqlite3.connect(self.path,timeout=10)
        conn.row_factory=sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()
    @staticmethod
    def row(row):
        return {k:row[k] for k in ("id","version","state","created_at","updated_at")} | json.loads(row["body"])
    def create(self,body,actor):
        id=uuid4().hex
        at=now()
        with self.db() as db:
            db.execute("INSERT INTO delivery_tickets VALUES(?,?,?,?,?,?)",(id,0,"requested",at,at,json.dumps(body)))
            self.event(db,id,actor,"requested",{"mode":body["mode"]})
        return self.get(id)
    def get(self,id):
        with self.db() as db:
            row=db.execute("SELECT * FROM delivery_tickets WHERE id=?",(id,)).fetchone()
        return self.row(row) if row else None
    def list(self):
        with self.db() as db:
            rows=db.execute("SELECT * FROM delivery_tickets ORDER BY updated_at DESC LIMIT 100").fetchall()
        return [self.row(row) for row in rows]
    @staticmethod
    def event(db,id,actor,stage,detail):
        db.execute("INSERT INTO delivery_events(ticket_id,at,actor,stage,detail) VALUES(?,?,?,?,?)",
                   (id,now(),actor,stage,json.dumps(detail)))
    def events(self,id):
        with self.db() as db:
            rows=db.execute("SELECT * FROM delivery_events WHERE ticket_id=? ORDER BY seq",(id,)).fetchall()
        return [{**dict(row),"detail":json.loads(row["detail"])} for row in rows]
    def advance(self,ticket,state,actor,changes):
        body={k:v for k,v in ticket.items() if k not in ("id","version","state","created_at","updated_at")}
        body.update(changes)
        with self.db() as db:
            changed=db.execute("UPDATE delivery_tickets SET state=?,version=version+1,updated_at=?,body=? WHERE id=? AND version=?",
                               (state,now(),json.dumps(body),ticket["id"],ticket["version"])).rowcount
            if not changed:
                raise ValueError("ticket changed; reload before retrying")
            self.event(db,ticket["id"],actor,state,changes)
        return self.get(ticket["id"])
