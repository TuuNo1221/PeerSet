# PeerSet Web

The research desk charts each selected listing and explains its daily moving averages and RSI. The issuer card also compares the valuation with and without the weakest match.

Every listing has a short-term investment summary showing a possible entry, a potential partial sale and the closing price that would weaken the idea. Each scenario uses the stock’s quote currency and recent market readings.

[Open PeerSet](https://tuuno1221.github.io/PeerSet-Web/)

Enter a ticker such as `NEXN`, `JPM` or `0700.HK`. The website requests current listing data directly from TradingView, selects up to four comparable companies and calculates the implied price with and without each peer. Download the editable Excel model, one valuation slide and the input snapshot together. The ranking in the browser uses industry, size, financials, geography and reviewed sector coverage. Each listing shows its own quote timestamp.

Saved results stay in the visitor's browser. Opening a shared result link in another browser requests a comparison for the same ticker with current data. Sector charts, disclosures and the Nexxen workbench use separately dated observations. GitHub Actions refreshes these watchlists at 22:35 UTC on weekdays, subject to data-provider availability.

The comparison engine loads on the first lookup using Pyodide. English, Traditional Chinese, Simplified Chinese, and day and night modes are available in the header.

From the repository root, run `python website/build.py build/website` and then `python -m http.server 8000 --directory build/website/public`. Open `http://localhost:8000/` to try the same artifact GitHub Pages deploys.
