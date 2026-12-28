"""Rebuild the sample snapshots and preview with fictional data."""

import csv
import json
from pathlib import Path

import NiftyChain as n

PATH = Path(__file__).resolve().parent / "examples"


def record(leg):
    return {
        "underlying": "NIFTY",
        "openInterest": leg.oi,
        "pchangeinOpenInterest": leg.pct,
        "impliedVolatility": leg.iv,
        "lastPrice": leg.ltp,
        "totalTradedVolume": leg.volume,
        "bidprice": leg.bid,
        "askPrice": leg.ask,
        "bidQty": leg.bid_qty,
        "askQty": leg.ask_qty,
        "totalBuyQuantity": leg.buy_qty,
        "totalSellQuantity": leg.sell_qty,
    }


def records(f, rows):
    return {
        "example": "Synthetic NIFTY records. No actual market data.",
        "records": {
            "timestamp": n.label_date(f.stamp) + " " + f.stamp.strftime("%H:%M:%S"),
            "underlyingValue": f.spot,
            "expiryDates": [n.label_date(f.expiry)],
            "data": [
                {
                    "strikePrice": r.strike,
                    "expiryDate": n.label_date(f.expiry),
                    "CE": record(r.ce),
                    "PE": record(r.pe),
                }
                for r in rows
            ],
        },
    }


def main():
    PATH.mkdir(exist_ok=True)
    frames = [n.demo(expiry, i) for expiry in n.DEMO_EXPIRIES for i in range(len(n.DEMO_SPOTS))]
    (PATH / "replay.csv").write_bytes(n.csv_bytes(frames))
    import flow

    session = frames[: len(n.DEMO_SPOTS)]
    data = flow.pack(
        flow.replay(session), session[0].stamp.date(), session[0].expiry, "Fictional replay", 1
    )
    (PATH.parent / "docs").mkdir(exist_ok=True)
    (PATH.parent / "docs" / "index.html").write_text(flow.render(data, False), encoding="utf-8")
    (PATH / "history.json").write_text(flow.payload_json(data), encoding="utf-8")
    (PATH / "history.csv").write_bytes(flow.history_csv(data))
    f = frames[9]
    rows, _ = n.scope(f, n.DEFAULT_RANGE)
    data = records(f, rows)
    snapshots = [records(frame, n.scope(frame, n.DEFAULT_RANGE)[0]) for frame in session[:13]]
    (PATH / "sample_session.json").write_text(
        json.dumps(snapshots, separators=(",", ":")), encoding="utf-8"
    )
    (PATH / "sample_records.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    with (PATH / "sample_wide.csv").open("w", newline="", encoding="utf-8-sig") as fp:
        w = csv.writer(fp)
        w.writerow(["CALLS"] + [""] * 10 + ["PUTS"] + [""] * 9)
        w.writerow(
            [
                "OI",
                "Chng in OI",
                "Volume",
                "IV",
                "LTP",
                "Chng",
                "Bid Qty",
                "Bid",
                "Ask",
                "Ask Qty",
                "Strike",
                "Bid Qty",
                "Bid",
                "Ask",
                "Ask Qty",
                "Chng",
                "LTP",
                "IV",
                "Volume",
                "Chng in OI",
                "OI",
            ]
        )
        for row in rows:
            c, p = row.ce, row.pe
            dc, dp = (round(leg.oi - leg.oi / (1 + leg.pct / 100)) for leg in (c, p))
            w.writerow(
                [
                    f"{c.oi:,}",
                    dc,
                    c.volume,
                    c.iv,
                    c.ltp,
                    "-",
                    c.bid_qty,
                    c.bid,
                    c.ask,
                    c.ask_qty,
                    f"{row.strike:,}",
                    p.bid_qty,
                    p.bid,
                    p.ask,
                    p.ask_qty,
                    "-",
                    p.ltp,
                    p.iv,
                    p.volume,
                    dp,
                    f"{p.oi:,}",
                ]
            )
    pasted = []
    for r in rows:
        pasted.append(
            "\t".join(
                str(round(x, 6))
                for x in (
                    r.ce.iv,
                    r.ce.oi,
                    r.ce.pct,
                    r.ce.ltp,
                    0,
                    r.strike,
                    0,
                    r.pe.ltp,
                    r.pe.pct,
                    r.pe.oi,
                    r.pe.iv,
                    n.d_percent(r),
                )
            )
        )
    (PATH / "sample_paste.txt").write_text("\n".join(pasted), encoding="utf-8")


if __name__ == "__main__":
    main()
