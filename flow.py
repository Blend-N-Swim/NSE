"""Two-sided measures over paired NIFTY strikes. No exchange or user credentials here."""

from __future__ import annotations

import csv
import io
import json
import math
from pathlib import Path

# All money is stored in INR. Positive and released OI amounts are magnitudes.
KEYS = ("turn", "added", "released", "net", "buy", "sell", "bid", "ask", "buyOrders", "sellOrders")
BOOK = (
    ("buy", "buy_qty"),
    ("sell", "sell_qty"),
    ("bid", "bid_qty"),
    ("ask", "ask_qty"),
    ("buyOrders", "buy_orders"),
    ("sellOrders", "sell_orders"),
)


def key(frame):
    return (frame.origin, frame.expiry, frame.stamp.date(), frame.clock_kind)


def snapshot(frame, previous=None):
    """Keep the current full-chain baseline separate from the user's display filter."""
    if previous is not None and (key(frame) != key(previous) or frame.stamp <= previous.stamp):
        previous = None
    old = {r.strike: r for r in previous.rows} if previous else {}
    return {
        "time": frame.stamp.strftime("%H:%M:%S"),
        "spot": frame.spot,
        "n": len(frame.rows),
        "diffN": len(set(old).union(r.strike for r in frame.rows)),
        "secs": int(
            (frame.stamp.replace(microsecond=0) - previous.stamp.replace(microsecond=0)).total_seconds()
        )
        if previous
        else None,
        **compare(frame.rows, old),
    }


def compare(rows, prior):
    """Never compare one side on a wider strike universe than its counterpart."""
    sums = {k: [0.0, 0.0, 0] for k in KEYS}

    def collect(name, a, b):
        pair = sums[name]
        pair[0] += a
        pair[1] += b
        pair[2] += 1

    for row in rows:
        for k, attr in BOOK:
            a, b = getattr(row.ce, attr), getattr(row.pe, attr)
            if a is not None and b is not None:
                collect(k, a, b)
        prev = prior.get(row.strike)
        if prev is None:
            continue
        legs = [(row.ce, prev.ce), (row.pe, prev.pe)]
        # A zero increment costs zero even for strikes with no print.
        for raw, kind in (("oi", "oi"), ("volume", "turn")):
            values = []
            for new, was in legs:
                x, y = getattr(new, raw), getattr(was, raw)
                if x is None or y is None or (kind == "turn" and x < y):
                    break
                if x != y and (new.ltp is None or new.ltp <= 0):
                    break
                values.append((x - y) * (new.ltp or 0))
            if len(values) != 2:
                continue
            if kind == "turn":
                collect(kind, *values)
            else:
                collect("added", *(max(0, v) for v in values))
                collect("released", *(max(0, -v) for v in values))
                collect("net", *values)
    return {k: [round(a, 5), round(b, 5), n] if n else [None, None, 0] for k, (a, b, n) in sums.items()}


def replay(frames):
    ordered = sorted(frames, key=lambda f: f.stamp)
    if not ordered:
        return []
    out = []
    prev = None
    for frame in ordered:
        if key(frame) != key(ordered[-1]):
            continue
        if prev and frame.stamp.replace(microsecond=0) == prev.stamp.replace(microsecond=0):
            raise ValueError("Duplicate timestamp in history.")
        out.append(snapshot(frame, prev))
        prev = frame
    return out


def pack(points, day, expiry, source, multiplier, stale=False):
    enabled = multiplier is not None
    if not enabled:
        multiplier = 1
        points = [dict(p, **{k: [None, None, 0] for k in KEYS[:4]}) for p in points]
    if not math.isfinite(multiplier) or not 1 <= multiplier <= 100000 or int(multiplier) != multiplier:
        raise ValueError("Invalid premium quantity multiplier.")
    if not points:
        raise ValueError("Empty history.")
    return {
        "version": 1,
        "day": str(day),
        "expiry": str(expiry),
        "source": source,
        "moneyEnabled": enabled,
        "multiplier": int(multiplier),
        "stale": bool(stale),
        "points": points,
    }


def payload_json(data):
    return (
        json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )


def render(data, embedded=True):
    source = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    return source.replace("__EMBED__", "true" if embedded else "false").replace(
        "__DATA__", payload_json(data)
    )


def history_csv(data):
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(
        [
            "date_ist",
            "time_ist",
            "expiry",
            "spot",
            "elapsed_seconds",
            "strikes",
            "interval_strikes",
            "units_per_volume_and_oi",
        ]
        + [
            k + suffix
            for k in KEYS
            for suffix in (
                ("_ce_inr", "_pe_inr", "_paired") if k in KEYS[:4] else ("_ce", "_pe", "_paired")
            )
        ]
    )
    for p in data["points"]:
        values = [
            data["day"],
            p["time"],
            data["expiry"],
            p["spot"],
            p["secs"],
            p["n"],
            p["diffN"],
            data["multiplier"] if data["moneyEnabled"] else None,
        ]
        for k in KEYS:
            a, b, n = p[k]
            scale = data["multiplier"] if k in KEYS[:4] else 1
            values.extend([None if x is None else round(x * scale, 5) for x in (a, b)] + [n])
        w.writerow(values)
    return buf.getvalue().encode("utf-8-sig")
