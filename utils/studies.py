"""Persistence for immutable prospective study manifests in the local history database."""
import json
from contextlib import closing

from utils.storage import connect


def _ensure_table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS studies (
        id TEXT PRIMARY KEY, created TEXT NOT NULL, payload TEXT NOT NULL)""")


def save_plan(plan):
    with closing(connect()) as db, db:
        _ensure_table(db)
        db.execute("INSERT INTO studies (id, created, payload) VALUES (?, ?, ?)",
                   (plan["id"], plan["created_utc"], json.dumps(plan, ensure_ascii=False)))


def list_plans():
    with closing(connect()) as db, db:
        _ensure_table(db)
        rows = db.execute("SELECT payload FROM studies ORDER BY created DESC, id").fetchall()
    return [json.loads(row[0]) for row in rows]
