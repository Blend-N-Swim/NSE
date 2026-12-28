"""Optional single-session collector. Run on a private host with the app's settings."""

from __future__ import annotations

import argparse
import sys
import time
from datetime import date, datetime

import NiftyChain as app
from history import History


def capture(expiry=None, interval=30):
    """Wait for today's capture window. Exit at close or on a persistent failure."""
    now = app.now_ist()
    day = now.date()
    if day.weekday() >= 5 or now.time() > app.POLL_END:
        print("Outside today's weekday session. Start again on a trading day.")
        return 0
    token = app.access_token()
    if not token:
        print("Configure UPSTOX_ACCESS_TOKEN on the recorder host.", file=sys.stderr)
        return 2
    store = History(app.setting("DATABASE_URL"))
    failures = 0
    confirmed = False
    print(f"Recording {day} IST with a {interval}s interval. Stop with Ctrl+C.", flush=True)
    while True:
        now = app.now_ist()
        if now.date() != day or now.time() > app.POLL_END:
            return 0
        if now.time() < app.POLL_START:
            opening = datetime.combine(day, app.POLL_START, tzinfo=app.IST)
            time.sleep(min(60, (opening - now).total_seconds()))
            continue
        start = time.monotonic()
        try:
            if not confirmed:
                choices = app.broker_expiries(token)
                if expiry is None:
                    expiry = choices[0]
                if expiry not in choices:
                    print("Choose a listed, current NIFTY expiry.", file=sys.stderr)
                    return 2
                confirmed = True
            frame = app.broker_frame(token, expiry)
            if frame.stamp.date() != day or not app.in_window(frame.stamp):
                return 0
        except app.FeedError as exc:
            failures += 1
            print(str(exc), file=sys.stderr, flush=True)
            if failures >= 4 or not app.retryable(str(exc)):
                return 1
            time.sleep(max(interval, 60) * 2 ** (failures - 1))
            continue
        failures = 0
        try:
            _, added = store.append(frame, lambda f: app.csv_bytes([f]), app.restore_baseline)
        except Exception:  # noqa: BLE001 - keep storage credentials out of UI and logs
            print("Storage unavailable. Check the database settings and restart.", file=sys.stderr)
            return 1
        status = "stored" if added else "already recorded"
        print(f"{frame.stamp:%H:%M:%S} IST   {expiry}   {status}   {frame.notice}", flush=True)
        time.sleep(max(1, interval - (time.monotonic() - start)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--expiry", type=date.fromisoformat, help="YYYY-MM-DD. Defaults to nearest listed expiry."
    )
    parser.add_argument("--interval", type=int, default=30, help="Seconds between polls, 30 to 120.")
    args = parser.parse_args()
    if not 30 <= args.interval <= 120:
        parser.error("Use an interval between 30 and 120 seconds.")
    try:
        return capture(args.expiry, args.interval)
    except KeyboardInterrupt:
        print("Stopped. Committed readings are retained.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
