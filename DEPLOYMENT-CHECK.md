# NIFTY Flow deployment check

**28 December 2026** · [Site checked](https://6zeuayrvmnpjdviyfqyexy.streamlit.app/) · [GitHub project checked](https://github.com/Blend-N-Swim/NSE)

## Main finding

The public page loads and the sample chart works. Its default is a fictional replay. At inspection the only remote market-data choice required Upstox, and the app reported that it was not configured. There was no automatic NSE website connection. That explains why the deployed app could show plausible prices and a CE leader without following the market.

I made no deployment, credential, or repository changes. The new code is supplied separately for review.

## Existing app

| Priority | Finding | Consequence |
| --- | --- | --- |
| Critical | The live data adapter in NiftyChain.py and the separate recorder depend on Upstox. | Neither provides live NSE website quotes in the stated setup. |
| High | Saved sessions checks for a token, and the storage class only accepts broker readings. | Imported NSE history cannot be resumed from that screen. |
| High | The old importer rejects a batch containing more than one standard wide CSV. | A single wide CSV cannot produce incremental turnover or OI changes. Multi-snapshot flat CSV and records JSON are different formats. |
| High | Book order counts in the demo are invented. The ordinary wide CSV supplies bid and ask sizes. | A displayed quantity cannot tell you the number of individual buyers or sellers. |
| Medium | The hosted URL was accessible without signing in. | Avoid placing real source files in a public repository. Run locally if you need to keep files on your computer. |
| Medium | All ten files found at the GitHub root matched the corresponding original bundle files. The examples, tests, docs, .streamlit and .github directories were absent. | The core script starts. The sample file mentioned on screen, repository test suite and static viewer are absent from that checkout. |

## What was checked on the URL

- Observed sample banner, 61 readings from 10:12 to 10:42 IST, 81 paired strikes and expiry 29 December 2026. Spot 25,475.59 and ATM 25,500 were simulated. The straddle was ₹74.65 + ₹99.05 = ₹173.70.
- Selected Tick, 1m, 3m and 5m. The 5-minute view correctly marked the last 120 seconds as partial. Selected Added, Released and Net OI value. Stepped backward and returned to Latest.
- At 10:39 the demo showed higher CE turnover while spot moved down 15.87 points. At 10:42 CE still led while spot moved up 15.81 points. This illustrates why the leading side alone cannot resolve market direction.
- Opened the source, saved-session and import screens. Tested CSV ingestion in the replacement locally. No personal data or broker credentials were sent to the public site.

## Independent arithmetic check

I recalculated estimated turnover from the corresponding sample CSV across 81 strikes and 60 changes between 61 snapshots. The calculation uses the change in cumulative volume at each strike times its latest premium. The sample multiplier is one. Values below are fictional.

| Ending at 10:42 IST | CE | PE | Combined |
| --- | ---: | ---: | ---: |
| Latest three minutes | ₹4,67,67,323.45 | ₹2,62,22,027.30 | ₹7,29,89,350.75 |
| Since first reading | ₹42,01,00,641.75 | ₹31,53,11,915.65 | ₹73,54,12,557.40 |

The published ₹73.54 Cr running total and ₹7.30 Cr three-minute total agree after rounding. The ₹2.05 Cr difference uses full precision before rounding. Subtracting rounded headline values can differ by ₹0.01 Cr. The chart values are estimates, with no trade-by-trade execution information.

## Separate NSE-only replacement

- Starts with an empty NSE upload screen. Fictional replay must be selected explicitly.
- Accepts several wide CSVs, individual additions and records JSON. Separates days, expiries and time conventions. Deduplicates matching readings and rejects conflicting timestamps.
- Keeps working data in the current session. Save and re-upload a .csv.gz archive to resume after reloading. Existing archives are isolated by session rather than shared in a global public database.
- Rechecked the original 32 tests on the prior project. The new edition has 29 tests covering arithmetic, import formats, missing data, duplicate handling, isolation, archive restoration and the optional local folder reader.
- In local browser checks, two manual CSV files accepted separate spot prices and times, a test multiplier survived a save and reload, duplicate upload kept the same count, and four labelled snapshots reopened with their original ₹21.91 Cr total. Verified all five data tabs and a 390-pixel mobile viewport. The local folder picked up a second supplied CSV after about 30 seconds without a button press.

## Remaining limits

The replacement has been tested with synthetic fixtures. It has not been compared with a current live exchange session or a personally supplied NSE export. The Windows launcher was written for Windows and the app was tested in a Linux environment. Only a new file can provide new market values. There is no scraping, login automation, or automatic exchange connection.

NSE provides a [CSV download](https://www.nseindia.com/option-chain). Its [terms of use](https://www.nseindia.com/static/nse-terms-of-use) restrict systematic and automated website collection. Direct exchange [market-data products](https://www.nseindia.com/market-data/real-time-data-subscription) are a separate option for an authorized unattended feed.

