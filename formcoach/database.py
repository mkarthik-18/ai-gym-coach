"""Store only summary rows, never camera frames or landmark coordinates."""
from contextlib import contextmanager
from pathlib import Path
import os
import sqlite3

def database_path():
    return os.getenv("FORMCOACH_DB","data/formcoach.sqlite3")

@contextmanager
def connect():
    path=database_path()
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(path,timeout=10)
    con.row_factory=sqlite3.Row
    try:
        with con:yield con
    finally:con.close()

def initialize():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS workouts (
          id TEXT PRIMARY KEY, owner_hash TEXT NOT NULL,
          exercise TEXT NOT NULL, mode TEXT NOT NULL CHECK(mode IN ('camera','demo')),
          side TEXT NOT NULL, target_sets INTEGER NOT NULL, target_reps INTEGER NOT NULL,
          counted_reps INTEGER NOT NULL, completed_sets INTEGER NOT NULL,
          duration_seconds INTEGER NOT NULL, completed INTEGER NOT NULL CHECK(completed IN (0,1)),
          ended_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS history_owner ON workouts(owner_hash,ended_at);
        """)
        con.execute("PRAGMA journal_mode=WAL")

def save(owner_hash,summary):
    with connect() as con:
        con.execute("""INSERT OR IGNORE INTO workouts VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(
            summary["id"],owner_hash,summary["exercise"],summary["mode"],summary["side"],
            summary["target_sets"],summary["target_reps"],summary["counted_reps"],
            summary["completed_sets"],summary["duration_seconds"],int(summary["completed"]),summary["ended_at"]))
    # IDs are unique, preventing duplicate end/save requests.

def history(owner_hash):
    with connect() as con:
        rows=con.execute("""SELECT id,exercise,mode,side,target_sets,target_reps,counted_reps,completed_sets,
            duration_seconds,completed,ended_at FROM workouts WHERE owner_hash=? ORDER BY ended_at DESC LIMIT 200""",(owner_hash,)).fetchall()
    return [dict(r) for r in rows]

def clear(owner_hash):
    with connect() as con:
        con.execute("DELETE FROM workouts WHERE owner_hash=?",(owner_hash,))
