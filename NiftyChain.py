"""NIFTY Flow | Streamlit entry point.

Run locally with: python -m streamlit run NiftyChain.py
Based on https://github.com/Talkative-Banana/NSE-Option-Chain (MIT).
The original's visual rules are available in Classic. Data adapters, replay,
analytics, report export and the default interface are new in this edition.

MIT License

Copyright (c) 2026 Lakshay Bansal

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import time
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from datetime import time as clock
from html import escape

import requests
import streamlit as st

import flow
from history import History

# 1. Edit defaults here. Keep provider credentials outside the code.
IST = timezone(timedelta(hours=5, minutes=30), "IST")
INDEX_KEY = "NSE_INDEX|Nifty 50"
DEFAULT_RANGE = 500
WINDOWS = [150, 250, 500, 750, 1000, 1500, 0]
DEFAULT_CE, DEFAULT_PE = 128.0, 128.0
POLL_START, POLL_END = clock(9, 15), clock(15, 30)
MAX_UPLOAD = 10 * 1024 * 1024
DEMO_DAY = date(2026, 12, 28)
DEMO_EXPIRIES = (date(2026, 12, 29), date(2027, 1, 5))
DEMO_SPOTS = (
    25278.20,
    25287.55,
    25284.00,
    25293.80,
    25301.60,
    25308.15,
    25305.70,
    25317.40,
    25310.90,
    25316.25,
    25324.70,
    25337.50,
) + tuple(
    round(25330 + 3.3 * i + 21 * math.sin(i / 2.7) - 13 * math.sin(i / 1.55), 2) for i in range(49)
)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@dataclass(frozen=True)
class Leg:
    oi: float | None = None
    pct: float | None = None  # Change from provider baseline, never our previous poll
    ltp: float | None = None
    iv: float | None = None
    volume: float | None = None
    bid: float | None = None
    ask: float | None = None
    bid_qty: float | None = None
    ask_qty: float | None = None
    buy_qty: float | None = None
    sell_qty: float | None = None
    buy_orders: float | None = None
    sell_orders: float | None = None


@dataclass(frozen=True)
class Row:
    strike: float
    ce: Leg
    pe: Leg


@dataclass(frozen=True)
class Frame:
    expiry: date
    stamp: datetime  # aware, IST
    spot: float
    rows: tuple[Row, ...]  # full, sorted snapshot
    origin: str  # demo, file or broker
    clock_kind: str = "snapshot"
    notice: str = ""


def now_ist():
    return datetime.now(IST)


def label_date(d):
    return f"{d.day:02d}-{MONTHS[d.month - 1]}-{d.year}"


def parse_date(s):
    s = str(s).strip()
    try:
        match = re.fullmatch(r"(\d{1,2})[- ]([a-zA-Z]{3})[- ](\d{4})", s)
        if match:
            dd, mon, year = match.groups()
            return date(int(year), MONTHS.index(mon.title()) + 1, int(dd))
        return date.fromisoformat(s)
    except ValueError:
        raise ValueError("Use YYYY-MM-DD or DD-Mon-YYYY for the expiry.") from None


def parse_time(s):
    s = str(s).strip().removesuffix(" IST")
    try:
        if re.match(r"^\d{1,2}-[A-Za-z]{3}-", s):
            day, tm = s.split(" ", 1)
            s = parse_date(day).isoformat() + "T" + tm
        if "T" not in s and " " not in s:
            raise ValueError
        dt = datetime.fromisoformat(s)
        return (dt if dt.tzinfo else dt.replace(tzinfo=IST)).astimezone(IST)
    except (ValueError, OverflowError):
        raise ValueError(
            "Snapshot time must contain both date and time, e.g. 2026-12-28 10:15:00."
        ) from None


def num(value, *, signed=False, required=False):
    if value is None or str(value).strip().lower() in ("", "-", "—", "null", "n/a", "na"):
        if required:
            raise ValueError("Spot and strike are required.")
        return None
    try:
        n = float(str(value).strip().replace(",", "").removesuffix("%"))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Check the numeric fields. Use blank cells for missing data.") from None
    if not math.isfinite(n) or abs(n) > 1e16 or (n < 0 and not signed):
        raise ValueError("Invalid value. Only changes can be negative and all values must be finite.")
    if required and n <= 0:
        raise ValueError("Spot and strike must be above zero.")
    return n


def ratio(a, b, multiplier=1):
    if a is None or b is None or b <= 0:
        return None
    value = multiplier * a / b
    return value if math.isfinite(value) else None


def percent(oi, change=None, prior=None):
    if oi is None:
        return None
    if prior is None and change is not None:
        prior = oi - change
    return None if prior is None else ratio(oi - prior, prior, 100)


def d_percent(row):
    a, b = row.ce.oi, row.pe.oi
    return None if a is None or b is None else ratio(a - b, a + b, 100)


def make_frame(expiry, stamp, spot, rows, origin, clock_kind="snapshot"):
    ordered = tuple(sorted(rows, key=lambda r: r.strike))
    if not ordered:
        raise ValueError("No option rows for this expiry.")
    if len(ordered) > 2500 or len({r.strike for r in ordered}) != len(ordered):
        raise ValueError(
            "Too many rows or duplicate strikes. Supply one NIFTY chain per expiry and time."
        )
    if not any(r.ce != Leg() or r.pe != Leg() for r in ordered):
        raise ValueError("The option rows have no usable price, IV, volume or OI data.")
    if stamp.date() > expiry:
        raise ValueError("The snapshot date comes after expiry. Check the dates.")
    return Frame(expiry, stamp, num(spot, required=True), ordered, origin, clock_kind)


def previous_rows(frame, previous):
    if (
        previous
        and (frame.expiry, frame.origin, frame.stamp.date())
        == (previous.expiry, previous.origin, previous.stamp.date())
        and previous.stamp < frame.stamp
    ):
        return {r.strike: r for r in previous.rows}
    return {}


def delta(row, old, side):
    a = getattr(row, side).oi
    b = getattr(old, side).oi if old else None
    return None if a is None or b is None else a - b


def scope(frame, radius):
    rows = [r for r in frame.rows if not radius or abs(r.strike - frame.spot) <= radius]
    if not rows:
        raise ValueError("No strikes in this window. Select All strikes or check the supplied spot.")
    atm = min(rows, key=lambda r: abs(r.strike - frame.spot))
    return rows, atm


def peak(rows, side, classic=False):
    valid = [r for r in rows if getattr(r, side).oi is not None and (not classic or r.strike % 500 != 0)]
    return max(valid, key=lambda r: getattr(r, side).oi, default=None)


def paired_totals(rows):
    pairs = [r for r in rows if r.ce.oi is not None and r.pe.oi is not None]
    return len(pairs), sum(r.ce.oi for r in pairs), sum(r.pe.oi for r in pairs)


def nearest(rows, side, target, n=5):
    quotes = [r for r in rows if (getattr(r, side).ltp or 0) > 0]
    return sorted(quotes, key=lambda r: (abs(getattr(r, side).ltp - target), r.strike))[:n]


# 2. Providers. Each produces a Frame. All examples are invented, never live.
def demo(expiry, step):
    spot = DEMO_SPOTS[step]
    stamp = datetime.combine(DEMO_DAY, clock(10, 12), IST) + timedelta(seconds=step * 30)
    far = expiry != DEMO_EXPIRIES[0]

    def leg(k, call):
        sign = 1 if call else -1
        offset = k - spot
        x = (k - 25300) / 50
        hump = math.exp(-(((x - (3 if call else -3)) / 4.0) ** 2))
        baseline = 10500 + 64000 * hump + (28000 if k % 100 == 0 else 0)
        if k == (25500 if call else 25200):
            baseline += 166000
        baseline += 12000 * (1 + math.cos(x * 2.7 + sign))
        prior = int(baseline * (0.73 if far else 1))
        change = 0.12 + 0.38 * math.sin(0.68 * x + 1.6 * sign) + 0.04 * math.cos(2 * x + step / 2)
        oi = round(prior * (1 + change))
        width = 172 if not far else 353
        value = (math.hypot(offset, width) - sign * offset) / 2
        ltp = round(value * 20) / 20
        iv = round(13.25 + abs(x) * 0.39 + sign * 0.21 + 0.14 * math.cos(x + step), 2)
        activity = math.exp(-abs(x) / 3.3)
        volume = int(
            580000 * activity
            + sum(
                max(
                    0,
                    (
                        1650
                        + 770 * math.sin(t / 3.2 + 0.3)
                        + 550 * sign * math.sin(t / 4.7)
                        + 520 * sign * math.cos(t / 2.3)
                        + 440 * math.cos(t * 1.4 + x)
                    )
                    * activity
                    + 110,
                )
                for t in range(1, step + 1)
            )
        )
        pulse = math.sin(step / 4.7) * sign
        bq = round((15 + 235 * activity) * (1 + 0.32 * pulse + 0.24 * math.cos(0.8 * x + step)))
        aq = round((14 + 225 * activity) * (1 - 0.3 * pulse + 0.22 * math.sin(0.4 * x - step)))

        return Leg(
            oi,
            percent(oi, prior=prior),
            ltp,
            iv,
            volume,
            round(max(0, ltp - 0.10), 2),
            round(ltp + 0.10, 2),
            bq * 20,
            aq * 20,
            bq * 146,
            aq * 149,
            round(bq * 0.74),
            round(aq * 0.69),
        )

    return make_frame(
        expiry,
        stamp,
        spot,
        [Row(k, leg(k, True), leg(k, False)) for k in range(23300, 27301, 50)],
        "demo",
        "simulated",
    )


def nse_leg(data):
    data = data or {}
    oi = num(data.get("openInterest"))
    pct = num(data.get("pchangeinOpenInterest"), signed=True)
    if pct is None:
        pct = percent(oi, change=num(data.get("changeinOpenInterest"), signed=True))
    return Leg(
        oi,
        pct,
        num(data.get("lastPrice")),
        num(data.get("impliedVolatility")),
        num(data.get("totalTradedVolume")),
        num(data.get("bidprice", data.get("bidPrice"))),
        num(data.get("askPrice", data.get("askprice"))),
        num(data.get("bidQty")),
        num(data.get("askQty")),
        num(data.get("totalBuyQuantity")),
        num(data.get("totalSellQuantity")),
    )


def read_nse(blob):
    """Read one or several authorized records-format snapshots from disk."""
    payload = json.loads(blob.decode("utf-8-sig"))
    frames = []
    for doc in payload if isinstance(payload, list) else [payload]:
        data = doc["records"]
        stamp = parse_time(data["timestamp"])
        groups = {}
        for item in data["data"]:
            ce, pe = item.get("CE") or {}, item.get("PE") or {}
            for opt in (ce, pe):
                if str(opt.get("underlying") or "NIFTY").upper() not in ("NIFTY", "NIFTY 50"):
                    raise ValueError("This tool takes NIFTY 50 files only.")
            days = {parse_date(x["expiryDate"]) for x in (item, ce, pe) if x.get("expiryDate")}
            if not days and len(data.get("expiryDates", [])) == 1:
                days.add(parse_date(data["expiryDates"][0]))
            if len(days) != 1:
                raise ValueError("Each strike needs one unambiguous expiryDate.")
            row = Row(num(item["strikePrice"], required=True), nse_leg(ce), nse_leg(pe))
            groups.setdefault(days.pop(), []).append(row)
        for expiry, rows in groups.items():
            frames.append(make_frame(expiry, stamp, data["underlyingValue"], rows, "file", "source"))
    return frames


# Store source fields, then recompute derived columns on import.
FIELDS = (
    "oi",
    "pct",
    "ltp",
    "iv",
    "volume",
    "bid",
    "ask",
    "bid_qty",
    "ask_qty",
    "buy_qty",
    "sell_qty",
    "buy_orders",
    "sell_orders",
)
FLAT_FIELDS = ["symbol", "origin", "clock_kind", "timestamp", "expiry", "spot", "strike"] + [
    side + "_" + field for side in ("ce", "pe") for field in FIELDS
]


def csv_bytes(frames: Iterable[Frame]):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(FLAT_FIELDS + ["d_pct", "ce_oi_delta", "pe_oi_delta"])
    history = {}
    for frame in frames:
        old = previous_rows(frame, history.get(frame.expiry))
        for r in frame.rows:
            vals = [getattr(leg, field) for leg in (r.ce, r.pe) for field in FIELDS]
            writer.writerow(
                [
                    "NIFTY",
                    frame.origin,
                    frame.clock_kind,
                    frame.stamp.isoformat(),
                    frame.expiry.isoformat(),
                    frame.spot,
                    r.strike,
                ]
                + vals
                + [d_percent(r), delta(r, old.get(r.strike), "ce"), delta(r, old.get(r.strike), "pe")]
            )
        history[frame.expiry] = frame
    return buf.getvalue().encode("utf-8-sig")


def csv_grid(blob):
    return [
        line
        for line in csv.reader(io.StringIO(blob.decode("utf-8-sig")), strict=True)
        if any(x.strip() for x in line)
    ]


def is_wide(grid):
    return any(
        any(x.strip().lower() in ("strike", "strike price") for x in line)
        and sum(x.strip().lower() == "oi" for x in line) == 2
        for line in grid[:4]
    )


def read_flat(grid):
    names = [x.strip().lower() for x in grid[0]]
    if not {"timestamp", "expiry", "spot", "strike", "ce_oi", "pe_oi"} <= set(names):
        raise ValueError("Use the supplied flat CSV header or a calls / strike / puts CSV.")
    if len(set(names)) != len(names):
        raise ValueError("Duplicate column name in CSV.")
    groups = {}
    for line in grid[1:]:
        if len(line) != len(names):
            raise ValueError("CSV row length differs from the header. Quote numbers containing commas.")
        obj = dict(zip(names, line))
        if obj.get("symbol", "NIFTY").strip().upper() not in ("NIFTY", "NIFTY 50"):
            raise ValueError("Import only NIFTY 50 snapshots.")

        def leg(side, obj=obj):
            return Leg(*(num(obj.get(side + "_" + key), signed=key == "pct") for key in FIELDS))

        row = Row(num(obj["strike"], required=True), leg("ce"), leg("pe"))
        day, stamp = parse_date(obj["expiry"]), parse_time(obj["timestamp"])
        origin = "demo" if obj.get("origin") == "demo" else "file"
        kind = obj.get("clock_kind", "snapshot")
        if kind not in ("snapshot", "received", "source", "manual", "simulated"):
            kind = "snapshot"
        key = day, stamp, num(obj["spot"], required=True), origin, kind
        groups.setdefault(key, []).append(row)
    return [
        make_frame(day, stamp, spot, rows, origin, kind)
        for (day, stamp, spot, origin, kind), rows in groups.items()
    ]


def read_wide(grid, expiry, stamp, spot):
    """Calls and puts share field names. Locate columns relative to Strike."""

    def clean(s):
        return re.sub("[^a-z0-9]", "", s.lower())

    head = next(i for i, line in enumerate(grid[:4]) if is_wide([line]))
    titles = [clean(x) for x in grid[head]]
    mid = next(i for i, x in enumerate(titles) if x in ("strike", "strikeprice"))

    def fields(indices):
        return {titles[i]: i for i in indices if titles[i]}

    calls, puts = fields(range(mid)), fields(range(mid + 1, len(titles)))
    if any(not {"oi", "ltp"} <= set(f) for f in (calls, puts)):
        raise ValueError("Expected OI and LTP on each side of Strike.")
    rows = []
    for line in grid[head + 1 :]:
        if any(c.strip().lower() in ("total", "totals") for c in line):
            continue
        if len(line) < len(titles) and any(titles[len(line) :]):
            raise ValueError("Missing columns in wide CSV. Check delimiters and alignment.")
        if not line[mid].strip():
            continue

        def leg(cols, line=line):
            def get(*names, signed=False):
                return next((num(line[cols[k]], signed=signed) for k in names if k in cols), None)

            oi = get("oi")
            change = get("chnginoi", "changeinoi", "chgoi", "chngoi", signed=True)
            return Leg(
                oi,
                percent(oi, change=change),
                get("ltp"),
                get("iv"),
                get("volume", "vol"),
                get("bid", "bidprice"),
                get("ask", "askprice"),
                get("bidqty", "bidquantity"),
                get("askqty", "askquantity"),
            )

        rows.append(Row(num(line[mid], required=True), leg(calls), leg(puts)))
    return [make_frame(expiry, stamp, spot, rows, "file", "manual")]


def read_paste(text, expiry, stamp, spot):
    """The linked app's displayed 12-column body. Ignore its old deltas and D%."""
    rows = []
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        fields = line.split("\t") if "\t" in line else line.split()
        if len(fields) != 12:
            raise ValueError(
                "Paste the 12 data columns only, one strike per line. Leave out both header rows."
            )
        values = [num(x, signed=i in (2, 4, 6, 8, 11), required=i == 5) for i, x in enumerate(fields)]
        ivc, oc, pc, lc, _, k, _, lp, pp, op, ivp, check = values
        row = Row(k, Leg(oc, pc, lc, ivc), Leg(op, pp, lp, ivp))
        d = d_percent(row)
        if d is not None and check is not None and abs(d - check) > 0.02:
            raise ValueError("D% does not match these OI values. Check the pasted column order.")
        rows.append(row)
    return [make_frame(expiry, stamp, spot, rows, "file", "manual")]


