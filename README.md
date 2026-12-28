# NIFTY Flow

Compare NIFTY 50 calls (CE, green) and puts (PE, red) across time. Start on **CE vs PE**, choose a measure and click any pair of bars. The headline, the NIFTY spot move and the table follow the selected time. The running turnover ends at that reading. Select **Latest** to return to the newest bar.

The supplied data is fictional. No token is included. The app reads quotes and never places orders.

## Choose how to run it

| Goal | Use | Live feed |
| --- | --- | --- |
| See the chart right away | Open `docs/index.html` in a browser | Saved data and sample |
| Publish the interactive viewer | GitHub Pages from `main /docs` | Saved data and sample |
| Refresh the option chain automatically | Private Streamlit app connected to your GitHub repo | Authorized Upstox connection |
| Record while the dashboard is closed | Optional `recorder.py` on a private, always-on machine | Same Upstox connection |

Extract the ZIP. Put the **contents** into your GitHub repository root. You should see `NiftyChain.py`, `requirements.txt`, `dashboard.html` and `docs/` at the top level. Keep the hidden `.gitignore` and configuration folders. GitHub Desktop can publish the extracted folder. Check the proposed changes before committing. Keep credentials, recordings and personal data out of Git.

### Live dashboard from GitHub

1. Connect your repository to [Streamlit Community Cloud](https://share.streamlit.io/). Create an app, select the repo and branch, choose **NiftyChain.py** as the main file and set Python **3.12** in the advanced settings.
2. Keep the live deployment private. All viewers of one deployment share the same provider, API quota and broker archive. Use a separate, credential-free deployment for a public demo. Check your provider's data sharing terms before sharing any real data.
3. In the app's **Secrets** settings, add your authorized Upstox token. The example below shows the keys. Replace the placeholder privately. Never put a real token, database URL or secrets file in GitHub, the HTML viewer or browser JavaScript.

```toml
UPSTOX_ACCESS_TOKEN = "your-authorized-token"
FULL_DEPTH = true
LIVE_MULTIPLIER = 1
# DATABASE_URL = "postgresql://user:password@host:5432/dbname?sslmode=require"
```

4. For durable cloud storage, set **DATABASE_URL** to a private PostgreSQL database. Use a dedicated database or schema with permission to create and update the two application tables. Without this setting, the server uses local SQLite at `.data/sessions.sqlite`. Files on a cloud host may disappear on restart or redeployment. Download important sessions.
5. Start the app, select **Upstox API**, choose the expiry and keep **Auto refresh** on. The first successful reading is the baseline. The next comparable reading can show turnover and OI changes. By default, the chart uses 3-minute bars. Choose **Tick** to see each recorded poll. One poll can contain many trades.
6. Use **Saved sessions** to reopen a day and expiry. For a portable copy, download **Interactive snapshot** or **History JSON**. **History CSV** contains observation-level values and coverage. **Chain report** saves the other four views.

The live adapter assumes individual underlying units for cumulative volume and open interest, with a multiplier of 1. Confirm the feed units with your provider. Only use a different multiplier when both fields are in contracts. The live multiplier applies to all live and archived views on this deployment. If units differ across feeds, fields or expiries, normalize before combining data. A fixed lot size can be wrong across contracts.

### GitHub Pages viewer

1. Go to **Settings → Pages → Build and deployment → Deploy from a branch**. Choose **main** and **/docs**, save and open the address GitHub supplies.
2. Click **Load history or NSE JSON**. Select one History JSON from this app, or select several authorized NIFTY records JSON files at once. The browser also accepts a JSON array of snapshots. For a practice run, open `examples/sample_session.json` and enter **1** for units.
3. Choose the day and expiry. For records data, enter **1** when volume and OI represent individual units. If both represent contracts, enter the actual units per contract for this expiry. Values in rupees stay hidden until you choose. Use at least two timestamps for changes. Click **Reset** for the original demo.

The standalone page processes selections in your browser. It has no live API, server or database. Reopen the source files after reloading. Only publish the supplied sample under `docs/`. Avoid uploading broker archives to a public repository.

### Local use on Windows

Open a terminal in the extracted folder. With Python 3.12 installed, run the following commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run NiftyChain.py
```

For other platforms, use Python 3.12 and `python -m pip install -r requirements.txt`, then `python -m streamlit run NiftyChain.py`. To enable broker access locally, copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` and edit the private copy. Environment variables with the same names take precedence.

### Optional recording without a browser

Run the collector on a private machine with the same settings as the live app. For separate hosts, supply the same PostgreSQL URL to each. For local SQLite, run both in the same extracted folder.

```powershell
.\.venv\Scripts\python.exe recorder.py --interval 30
```

It chooses the nearest listed expiry unless you add `--expiry YYYY-MM-DD` with a valid date. Start it once per trading day, or schedule it on your machine. It waits until the weekday window opens, exits after close and stops on Ctrl+C. This process runs independently of Streamlit. A GitHub Pages site cannot run it. While it records, review **Saved sessions** by reopening the session to refresh, or keep the live app's auto refresh off to avoid duplicate API calls.

## Reading the numbers

| Measure | Calculation or meaning |
| --- | --- |
| Estimated turnover | For each strike, increase in cumulative volume × latest option premium × unit multiplier. Each reported unit is counted once. |
| Added | Sum of positive OI changes × latest premium × multiplier, calculated by strike. |
| Released | Magnitude of negative OI changes × latest premium × multiplier, calculated by strike. |
| Net OI value | Added minus released. Positive and negative values extend on opposite sides of zero. |
| Total buy and sell quantities | Outstanding bid and ask quantities in source units across matching strikes at the latest observation. |
| Best bid and ask quantities | Displayed size at the best bid or ask for each eligible strike. |
| Buy and sell orders | Sum of available order counts at up to five displayed levels per option from full quotes. One person may place multiple orders. |
| Leader and gap | The higher value for the selected measure and the absolute difference between CE and PE. A negative value can be higher than another negative value. |
| NIFTY spot | Observed index level and change from the previous displayed bar, or the first available reading. |

**Interpretation.** The option chain cannot identify individual buyers and sellers or exact directional money inflow and outflow. The same trade has both a buyer and a seller. A change in outstanding contracts is priced here at the latest premium. It does not capture round trips between polls, margin, actual execution prices or the initiator of a trade. A CE or PE lead describes the selected measure. It cannot establish the next market direction.

**Coverage.** The chart uses the entire loaded expiry across paired CE and PE strikes, even when the table is narrowed. A missing input on either side excludes that strike from the affected comparison. Falling cumulative volume is treated as a reset. A dash means unavailable. A measured zero is valid. No changes cross days, expiries or clock conventions. Use files from one provider at a time.

**Time.** Bars group observations by interval end in IST. Tick, 1m, 3m and 5m are available. Amounts add over each bar. Book values and spot use its last reading. A bar with an entirely unmeasurable interval for a money metric shows a dash. The running turnover includes available pairs and flags partial coverage. The baseline is the first reading you collected, which might be after market open. No missing quotes are invented. Long gaps can shift several minutes of activity into the next bar. Live times are receipt times. Quote age and simultaneity across endpoints are unknown.

## Feed, history and recovery

- The capture window is Monday to Friday from 09:15 through 15:30 IST. Holidays and special sessions are not detected. Use only on active trading days. Automatic collection needs either an active Streamlit session in Upstox mode or the separate recorder. It does not backfill periods when both are stopped.
- Polling defaults to 30 seconds and can be adjusted to 120 seconds. A failed chain poll keeps the last good chain visible with a warning. Network errors, HTTP 5xx and rate limits trigger up to three delayed retries. If access is denied, renew the authorized token in the private settings and restart. Initial expiry discovery in the UI uses **Reload expiries** to retry.
- Full quotes require extra API requests. Set `FULL_DEPTH = false` to use just the chain. If full quotes fail, the app keeps the chain and leaves unavailable totals or order counts blank. The best bid and ask quantities are separate fields.
- The server saves broker summaries and one compressed comparison baseline per day and expiry. Readings less than 10 seconds apart share a point. Imports stay separate from the broker archive. If storage fails, the dashboard marks the in-memory fallback. Export it before closing or reconnecting.
- **Import CSV / JSON** accepts the flat headers in `examples/replay.csv`, one wide chain CSV with its expiry, spot and time, or one or more records JSON snapshots like `examples/sample_records.json`. The limit is 10 MB total in Streamlit and 12 MB for the standalone JSON viewer. A single pasted original table has limited columns and cannot provide a time series on its own.

## Development

Edit `dashboard.html` for the chart, `flow.py` for the Python calculations, `history.py` for storage and `NiftyChain.py` for providers and the Streamlit UI. Keep the browser records calculations in sync with `flow.py`. Regenerate the demo and Pages file after editing the template.

```sh
python make_examples.py
python -m unittest discover -s tests -v
```

Tests use synthetic data, mocked network calls and isolated test storage. Verify data permissions, quantity units and a real quote against your broker terminal before relying on live values.

[Original MIT project](https://github.com/Talkative-Banana/NSE-Option-Chain) · [Upstox option chain](https://upstox.com/developer/api-documentation/get-pc-option-chain/) · [Full market quotes](https://upstox.com/developer/api-documentation/get-full-market-quote/) · [Streamlit secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management) · [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)

