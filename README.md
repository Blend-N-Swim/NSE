# NIFTY Flow · NSE files edition

Compare calls in green with puts in red. Open interest (OI), cumulative volume, latest premiums and available order-book quantities come from the NIFTY 50 snapshots you supply. The app requires no trading account or API key. The default screen waits for files. The clearly labelled **Sample replay** is fictional.

## Update the existing Streamlit app

1. Extract this ZIP. The **NiftyChain.py at the top level** contains the complete app, including chart and calculations. Replace the existing NiftyChain.py in the main branch of your GitHub repo. Keep the filename and the Streamlit entry point unchanged.
2. The existing requirements include Streamlit. For a clean dependency list, use the included requirements.txt. The old recorder, storage and provider scripts are unused by this entry point. Stop any separately scheduled collector from the older version.
3. After Streamlit finishes updating, confirm that **NSE snapshots** is the first data source and **Awaiting NSE files** appears. No secret configuration is required. For a new repository, NiftyChain.py, requirements.txt and LICENSE are enough to run. Python 3.12 was used in testing.
4. For a smoke test, add the first two files beginning with SAMPLE_NIFTY from examples. Press **Add to session**. The second reading produces the first turnover comparison. Add the other two, save the session, then reopen the saved file. With all four synthetic readings the estimated total should be ₹21.91 Cr.

The live application has not been changed by this review. The older GitHub project contains no automatic NSE website feed. A refreshed app screen alone does not supply a fresh market quote.

## Work with NSE files

- Use [NSE Option Chain](https://www.nseindia.com/option-chain) and select NIFTY and a single expiry. Use only files you are authorized to process. Capture the underlying spot, trading day and exchange time with the export. Avoid collecting credentials or session cookies.
- Select **NSE snapshots**, add CSV files for the same day and expiry, and fill in each file's IST time and spot. Times use 24-hour HH:MM or HH:MM:SS. Confirm the instrument and expiry and select **Add to session**. CSVs without a symbol cannot independently confirm which index you exported.
- You may also add NIFTY records-format JSON containing records.timestamp, records.underlyingValue, records.data and per-strike expiry information. Flat CSV exports of this app can be reloaded. Use one input convention consistently. CSV and JSON readings are separate series to avoid mixing clocks and units.
- Choose **Contracts** if both volume and OI are in contracts. Enter the actual lot size for that expiry. Use **Individual units** for quantities that have already been multiplied by the lot size. The app intentionally leaves money values blank before this choice. If OI and volume use different units, normalize the columns first.
- The first comparable reading sets a baseline. A later one measures changes. Add another file at any time. Unchanged duplicate readings are skipped. Inconsistent data for the same timestamp is rejected. Invalid batches leave existing data in place. The sample and real sessions are separate.
- The table's strike window does not change the chart. Only paired strikes in the full loaded expiry enter each metric. Use **Tick** to see each observation. Time bars end on clock boundaries. Each observation belongs to the bar containing its end time. Sparse samples can include activity from a longer span. Compare elapsed seconds and paired-strike coverage.
- **Save session** downloads a compressed .csv.gz file with the complete selected session and unit setting. Reopen it directly through the uploader, without extracting it. Save each session before reloading or closing the tab. On a hosted app, uploaded data is processed on the server. The app keeps its working history in the current Streamlit session without a shared archive. Use local mode for private files.
- **Interactive snapshot** saves an offline chart. **History CSV** contains observation-level summary values. **History JSON** opens in the offline chart viewer in docs/index.html. To resume adding data, use the .csv.gz session. The app accepts up to 24 MB per upload batch, 64 MB of unpacked archive data, 10,000 observations per series and 160,000 strike rows per workspace.

## Optional Windows folder refresh

With Python 3.12 installed, extract the ZIP to a writable directory, then run Start-Windows.bat. It creates a local Python environment and installs the pinned Streamlit dependency on first use. The server listens on 127.0.0.1. You can also run these commands manually from PowerShell in the extracted directory.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
New-Item -ItemType Directory -Force private_inbox
$env:NIFTY_LOCAL_INBOX = "1"
.\.venv\Scripts\python.exe -m streamlit run NiftyChain.py --server.address=127.0.0.1
```

The optional monitor checks **private_inbox** beside the entry point every 30 seconds while the local app is open in NSE snapshots mode. Place completed records JSON files, flat snapshots or labelled wide chain CSVs there. For a wide CSV, rename the file using this pattern.

```text
NIFTY_YYYY-MM-DD_HHMMSS_YYYY-MM-DD_SPOT.csv
NIFTY_2026-12-28_101500_2026-12-29_25305.70.csv
```

The first date is the trading date and the second is expiry. The example is fictional. Write complete files before moving them into the folder. Prefer one new filename per observation. A partial file can be skipped until corrected. The local folder stays on disk. Clearing a session in the app leaves the input files untouched. Keep the folder and any real exports outside Git. Leave NIFTY_LOCAL_INBOX unset on shared deployments.

Streamlit Cloud cannot monitor your PC's folder. The scanner makes no requests to NSE. NSE's [website terms](https://www.nseindia.com/static/nse-terms-of-use) restrict automated collection. For unattended direct exchange data, review [NSE market-data products](https://www.nseindia.com/market-data/real-time-data-subscription). The supplied app has no subscription connector or automatic website download.

## Interpretation

| Measure | Meaning |
| --- | --- |
| Estimated turnover | Sum of positive changes in cumulative volume × latest premium × units per entry. Each option unit is counted once. Volume resets exclude that strike for the interval. |
| Added and released | Positive and negative OI changes valued separately at each strike's latest premium and unit multiplier. Released is displayed as a magnitude. |
| Net OI value | Added less released. It can be negative and does not measure cash deposited, withdrawn or paid as margin. |
| Bid and ask quantities | Displayed quantities at the best prices. Aggregate buy and sell quantities appear only when present in the source. Missing observations are never filled with zero. |
| Higher side | The side with the larger value for the selected metric. A CE lead can coexist with falling NIFTY. The separate spot line shows observed price movement. |

A quote does not identify individual buyers and sellers. Every trade has both sides. These readings cannot establish exact money inflow, the trade initiator or a reliable forecast. The chart is for review and cannot place orders.

## Modify and test

The modular source is in source/. Edit source/NiftyChain.py, source/flow.py and source/dashboard.html together. From the project root, use the following commands to rebuild and test the top-level entry point.

```sh
python source/bundle.py NiftyChain.py
python -m unittest discover -s tests -v
```

The tests use fictional examples. The generated standalone entry point imports only the Python standard library and Streamlit. For maintainers, the tests use source/flow.py for independent calculation checks. The deployed entry point does not depend on source/. Keep the MIT license and attribution to [Lakshay Bansal's reference project](https://github.com/Talkative-Banana/NSE-Option-Chain).