def timeline(frames):
    if not frames:
        raise ValueError("The file contains no option chains.")
    indexed = {}
    for frame in frames:
        series = indexed.setdefault(frame.expiry, {})
        if frame.stamp.replace(microsecond=0) in series:
            raise ValueError("Conflicting snapshots at the same time. Check spot, source and expiry.")
        series[frame.stamp.replace(microsecond=0)] = frame
    if len({(f.origin, f.clock_kind) for f in frames}) > 1:
        raise ValueError("Keep one data source and time convention per upload.")
    return {day: [v[t] for t in sorted(v)] for day, v in sorted(indexed.items())}


class FeedError(Exception):
    """Safe message to display without request headers or provider response bodies."""


def broker_get(token, endpoint, **params):
    if endpoint not in ("contract", "chain", "quotes"):
        raise FeedError("Unknown market-data request.")
    try:
        response = requests.get(
            (
                "https://api.upstox.com/v2/market-quote/quotes"
                if endpoint == "quotes"
                else "https://api.upstox.com/v2/option/" + endpoint
            ),
            headers={"Accept": "application/json", "Authorization": "Bearer " + token},
            params={"instrument_key": INDEX_KEY, **params},
            timeout=(4, 12),
            allow_redirects=False,
        )
        if response.status_code in (401, 403):
            raise FeedError("Upstox denied access. Check the local token and data permissions.")
        if response.status_code == 429:
            raise FeedError("Upstox rate limit reached. Wait before refreshing.")
        if response.status_code != 200:
            raise FeedError(f"Upstox returned HTTP {response.status_code}.")
        obj = response.json()
        if (
            obj.get("status") != "success"
            or not isinstance(obj.get("data"), dict if endpoint == "quotes" else list)
            or not obj["data"]
        ):
            raise FeedError("No usable data returned by Upstox.")
        return obj["data"]
    except (requests.RequestException, ValueError, AttributeError, UnicodeError):
        raise FeedError("No valid Upstox response. Check the connection and access token.") from None


