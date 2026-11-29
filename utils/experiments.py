"""Historique distinct : ne mélange jamais modèles réels et simulateur."""
import json
from utils.storage import connect

def connection():
    db = connect()
    db.execute("CREATE TABLE IF NOT EXISTS experiments (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    return db

def save_experiment(record):
    with connection() as db:
        db.execute("INSERT INTO experiments VALUES (?, ?)", (record["id"], json.dumps(record, ensure_ascii=False)))

def experiments():
    with connection() as db:
        rows = db.execute("SELECT payload FROM experiments ORDER BY rowid DESC").fetchall()
    return [json.loads(row[0]) for row in rows]

REVIEW_CRITERIA = {
    "accuracy": "Les faits du résumé sont fidèles au courriel.",
    "coverage": "Les informations essentielles sont présentes.",
    "relevance": "Le résumé répond à la demande de l’utilisateur.",
}
REVIEW_RATINGS = ("non évalué", "Oui", "Non", "incertain")


def review(identifier, decision, note, *, criteria=None):
    if criteria is not None and (
        criteria.keys() != REVIEW_CRITERIA.keys()
        or any(value not in REVIEW_RATINGS for value in criteria.values())
    ):
        raise ValueError("Grille d’évaluation invalide")
    if decision not in ("non évalué", "conforme", "incorrect", "absent", "incertain"):
        raise ValueError("Évaluation inconnue")
    from datetime import datetime, timezone
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT payload FROM experiments WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ValueError("Expérience inconnue")
        record = json.loads(row[0])
        record.update(human_review=decision, review_note=note, reviewed_utc=datetime.now(timezone.utc).isoformat())
        if criteria is not None:
            record["review_rubric"] = {"version": 1, "criteria": criteria}
        db.execute("UPDATE experiments SET payload=? WHERE id=?", (json.dumps(record, ensure_ascii=False), identifier))


def submit_reading(identifier, slot, decision, note):
    """Save a reader's independent judgement once, under a SQLite write lock."""
    from datetime import datetime, timezone
    if slot not in ("A", "B") or decision not in ("conforme", "incorrect", "absent", "incertain"):
        raise ValueError("Lecture invalide")
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT payload FROM experiments WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ValueError("Expérience inconnue")
        record = json.loads(row[0])
        if record.get("status") != "ok" or record.get("task", "summary") != "summary":
            raise ValueError("Résumé requis")
        readings = record.setdefault("independent_readings", {})
        if slot in readings:
            raise ValueError("Lecture déjà enregistrée")
        readings[slot] = {"decision": decision, "note": note, "utc": datetime.now(timezone.utc).isoformat()}
        db.execute("UPDATE experiments SET payload=? WHERE id=?", (json.dumps(record, ensure_ascii=False), identifier))
