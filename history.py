"""Append-only per-expiry broker history and a rolling baseline. Never stores uploads."""

from __future__ import annotations

import json
import sqlite3
import zlib
from contextlib import contextmanager
from pathlib import Path

from flow import snapshot

# Persist just one compressed CSV of the last successful chain per day/expiry.
DDL = (
    """CREATE TABLE IF NOT EXISTS nifty_flow_v1 (
        day_ist TEXT NOT NULL, expiry TEXT NOT NULL, seconds INTEGER NOT NULL,
        point TEXT NOT NULL, PRIMARY KEY (day_ist, expiry, seconds))""",
    """CREATE TABLE IF NOT EXISTS nifty_last_v1 (
        day_ist TEXT NOT NULL, expiry TEXT NOT NULL, raw BYTEA NOT NULL,
        PRIMARY KEY (day_ist, expiry))""",
)


class History:
    def __init__(self, url=None, path=None):
        self.url = url
        self.path = Path(path or Path(__file__).parent / ".data" / "sessions.sqlite")

    @contextmanager
    def transaction(self, write=False):
        if self.url:
            import psycopg

            db = psycopg.connect(self.url, connect_timeout=5)
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            db = sqlite3.connect(self.path, timeout=7)
        try:

            def run(sql, params=()):
                return db.execute(sql.replace("?", "%s") if self.url else sql, params)

            if self.url:
                run("SET LOCAL statement_timeout = '12s'")
                run("SELECT pg_advisory_xact_lock(48557291)")
            if write and not self.url:
                run("BEGIN IMMEDIATE")
            for sql in DDL:
                run(sql)
            yield run
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def dates(self):
        with self.transaction() as run:
            return run(
                "SELECT DISTINCT day_ist,expiry FROM nifty_flow_v1 ORDER BY day_ist DESC,expiry"
            ).fetchall()

    @staticmethod
    def _read(run, group):
        rows = run(
            "SELECT point FROM nifty_flow_v1 WHERE day_ist=? AND expiry=? ORDER BY seconds", group
        )
        return [json.loads(r[0]) for r in rows]

    def read(self, day, expiry):
        with self.transaction() as run:
            return self._read(run, (str(day), str(expiry)))

    def append(self, frame, dump, restore):
        if frame.origin != "broker":
            raise ValueError("Only broker readings can enter the live archive.")
        group = (frame.stamp.date().isoformat(), frame.expiry.isoformat())
        second = frame.stamp.hour * 3600 + frame.stamp.minute * 60 + frame.stamp.second
        with self.transaction(True) as run:
            last = run(
                "SELECT MAX(seconds) FROM nifty_flow_v1 WHERE day_ist=? AND expiry=?", group
            ).fetchone()[0]
            # A redraw or two simultaneous viewers should not manufacture zero-volume bars.
            if last is not None and second - last < 10:
                return self._read(run, group), False
            rec = run("SELECT raw FROM nifty_last_v1 WHERE day_ist=? AND expiry=?", group).fetchone()
            before = restore(zlib.decompress(bytes(rec[0]))) if rec else None
            point = snapshot(frame, before)
            run(
                "INSERT INTO nifty_flow_v1 VALUES (?,?,?,?)",
                (*group, second, json.dumps(point, allow_nan=False)),
            )
            run(
                """INSERT INTO nifty_last_v1 VALUES (?,?,?)
                   ON CONFLICT (day_ist,expiry) DO UPDATE SET raw=excluded.raw""",
                (*group, zlib.compress(dump(frame), 3)),
            )
            return self._read(run, group), True