def broker_expiries(token):
    try:
        days = sorted({parse_date(d["expiry"]) for d in broker_get(token, "contract")})
        days = [d for d in days if d >= now_ist().date()]
        if not days:
            raise ValueError
        return days
    except (KeyError, TypeError, ValueError):
        raise FeedError("No valid current NIFTY expiries in the contract response.") from None


def full_depth(token, payload):
    """The chain alone has best sizes. Full quotes supply summed quantities and order counts."""
    keys = sorted(
        {
            opt["instrument_key"]
            for item in payload
            for opt in (item.get("call_options"), item.get("put_options"))
            if opt
            and isinstance(opt.get("instrument_key"), str)
            and re.fullmatch(r"NSE_FO[|][0-9]+", opt["instrument_key"])
        }
    )
    quotes = {}
    for i in range(0, len(keys), 180):
        block = broker_get(token, "quotes", instrument_key=",".join(keys[i : i + 180]))
        for q in block.values():
            if isinstance(q, dict) and q.get("instrument_token") in keys:
                quotes[q["instrument_token"]] = q
    return quotes


def order_count(quote, side):
    levels = (quote.get("depth") or {}).get(side)
    if not isinstance(levels, list) or not levels:
        return None
    counts = [num(x.get("orders")) for x in levels[:5]]
    return sum(counts) if None not in counts else None


def broker_frame(token, expiry):
    payload = broker_get(token, "chain", expiry_date=expiry.isoformat())

    notice = ""
    quotes = {}
    try:
        if setting("FULL_DEPTH", "true").lower() not in ("false", "no", "0"):
            quotes = full_depth(token, payload)
    except (FeedError, KeyError, TypeError, ValueError, AttributeError):
        notice = "Full quotes unavailable for this poll. Order counts and total quantities are omitted."

    def leg(opt):
        opt = opt or {}
        md = opt.get("market_data") or {}
        oi = num(md.get("oi"))
        quote = quotes.get(opt.get("instrument_key")) or {}
        return Leg(
            oi,
            percent(oi, prior=num(md.get("prev_oi"))),
            num(md.get("ltp")),
            num((opt.get("option_greeks") or {}).get("iv")),
            num(md.get("volume")),
            num(md.get("bid_price")),
            num(md.get("ask_price")),
            num(md.get("bid_qty")),
            num(md.get("ask_qty")),
            num(quote.get("total_buy_quantity")),
            num(quote.get("total_sell_quantity")),
            order_count(quote, "buy"),
            order_count(quote, "sell"),
        )

    try:
        rows = []
        spots = []
        for obj in payload:
            if parse_date(obj["expiry"]) != expiry or obj.get("underlying_key") != INDEX_KEY:
                raise ValueError
            spots.append(num(obj["underlying_spot_price"], required=True))
            rows.append(
                Row(
                    num(obj["strike_price"], required=True),
                    leg(obj.get("call_options")),
                    leg(obj.get("put_options")),
                )
            )
        if max(spots) != min(spots):
            raise ValueError
        return replace(
            make_frame(expiry, now_ist(), spots[0], rows, "broker", "received"), notice=notice
        )
    except (KeyError, ValueError, AttributeError, TypeError, OverflowError):
        raise FeedError("Inconsistent NIFTY quote, strike or expiry in the broker response.") from None


def in_window(dt):
    dt = dt.astimezone(IST)
    return dt.weekday() < 5 and POLL_START <= dt.time() <= POLL_END


def retryable(message):
    return any(text in message for text in ("No valid Upstox response", "HTTP 5", "rate limit"))


