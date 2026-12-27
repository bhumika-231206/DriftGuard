"""Idempotent aggregate-only SQLite incident history."""
import hashlib
import json
import sqlite3
from pathlib import Path


def canonical(report):
    return json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)


def save(path, report):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = canonical(report)
    digest = hashlib.sha256(payload.encode()).hexdigest()
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS reports (
            model_id TEXT NOT NULL, batch_id TEXT NOT NULL, digest TEXT NOT NULL,
            payload TEXT NOT NULL, PRIMARY KEY(model_id,batch_id))""")
        db.execute("INSERT OR IGNORE INTO reports VALUES (?,?,?,?)",
                   (report["model_id"],report["batch_id"],digest,payload))
        prior = db.execute("SELECT digest FROM reports WHERE model_id=? AND batch_id=?",
                           (report["model_id"],report["batch_id"])).fetchone()[0]
        if prior != digest:
            raise ValueError("batch ID conflict; use a new ID for revised evidence")
    return digest


def history(path):
    with sqlite3.connect(path) as db:
        rows = db.execute("SELECT payload FROM reports ORDER BY model_id,batch_id").fetchall()
    return [json.loads(r[0]) for r in rows]