def refresh_feed(state, token, expiry, enabled, seconds, manual):
    """Keep the chain pair for the table, with bounded retry after transient failures."""
    now = now_ist()
    if state.get("contract") != (expiry, now.date()):
        state.clear()
        state["contract"] = expiry, now.date()
    due = time.monotonic() - state.get("attempt", -1e12) >= seconds
    if (
        manual
        or "attempt" not in state
        or (
            enabled
            and due
            and in_window(now)
            and (
                not state.get("error")
                or (state.get("retry") and time.monotonic() >= state.get("retry_at", 0))
            )
        )
    ):
        state["attempt"] = time.monotonic()
        try:
            latest = broker_frame(token, expiry)
            state["previous"], state["current"] = state.get("current"), latest
            state.pop("error", None)
            state["failures"] = 0
            state["retry"] = False
        except FeedError as exc:
            state["error"] = str(exc)
            state["failures"] = 1 if manual else state.get("failures", 0) + 1
            state["retry"] = retryable(str(exc)) and state["failures"] < 4
            state["retry_at"] = time.monotonic() + max(60, seconds) * 2 ** (state["failures"] - 1)
    return state.get("current"), state.get("previous"), state.get("error")


# 3. Presentation shared by Streamlit and the offline HTML export.
CSS = """
.nc {
 --ink:#142c3e; --muted:#51667a; --line:#dfe7ed; --ce:#007d52; --pe:#c23345;
 --ces:#e5f6f0; --pes:#fdecf0; --paper:#fff; color:var(--ink);
 font:14px/1.4 'Segoe UI',Inter,Arial,sans-serif; font-variant-numeric:tabular-nums;
}
.nc * {box-sizing:border-box}
.nc .top, .nc .hline, .nc .meta, .nc .brand {display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.nc .top,.nc .hline {justify-content:space-between}
.nc .brand {font-size:25px;font-weight:700;letter-spacing:-.8px;line-height:1.25}
.nc .symbol {width:34px;height:34px;display:flex;justify-content:center;align-items:center;
 gap:3px;background:#10364a;border-radius:10px}
.nc .symbol i {width:4px;background:#59e3be;height:12px;transform:skew(-12deg);border-radius:1px}
.nc .symbol i:nth-child(2) {height:21px;background:#fff}
.nc .symbol i:nth-child(3) {height:16px}
.nc .meta,.nc .note {color:var(--muted);font-size:12px}
.nc .note {padding:9px 0 0;line-height:1.55}
.nc .flag {display:inline-flex;align-items:center;gap:6px;font-size:11px;letter-spacing:.6px;
 background:#e2f5ef;color:#006050;padding:5px 9px;border-radius:5px;font-weight:700}
.nc .demo {background:#fff0d0;color:#815300}
.nc .err {background:#ffe5e5;color:#921b1b}
.nc .flag:before {content:"";width:6px;height:6px;border-radius:50%;background:currentColor}
.nc .tiles {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:18px}
.nc .tile {border:1px solid var(--line);background:#fff;border-radius:12px;padding:14px 18px;min-width:0}
.nc .tile:first-child {background:#10364a;border-color:#10364a;color:white}
.nc .tile small,.nc .tiny {display:block;font-size:11px;font-weight:700;letter-spacing:.92px;text-transform:uppercase;color:var(--muted)}
.nc .tile strong {display:block;font-size:clamp(20px,2vw,29px);line-height:1.3;letter-spacing:-.8px;margin:5px 0 3px;overflow-wrap:anywhere}
.nc .tile span {display:block;color:var(--muted);font-size:12px}
.nc .tile:first-child small {color:#79e7ce}
.nc .tile:first-child span {color:#deeff4}
.nc .hline {margin:1px 0 10px;font-size:12px;color:var(--muted)}
.nc .hline b {font-weight:700;color:var(--ink)}
.nc .call, .nc .call b {color:var(--ce)}
.nc .put, .nc .put b {color:var(--pe)}
.nc .pair {display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.nc .pill {font-weight:600;font-size:12px}
.nc .pill:before {content:"";display:inline-block;width:8px;height:8px;background:currentColor;
 margin-right:6px;border-radius:2px}
.nc .well {border:1px solid var(--line);border-radius:12px;overflow:auto;max-height:73vh;
 background:#fff;scrollbar-width:thin;scrollbar-color:#bcccd7 #f4f7fa}
.nc table.grid {border:0;width:100%;border-collapse:separate;border-spacing:0;margin:0;
 font-size:13px;color:var(--ink);font-weight:500;white-space:nowrap;line-height:1.35}
.nc .grid th,.nc .grid td {padding:8px 9px;text-align:right;border:0;border-bottom:1px solid #e7edf2;
 vertical-align:middle;font-size:inherit;font-weight:inherit;line-height:inherit;color:inherit}
.nc table.grid thead {position:sticky;top:0;z-index:3}
.nc table.grid th {font-weight:600;color:#42596c;font-size:12px;background:#f7f9fb}
.nc table.grid .group th {text-transform:uppercase;font-weight:700;letter-spacing:1.25px;text-align:center;padding:9px 6px}
.nc table.grid .ce {background:var(--ces);color:var(--ce)}
.nc table.grid .pe {background:var(--pes);color:var(--pe)}
.nc table.grid .mid {background:#edf2f6;color:#1d3e54;font-weight:700;text-align:center}
.nc table.grid .bold {font-weight:700}
.nc .grid tbody tr:last-child td {border-bottom:0}
.nc .grid tbody tr:hover td {box-shadow:inset 0 0 0 100px #2468900a}
.nc .grid .atm {background:#fff6dd}
.nc .grid .atm td {border-top:1px solid #e6ba4b;border-bottom:1px solid #e6ba4b}
.nc .grid .atm .mid {background:#ffdf8d;color:#563900}
.nc .atm-tag {font-size:9px;margin-left:5px;letter-spacing:.4px}
.nc td.up {color:#006957;background:#eeF9f4}
.nc td.down {color:#ae3450;background:#fef0f3}
.nc .grid .dim {color:#8093a1}
.nc .grid .peak {font-weight:700;box-shadow:inset 0 -2px currentColor}
.nc .profile {height:8px;background:#eff3f7;border-radius:2px;overflow:hidden}
.nc .profile i {height:100%;display:block;border-radius:2px}
.nc .grid td.bar {width:26%;padding:0 10px}
.nc .split {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.nc .watch {color:inherit;font-weight:700;font-size:14px;padding-bottom:10px}
.nc .watch.call {color:var(--ce)} .nc .watch.put {color:var(--pe)}
.nc .watch span {font-size:12px;color:var(--muted);font-weight:400}
.nc .classic td,.nc .classic th {border-right:1px solid #ddd!important;padding:6px!important;font-size:12px!important}
.nc .classic .classic-atm {background:#ff4d4d}
.nc .classic tr .mid {background:#917d7d!important;color:#111!important}
.nc .classic .group th {background:white!important;text-transform:none!important;letter-spacing:0!important;color:#555!important}
@media(max-width:1100px) {
 .nc .tile {padding:12px}.nc table.grid {font-size:12px}
 .nc table.grid td,.nc table.grid th {padding:8px 6px}
}
@media(max-width:850px) {
 .nc .split {grid-template-columns:minmax(0,1fr)}
 .nc .tiles {grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:12px}
 .nc .brand {font-size:22px}.nc .meta {gap:6px}.nc .tile span {font-size:11px}
 .nc .well {max-height:68vh}
 .nc .grid.compact {font-size:11px}
 .nc .grid.compact td,.nc .grid.compact th {padding:8px 4px;font-size:11px}
 .nc .compact .extra,.nc .compact .group,.nc .compact .atm-tag {display:none}
 .nc .compact .ce-ltp {color:var(--ce)}.nc .compact .pe-ltp {color:var(--pe)}
}
"""
APP_CSS = """
[data-testid="stMainBlockContainer"] {padding-top:3.8rem;padding-bottom:2rem;max-width:1720px}
section[data-testid="stSidebar"] {border-right:1px solid #e2e9ee}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding-top:1.1rem}
[data-testid="stSidebar"] label p {font-weight:550;font-size:13px;color:#384f61}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:.88rem}
[data-testid="stMain"] [data-testid="stTabs"] button p {font-size:14px;font-weight:600}
@media(min-width:900px){[data-testid="stMainBlockContainer"] {padding-left:3.2vw;padding-right:3.2vw}}
@media(max-width:700px){[data-testid="stMainBlockContainer"] {padding:3.9rem .8rem 1rem}}
"""


def fmt(x, digits=0, signed=False):
    if x is None:
        return "—"
    return format(x, ("+" if signed and x != 0 else "") + ",." + str(digits) + "f")


def strike(k):
    return fmt(k, 0 if k % 1 == 0 else 2)


def amount(x):
    if x is None:
        return "—"
    if abs(x) >= 10000000:
        return fmt(x / 10000000, 2) + " Cr"
    if abs(x) >= 100000:
        return fmt(x / 100000, 2) + " L"
    return fmt(x)


def wrap(html):
    return '<div class="nc">' + html + "</div>"


def header(frame, atm, file_mode, error=False):
    demo_mode = frame.origin == "demo"
    label = "Sample data" if demo_mode else "Imported data" if file_mode else "Upstox API"
    if error:
        label = "Stale · last good response"
    tag = "err" if error else "demo" if demo_mode else ""
    clock_text = {
        "simulated": "Simulated",
        "received": "Received",
        "manual": "Entered",
        "source": "Source",
        "snapshot": "Snapshot",
    }[frame.clock_kind]
    time_str = label_date(frame.stamp) + " · " + frame.stamp.strftime("%H:%M:%S") + " IST"
    count, ce, pe = paired_totals(frame.rows)
    ratio_text = fmt(ratio(pe, ce), 3)
    premium = None if None in (atm.ce.ltp, atm.pe.ltp) else atm.ce.ltp + atm.pe.ltp
    atm_detail = f"CE {fmt(atm.ce.ltp, 2)}  ·  PE {fmt(atm.pe.ltp, 2)}"
    cards = [
        ("NIFTY 50 spot", fmt(frame.spot, 2), "Expiry  " + label_date(frame.expiry)),
        ("ATM strike", strike(atm.strike), f"Spot − strike   {fmt(frame.spot - atm.strike, 2, True)}"),
        ("ATM straddle", ("₹" if premium is not None else "") + fmt(premium, 2), atm_detail),
        ("OI put / call · PCR", ratio_text, f"{count} of {len(frame.rows)} strikes paired"),
    ]
    tiles = "".join(
        f"<div class='tile'><small>{a}</small><strong>{b}</strong><span>{c}</span></div>"
        for a, b, c in cards
    )
    return wrap(f"""
    <div class="top"><div class="brand"><div class="symbol"><i></i><i></i><i></i></div>NIFTY Flow</div>
    <div class="meta"><span class="flag {tag}">{label.upper()}</span>{clock_text} {time_str}</div></div>
    <div class="tiles">{tiles}</div>""")


def table(head, rows, style=""):
    return (
        f'<div class="well"><table class="grid {style}"><thead>'
        + head
        + "</thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def tint(x, classic=False, kind="change", high=False):
    if x is None:
        return ""
    if high and classic:
        return "background:#006400;color:#fff"
    if not x:
        return ""
    if classic:
        if kind == "d":
            return ("background:#f00" if x > 0 else "background:#006400") + ";color:white"
        if kind in ("ce", "pe"):
            return (
                "background:#006400" if (x > 0) == (kind == "ce") else "background:#8b0000"
            ) + ";color:white"
        power = int(min(abs(x) / 50, 1) * 255)
        bg = f"0,{power},0" if x > 0 else f"{power},0,0"
        return f"background:rgb({bg});color:" + ("black" if power > 150 else "white")
    v = -x if kind == "d" else x
    rgb, ink = ("0,142,104", "#00614e") if v > 0 else ("209,51,96", "#a32e50")
    strength = (
        0.07 + min(1, abs(v) / (100 if kind == "d" else 50)) * 0.13 if kind in ("d", "change") else 0.07
    )
    return f"background:rgba({rgb},{strength:.3f});color:{ink}"


def cell(text, cls="", style="", title=""):
    return f'<td class="{cls}" style="{style}" title="{escape(title, quote=True)}">{text}</td>'


def chain(frame, old, rows, atm, classic, radius):
    best = {s: peak(rows, s, classic) for s in ("ce", "pe")}
    maxval = {s: max((getattr(r, s).oi or 0 for r in rows), default=0) for s in ("ce", "pe")}
    details = []
    for side, label, cls in (("ce", "Call", "call"), ("pe", "Put", "put")):
        top = best[side]
        value = f"{strike(top.strike)} · {amount(getattr(top, side).oi)}" if top else "—"
        details.append(f'<span class="pill {cls}">{label} peak &nbsp;{value}</span>')
    suffix = f"±{radius:,} pts" if radius else "All strikes"
    bar = (
        f'<div class="hline"><div class="pair">{"".join(details)}</div>'
        f"<div><b>{len(rows)} strikes</b> &nbsp;·&nbsp; {suffix}</div></div>"
    )
    head = """<tr class="group"><th colspan="5" class="ce">Calls · CE</th>
    <th class="mid"></th><th colspan="5" class="pe">Puts · PE</th><th></th></tr>"""
    labels = {"iv": "IV", "oi": "OI", "pct": "OI Δ%", "ltp": "LTP", "step": "Δ OI"}
    ce_keys = ["iv", "oi", "pct", "ltp", "step"] if classic else ["iv", "oi", "pct", "step", "ltp"]
    pe_keys = list(reversed(ce_keys))

    def heads(keys, side):
        desc = {
            "step": "Current OI minus previous snapshot",
            "pct": "OI change from source baseline (%)",
        }

        def th(k):
            cls = "extra" if k in ("iv", "pct", "step") else side + "-" + k
            label = side.upper() + " LTP" if k == "ltp" else labels[k]
            return f'<th class="{cls}" title="{desc.get(k, "")}">{label}</th>'

        return "".join(map(th, keys))

    head += (
        "<tr>"
        + heads(ce_keys, "ce")
        + '<th class="mid">Strike</th>'
        + heads(pe_keys, "pe")
        + '<th title="100 × (CE OI − PE OI) / (CE OI + PE OI)">D%</th></tr>'
    )
    lookup = previous_rows(frame, old)
    lines = []
    for row in rows:

        def segment(side, keys, row=row):
            leg = getattr(row, side)
            change = delta(row, lookup.get(row.strike), side)
            cells = []
            for key in keys:
                val = change if key == "step" else getattr(leg, key)
                if key == "step" and classic and val is None and leg.oi is not None:
                    val = 0
                style, cls = "", ""
                if key in ("iv", "pct", "step"):
                    cls = "extra"
                if key == "oi":
                    high = row == best[side]
                    if classic:
                        style = tint(val, True, high=high) if high else ""
                    elif val and maxval[side]:
                        x = 100 * val / maxval[side]
                        color, direction, ink = (
                            ("#c7eee4", "left", "var(--ce)")
                            if side == "ce"
                            else ("#ffdadc", "right", "var(--pe)")
                        )
                        style = f"background:linear-gradient(to {direction},{color} {x:.2f}%,transparent {x:.2f}%)"
                        if high:
                            style += ";color:" + ink
                            cls = "peak"
                if key == "pct":
                    style = tint(val, classic)
                if key == "step":
                    style = tint(val, classic, side)
                if key == "ltp":
                    cls = side + "-ltp bold"
                digits = 2 if key in ("ltp", "iv", "pct") else (2 if val is not None and val % 1 else 0)
                cells.append(
                    cell(
                        fmt(val, digits, key in ("pct", "step")),
                        cls,
                        style,
                        f"{strike(row.strike)} {side.upper()} · {labels[key]}",
                    )
                )
            return "".join(cells)

        cls = ("classic-atm" if classic else "atm") if row == atm else ""
        tag = '<span class="atm-tag">ATM</span>' if row == atm and not classic else ""
        spread = d_percent(row)
        if classic and row.ce.oi == row.pe.oi == 0:
            spread = 0
        lines.append(
            f'<tr class="{cls}">'
            + segment("ce", ce_keys)
            + cell(strike(row.strike) + tag, "mid")
            + segment("pe", pe_keys)
            + cell(fmt(spread, 2, True), "bold", tint(spread, classic, "d"))
            + "</tr>"
        )
    if classic:
        note = "Classic peaks skip multiples of 500. Positive CE Δ OI is green. Positive PE Δ OI is red. The first reading shows zero."
    else:
        note = "Gold marks ATM. Bars compare OI within each side. OI Δ% uses the source baseline. Δ OI compares snapshots."
    note += " D% is positive when call OI exceeds put OI."
    if lookup:
        note += f" &nbsp; Previous snapshot · {old.stamp.strftime('%H:%M:%S')} IST."
    else:
        note += " No earlier snapshot."
    return wrap(
        bar + table(head, lines, "classic" if classic else "compact") + f'<div class="note">{note}</div>'
    )


def profile(rows, atm):
    scale = max((leg.oi or 0 for row in rows for leg in (row.ce, row.pe)), default=0) or 1
    total, calls, puts = paired_totals(rows)

    def bar(x, side):
        width = 100 * (x or 0) / scale
        position = "margin-left:auto;" if side == "ce" else ""
        return (
            f'<td class="bar"><div class="profile"><i style="{position}background:var(--{side});'
            f'width:{width:.2f}%"></i></div></td>'
        )

    def oi(x):
        return cell(fmt(x, 2 if x and x % 1 else 0))

    lines = []
    for row in rows:
        style = "atm" if row == atm else ""
        lines.append(
            f'<tr class="{style}">'
            + oi(row.ce.oi)
            + bar(row.ce.oi, "ce")
            + cell(strike(row.strike), "mid")
            + bar(row.pe.oi, "pe")
            + oi(row.pe.oi)
            + cell(fmt(ratio(row.pe.oi, row.ce.oi), 3))
            + "</tr>"
        )
    head = """<tr><th colspan="2" class="ce" style="text-align:left">Call OI</th>
            <th class="mid">Strike</th><th colspan="2" class="pe">Put OI</th><th>Put / Call</th></tr>"""
    return wrap(
        f"""<div class="hline"><div class="pair">
        <span class="pill call">Call OI &nbsp;{amount(calls) if total else "—"}</span>
        <span class="pill put">Put OI &nbsp;{amount(puts) if total else "—"}</span></div>
        <div>Window PCR &nbsp;<b>{fmt(ratio(puts, calls), 3)}</b> &nbsp;·&nbsp; {total} paired strikes</div></div>"""
        + table(head, lines)
        + '<div class="note">Both sides use the same scale. Totals use visible strikes with both OI values. The summary above uses the full file or response.</div>'
    )


def book(rows, atm):
    head = """<tr class="group"><th class="ce" colspan="4">Calls · CE</th><th></th>
        <th class="pe" colspan="4">Puts · PE</th></tr>
        <tr><th>Volume</th><th>Bid</th><th>Ask</th><th>Spread</th><th class="mid">Strike</th>
        <th>Spread</th><th>Bid</th><th>Ask</th><th>Volume</th></tr>"""

    def spread(leg):
        if not leg.bid or not leg.ask or leg.bid > leg.ask:
            return None
        return leg.ask - leg.bid

    result = []
    for row in rows:
        ce, pe = row.ce, row.pe
        style = "atm" if row == atm else ""
        result.append(
            f'<tr class="{style}">'
            + cell(fmt(ce.volume))
            + cell(fmt(ce.bid, 2))
            + cell(fmt(ce.ask, 2))
            + cell(fmt(spread(ce), 2), "bold")
            + cell(strike(row.strike), "mid")
            + cell(fmt(spread(pe), 2), "bold")
            + cell(fmt(pe.bid, 2))
            + cell(fmt(pe.ask, 2))
            + cell(fmt(pe.volume))
            + "</tr>"
        )
    return wrap(
        table(head, result)
        + '<div class="note">Spread = ask − bid. Missing, crossed or zero quotes have no displayed spread. Volume is cumulative as supplied.</div>'
    )


def watch(frame, targets):
    def panel(side, target):
        title = "Calls" if side == "ce" else "Puts"
        cls = "call" if side == "ce" else "put"
        head = "<tr><th>Strike</th><th>LTP</th><th>Gap ₹</th><th>Bid</th><th>Ask</th><th>OI</th></tr>"
        result = []
        for row in nearest(frame.rows, side, target):
            leg = getattr(row, side)
            result.append(
                "<tr>"
                + cell(strike(row.strike), "mid")
                + cell(fmt(leg.ltp, 2), "bold")
                + cell(fmt(leg.ltp - target, 2, True))
                + cell(fmt(leg.bid, 2))
                + cell(fmt(leg.ask, 2))
                + cell(amount(leg.oi))
                + "</tr>"
            )
        body = table(head, result) if result else "No positive last prices."
        return f'<div><div class="watch {cls}">{title} &nbsp; <span>Near ₹{fmt(target, 2)}</span></div>{body}</div>'

    return wrap(
        '<div class="split">' + panel("ce", targets[0]) + panel("pe", targets[1]) + "</div>"
        '<div class="note">Five nearest positive premiums per side from the full snapshot. Gap = last price − reference. This is a quote comparison only. It does not confirm a candle close or place orders.</div>'
    )


def html_report(panels, title, status):
    nav = "".join(f'<a href="#s{i}">{name}</a>' for i, (name, _) in enumerate(panels))
    blocks = "".join(
        f'<section id="s{i}"><h2>{name}</h2>{body}</section>' for i, (name, body) in enumerate(panels)
    )
    return (
        """<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
    <title>NIFTY Option Chain · Offline snapshot</title><style>"""
        + CSS
        + """
    html {scroll-behavior:smooth}body{background:#f4f7fa;margin:0;color:#143148;
    font:14px/1.4 'Segoe UI',Arial,sans-serif}
    main{max-width:1280px;margin:0 auto;padding:28px 3vw}
    nav{display:flex;gap:20px;flex-wrap:wrap;margin:22px 0 8px;padding:12px 0;border-block:1px solid #d9e3ec}
    nav a{font-weight:600;color:#005f58;text-decoration:none} nav a:hover{text-decoration:underline}
    section{padding:14px 0;scroll-margin-top:12px}h2{font-size:18px;letter-spacing:-.3px;margin:0 0 12px}
    footer,.status{font-size:12px;color:#4b6274;margin-top:12px}
    .nc .well{max-height:none}
    @media print{@page{size:A4 landscape;margin:10mm}body{background:white}
    main{padding:0}nav{display:none}.nc .well{overflow:visible}
    .nc table.grid{font-size:10px}.nc table.grid th,.nc table.grid td{padding:4px}
    .nc table.grid thead{position:static}section+section{break-before:page}
    *{print-color-adjust:exact;-webkit-print-color-adjust:exact}tr{break-inside:avoid}}
    </style></head><body><main>"""
        + title
        + '<div class="status">Offline snapshot · '
        + escape(status)
        + "</div><nav>"
        + nav
        + "</nav>"
        + blocks
        + "<footer>Fixed snapshot · No live updates or order execution. OI and volume use source units. L = lakh, Cr = crore. Prices in INR.</footer></main></body></html>"
    ).encode("utf-8")


# 4. Streamlit controls. Changes to layout never create phantom OI updates.
def setting(name, default=""):
    value = os.getenv(name)
    if value is None:
        try:
            value = st.secrets.get(name, default)
        except (FileNotFoundError, KeyError):
            value = default
    return str(value).strip()


def live_multiplier():
    value = setting("LIVE_MULTIPLIER", "1")
    return (
        int(value)
        if value.isascii() and value.isdigit() and len(value) <= 6 and 1 <= int(value) <= 100000
        else None
    )


def access_token():
    return setting("UPSTOX_ACCESS_TOKEN")


def restore_baseline(blob):
    return replace(read_flat(csv_grid(blob))[0], origin="broker")


def flow_panel(data, archive=False):
    title = f"NIFTY_{data['day']}_{data['expiry']}"
    st.iframe(flow.render(data), height="content", alt="NIFTY call and put flow history")
    with st.container(horizontal=True):
        st.download_button(
            "History CSV",
            flow.history_csv(data),
            title + "_flow.csv",
            "text/csv",
            icon=":material/download:",
            on_click="ignore",
        )
        st.download_button(
            "Interactive snapshot",
            flow.render(data, False).encode(),
            title + "_flow.html",
            "text/html",
            icon=":material/monitoring:",
            on_click="ignore",
        )
        st.download_button(
            "History JSON",
            flow.payload_json(data).encode(),
            title + "_flow.json",
            "application/json",
            icon=":material/save_alt:",
            on_click="ignore",
        )
    if not archive:
        st.caption(
            "Flow covers the whole loaded expiry. The strike window changes only the detail tables."
        )


def live_points(frame, feed, store):
    # Store a point only on a successful new receipt and once per Streamlit script cycle.
    if frame.stamp == feed.get("logged"):
        return feed["points"], feed["history_note"]
    note = ""
    points = []
    if in_window(frame.stamp):
        try:
            points, added = store.append(frame, lambda f: csv_bytes([f]), restore_baseline)
            note = (
                "Recorded in PostgreSQL."
                if store.url
                else "Recorded on this server. Cloud files can be reset."
            )
            if not added:
                note += " Readings less than 10 seconds apart share one chart point."
        except Exception:  # noqa: BLE001 - keep storage credentials out of UI and logs
            note = "History storage failed. This session is in memory. Download History JSON before closing."
    else:
        note = "Outside the automatic capture window. This reading is excluded from saved history."
        try:
            points = store.read(frame.stamp.date(), frame.expiry)
        except Exception:  # noqa: BLE001 - keep storage credentials out of UI and logs
            note += " History storage is unavailable."
    if not points:
        points = feed.get("points", [])[:]
        prev = feed.get("previous")
        if not points or points[-1]["time"] < frame.stamp.strftime("%H:%M:%S"):
            points.append(flow.snapshot(frame, prev if points else None))
    feed.update(logged=frame.stamp, points=points, history_note=note)
    return points, note


def metadata_controls():
    price = st.number_input("Underlying spot", min_value=0.01, value=None, format="%.2f")
    day = st.date_input("Expiry date", value=None)
    stamp = st.text_input("Snapshot time (IST)", placeholder="YYYY-MM-DD HH:MM:SS")
    if price is None or not day or not stamp.strip():
        st.stop()
    return day, parse_time(stamp), price


def upload_controls(pasting):
    if pasting:
        text = st.text_area(
            "Original table rows",
            height=180,
            max_chars=500000,
            placeholder="Paste data rows without headers",
        )
        day, stamp, price = metadata_controls()
        if not text.strip():
            st.stop()
        return timeline(read_paste(text, day, stamp, price))
    files = st.file_uploader(
        "NIFTY data",
        type=["csv", "json"],
        accept_multiple_files=True,
        help="One or more flat CSV or records JSON snapshots, or one wide calls/puts CSV. Max 10 MB total.",
    )
    if not files:
        st.stop()
    if sum(f.size for f in files) > MAX_UPLOAD:
        raise ValueError("Files exceed 10 MB in total.")
    frames = []
    for f in files:
        blob = f.getvalue()
        if f.name.lower().endswith(".json"):
            frames.extend(read_nse(blob))
        else:
            grid = csv_grid(blob)
            if not grid:
                raise ValueError("Empty CSV.")
            if is_wide(grid):
                if len(files) > 1:
                    raise ValueError(
                        "Load one wide CSV at a time. Export flat CSVs to compare them together."
                    )
                st.caption("Enter spot, expiry and time from the same snapshot.")
                frames.extend(read_wide(grid, *metadata_controls()))
            else:
                frames.extend(read_flat(grid))
    return timeline(frames)


def streamlit_main():
    st.set_page_config(page_title="NIFTY Flow", page_icon=":material/candlestick_chart:", layout="wide")
    st.html("<style>" + CSS + APP_CSS + "</style>")
    state = st.session_state
    hint = st.empty()
    store = History(setting("DATABASE_URL"))
    archived = None
    with st.sidebar:
        st.html(wrap('<div class="tiny">Workspace &nbsp; / &nbsp; NIFTY 50</div>'))
        source = st.selectbox(
            "Data source",
            [
                "Sample replay",
                "Import CSV / JSON",
                "Paste original table",
                "Upstox API",
                "Saved sessions",
            ],
        )
        live = source == "Upstox API"
        pasting = source.startswith("Paste")
        imported = source.startswith("Import") or pasting
        if state.get("last_source") != source:
            state.pop("feed", None)
            state.pop("expiry_list", None)
            state["last_source"] = source
        token, frames = None, None
        auto, seconds, manual = False, 30, False
        if source == "Saved sessions":
            if not access_token():
                hint.info(
                    "Saved sessions are available on a configured broker deployment. To review a downloaded history, open the standalone dashboard and select Load history."
                )
                st.stop()
            try:
                choices = store.dates()
            except Exception:  # noqa: BLE001 - keep storage credentials out of UI and logs
                st.error("Saved sessions could not be read. Check the history database settings.")
                st.stop()
            if not choices:
                hint.info(
                    "There are no recorded broker snapshots yet. Capture a reading in the trading window."
                )
                st.stop()
            day_str, expiry_str = st.selectbox(
                "Session and expiry", choices, format_func=lambda v: v[0] + " / " + v[1]
            )
            try:
                archived = store.read(day_str, expiry_str)
            except Exception:  # noqa: BLE001 - keep storage credentials out of UI and logs
                st.error("Could not read this session.")
                st.stop()
        elif live:
            token = access_token()
            if not token:
                hint.info(
                    "Upstox is not configured. Choose Sample replay or Import CSV / JSON in the sidebar to continue without a broker."
                )
                st.info(
                    "Upstox needs a local access token. Set UPSTOX_ACCESS_TOKEN in your environment or .streamlit/secrets.toml, then restart the app."
                )
                st.link_button(
                    "Upstox documentation",
                    "https://upstox.com/developer/api-documentation/get-pc-option-chain/",
                )
                st.stop()
            if st.button("Reload expiries") or state.get("contract_day") != now_ist().date():
                state.pop("expiry_list", None)
            try:
                if "expiry_list" not in state:
                    state["expiry_list"] = broker_expiries(token)
                    state["contract_day"] = now_ist().date()
                expiries = state["expiry_list"]
            except FeedError as exc:
                st.error(str(exc))
                st.stop()
        elif imported:
            try:
                if pasting:
                    hint.info(
                        "Paste only the 12-column body from the original dashboard into the sidebar, then enter the matching spot, expiry and date with time in IST. Use the original column order. Δ OI needs two snapshots."
                    )
                else:
                    hint.info(
                        "Use the sidebar to load NIFTY snapshots. Try examples/replay.csv, or open a wide calls/puts CSV and supply its spot, expiry and IST timestamp."
                    )
                series = upload_controls(pasting)
                hint.empty()
                expiries = list(series)
            except (
                UnicodeError,
                json.JSONDecodeError,
                csv.Error,
                KeyError,
                IndexError,
                TypeError,
                AttributeError,
                RecursionError,
                OverflowError,
            ):
                st.error(
                    "Could not read this file. Check the example headers, JSON keys and UTF-8 encoding."
                )
                st.stop()
            except ValueError as exc:
                st.error(str(exc))
                st.stop()
        else:
            expiries = DEMO_EXPIRIES
        if archived is not None:
            with hint.container():
                flow_panel(
                    flow.pack(archived, day_str, expiry_str, "Saved broker session", live_multiplier()),
                    True,
                )
            st.stop()
        expiry = st.selectbox("Expiry date", expiries, format_func=label_date)
        if live:
            auto = st.toggle("Auto refresh", True)
            seconds = st.slider("Refresh interval (seconds)", 30, 120, 30, disabled=not auto)
            st.caption(
                "Weekdays 09:15–15:30 IST. Manual refresh works outside this window. Holidays are not detected."
            )
            manual = st.button("Refresh now", icon=":material/refresh:", width="stretch")
            if "feed" not in state:
                state["feed"] = {}
        else:
            frames = series[expiry] if imported else [demo(expiry, i) for i in range(len(DEMO_SPOTS))]
            if len(frames) > 1:
                default = len(frames) - 1
                step = st.select_slider(
                    "Snapshot · IST",
                    options=list(range(len(frames))),
                    value=default,
                    format_func=lambda i: frames[i].stamp.strftime(
                        "%d %b %H:%M:%S" if imported else "%H:%M:%S"
                    ),
                )
            else:
                step = 0
        multiplier = live_multiplier() if live else 1
        if imported and frames[step].origin != "demo":
            units = st.selectbox(
                "Volume and OI units", ["Choose source units", "Individual units", "Contracts"]
            )
            if units == "Contracts":
                multiplier = st.number_input(
                    "Units per contract",
                    min_value=1,
                    max_value=100000,
                    value=None,
                    help="Use the actual lot size for this expiry. Order book quantities are never multiplied.",
                )
            elif units == "Choose source units":
                multiplier = None
        radius = st.selectbox(
            "Strike window",
            WINDOWS,
            index=WINDOWS.index(DEFAULT_RANGE),
            format_func=lambda v: f"Spot ± {v:,} pts" if v else "All strikes",
        )
        style = st.segmented_control(
            "Table style", ["Enhanced", "Classic"], default="Enhanced", required=True, width="stretch"
        )
        with st.expander("Premium references", icon=":material/tune:"):
            call = st.number_input(
                "Call reference (₹)", min_value=0.05, value=DEFAULT_CE, step=1.0, format="%.2f"
            )
            put = st.number_input(
                "Put reference (₹)", min_value=0.05, value=DEFAULT_PE, step=1.0, format="%.2f"
            )
        if not live and not imported:
            st.caption("Sample data is fictional. Move the snapshot slider to compare OI across time.")

    @st.fragment(run_every=seconds if auto and live else None)
    def display():
        error = None
        if live:
            if state.get("contract_day") != now_ist().date():
                st.rerun()
            # Consume a manual refresh once, even if this fragment runs repeatedly.
            force = state.pop("request_now", False)
            frame, previous, error = refresh_feed(state["feed"], token, expiry, auto, seconds, force)
            if error:
                st.error(
                    error
                    + (
                        " Retry scheduled with backoff during the capture window."
                        if auto and state["feed"].get("retry")
                        else " Polling paused. Use Refresh now to retry."
                    )
                )
            if frame is None:
                return
        else:
            frame = frames[step]
            previous = frames[step - 1] if step else None
        try:
            rows, atm = scope(frame, radius)
        except ValueError as exc:
            st.warning(str(exc))
            return
        title = header(frame, atm, imported, bool(error))
        st.html(title)
        if live:
            status = (
                "Last successful snapshot. Refresh failed."
                if error
                else "Broker receipt time only. Exchange quote age is unknown."
            )
            if not error and auto and not in_window(now_ist()):
                status += " Auto refresh is outside its time window."
            if not error and (now_ist() - frame.stamp).total_seconds() > 2 * seconds + 10:
                status += " The displayed response is older than two refresh intervals."
            st.caption(status)
        elif frame.origin == "demo":
            status = "Fictional sample prices and open interest."
        else:
            status = "Imported data. Check the timestamp and source units."
            st.caption(status)
        if live:
            if frame.notice:
                st.warning(frame.notice)
            points, storage_note = live_points(frame, state["feed"], store)
            label = "Upstox receipt" if in_window(frame.stamp) else "Outside capture hours"
        else:
            points = flow.replay(frames[: step + 1])
            storage_note = ""
            label = "Fictional replay" if frame.origin == "demo" else "Imported snapshot"
        packed = flow.pack(points, frame.stamp.date(), expiry, label, multiplier, bool(error))
        panels = [
            ("Option chain", chain(frame, previous, rows, atm, style == "Classic", radius)),
            ("OI profile", profile(rows, atm)),
            ("Volume & spreads", book(rows, atm)),
            ("Premium finder", watch(frame, (call, put))),
        ]
        tabs = st.tabs(["CE vs PE"] + [p[0] for p in panels])
        with tabs[0]:
            if storage_note:
                st.caption(storage_note)
            if not multiplier:
                st.warning(
                    "Check LIVE_MULTIPLIER in server settings."
                    if live
                    else "Select the volume and OI units in the sidebar to show rupee estimates."
                )
            flow_panel(packed)
        for tab, (_, body) in zip(tabs[1:], panels):
            with tab:
                st.html(body)
        tag = "SAMPLE" if frame.origin == "demo" else "STALE" if error else "NIFTY"
        fname = f"{tag}_{frame.expiry}_{frame.stamp:%Y%m%d_%H%M%S}"
        report = html_report(panels, title, status)
        pair = ([previous] if previous_rows(frame, previous) else []) + [frame]
        with st.container(horizontal=True):
            st.download_button(
                "Full chain CSV",
                csv_bytes([frame]),
                fname + ".csv",
                "text/csv",
                on_click="ignore",
                icon=":material/download:",
            )
            if len(pair) > 1:
                st.download_button(
                    "Compare two snapshots",
                    csv_bytes(pair),
                    fname + "_pair.csv",
                    "text/csv",
                    on_click="ignore",
                    icon=":material/compare_arrows:",
                )
            st.download_button(
                "Chain report",
                report,
                fname + ".html",
                "text/html",
                on_click="ignore",
                icon=":material/description:",
            )
        with st.expander("How to read the numbers"):
            st.markdown("""
- **IV** is the provider's implied volatility. **LTP** is the last traded premium in rupees.
- **OI** is open interest in source units. **OI Δ%** uses the provider's reference OI. **Δ OI** uses consecutive snapshots of the same expiry, strike and calendar day.
- **D%** = 100 × (call OI − put OI) / (call OI + put OI). Red indicates more call OI, green more put OI.
- **PCR** is summed put OI divided by summed call OI. Only strikes with both OI values count. **ATM straddle** adds call and put LTP at the strike nearest spot.
- **L** means lakh and **Cr** means crore. A dash means unavailable. The enhanced table hides IV and change columns on narrow screens. Classic can scroll sideways.
- Full CSV keeps all strikes at one time. Download two snapshots to recover Δ OI on reimport. The report preserves the selected window and filters.
- All views are read-only. Premium proximity and OI colours are descriptive and do not confirm any trading signal.
""")

    if manual:
        state["request_now"] = True
    display()


if __name__ == "__main__":
    streamlit_main()
