# PeerSet

**Compare two or three stocks you already have in mind.** Choose business fit, financial resilience or valuation to see the reason for a preference and what could change it. Try MU and SNDK to compare working memory with flash storage, then switch to resilience to see their cash cushions and FY2023 downturn evidence.

The home page offers three starting points: compare a shortlist, research a single ticker, or explore a sector. The MU vs SNDK example opens a live comparison. Every shortlist includes a technical evaluation using the quote, 20-day and 50-day simple moving averages, and 14-day RSI from the same listing observation. Select **Which has a stronger price trend?** to make timing the main question. Missing or dated readings prevent a shortlist-wide timing verdict.

Business fit uses reviewed product descriptions for covered companies and industry classifications elsewhere. Resilience measures cash and short-term investments against bills due within one year. Price compares each stock with its own peers and tests whether the conclusion survives removing any one peer. Each company links to its single-stock research desk with charts, source evidence, an editable Excel workbook and a valuation slide.

Open **Edit peers** on a new ticker comparison to swap a company or add a fifth from the ranked shortlist. Compare the original and revised estimates using the same quote, valuation multiple and market snapshot. **What would change my mind?** identifies influential peers, and the issuer’s investment summary explains how the valuation relates to the chart readings. Excel and PowerPoint export the displayed selection.

## Compare a ticker

Each result includes a one-year price overview for every listing, daily SMA(20), SMA(50), RSI(14) and a short timing assessment. The chart uses five historical opening-price references inferred from TradingView performance fields and the latest price. Technical readings are dated separately from the saved peer valuation. [TradingView performance methodology](https://www.tradingview.com/support/solutions/43000636536-how-is-performance-calculated-in-the-screener/)

[Try PeerSet in your browser](https://tuuno1221.github.io/PeerSet/). The website runs ticker lookup and valuation in the browser and publishes dated sector watchlists. GitHub Pages builds directly from this repository. To preview locally, run `python website/build.py build/website` followed by `python -m http.server 8000 --directory build/website/public`.

Open `/compare` for the research menu. Sector watchlists show the latest saved close, median session return and number of companies priced. Recent comparisons reopen the original valuation inputs. The filing wire links to the latest disclosures in the saved watchlists. Example tickers and watchlist shortcuts are available on the first visit.

Run `python -m peerset dashboard --open` for the home page. For single-stock research, select **Research desk**, enter a symbol and select **Find peers**. Try `JPM`, `BRK.B`, `NEXN`, or `0700.HK`. An exchange-qualified symbol such as `HKEX:700` selects the exact listing. Bare symbols prefer a US equity listing, then a primary listing. Ambiguous matches offer a choice. Coverage depends on the provider's listed common equities and depositary receipts.

```sh
python -m peerset compare JPM --out build/JPM.zip
```

- **Selection.** The global screener supplies candidates in the same industry. PeerSet samples up to 32 listings on either side of the issuer’s size in its listing market and globally. Reviewed peers in PeerSet's two coverage groups take priority. The shortlist favors similar capitalization, revenue growth, margin and geography. Financial firms receive an extra home-country preference. Shared terms in available business profiles help rank up to 12 distinct candidates. Review the reasons and source links for the final four. Missing profile text leaves the quantitative ranking available.
- **Comparison.** The tool selects a positive multiple available for the issuer and the largest number of selected peers. Ties favor trailing P/E for operating firms and quarterly P/B for financial firms. The comparison scales the issuer quote by the peer median divided by the issuer multiple. The median needs two usable peers. Prices stay in the issuer's trading unit. Price timestamps are displayed for each listing. [Provider financial metric definitions](https://www.tradingview.com/support/solutions/43000564727-what-financial-data-is-available-in-pine/)
- **Sensitivity and limits.** Every exclusion is recalculated. The last-ranked peer is flagged, alongside size mismatches, cross-market exposure and unusually wide multiple spreads. Stale candidates, duplicate listings and unavailable multiples reduce coverage. Multi-business issuers may have weak industry matches even when four names qualify.
- **Export and replay.** The Excel workbook, PowerPoint slide and JSON snapshot come from the displayed run. Edit the price or input multiples on the Comparison worksheet to recalculate the workbook. The browser saves the last 50 comparisons locally. Reopen a saved result with its URL or resubmit the ticker for fresh inputs. The MCP tool is `compare_equity(ticker="JPM")`.

Global ticker lookup requires access to TradingView's public screener and depends on its availability and coverage. The existing sector desk continues to use Yahoo Finance and SEC EDGAR. The historical Nexxen case keeps its reviewed EV/gross-profit methodology.

![Advertising technology research desk in Simplified Chinese with the daytime sky gradient](examples/sector-desk.png)

## Open the live desk

Use **Language** in the header to choose English, 繁體中文 or 简体中文. **Theme** offers Day, Night and System. Both settings carry across the sector monitor and stock comparisons and are remembered in the current browser. A first visit follows the browser language and system appearance. Tickers, company names and cited source terms retain their original spelling.

From the project root, run the following with Python 3.10 or later. On Windows you can also double-click **Start PeerSet.cmd**. The dashboard uses the Python standard library and public data endpoints. Keep the server running while using the browser. The default address is `http://127.0.0.1:8765`.

```sh
python -m peerset dashboard --open
```

1. Choose **Advertising technology** or **Cybersecurity software**. The first visit collects the watchlist. **Refresh data** checks it on demand. Auto refresh checks the visible, latest view every five minutes.
2. Compare session returns and relative performance over five sessions, one month or three months. Select a ticker to inspect its most recent tagged USD revenue, reporting period, same-period year-over-year change and filing. Follow the filing wire to EDGAR.
3. Use **Snapshot** to review a previous observation. **Since the previous refresh** lists changes in closes, tracked filings and reported revenue. Each sector keeps its latest 30 snapshots in SQLite. A failed provider refresh retains available values with their original retrieval time and a cached label.
4. In **Nexxen valuation**, choose a peer to exclude. The download includes Excel, one PowerPoint slide and the exact source snapshot used. The default exclusion is Criteo because its commerce mix differs from Nexxen's integrated platform. Magnite covers publisher and connected-TV exposure. DoubleVerify's November 30 acquisition moved it to historical coverage. [DoubleVerify closing filing](https://www.sec.gov/Archives/edgar/data/1819928/000110465926132642/tm2630612d1_8k.htm) · [Magnite FY2025 10-K](https://www.sec.gov/Archives/edgar/data/1595974/000159597426000007/mgni-20251231.htm)

**Dates and scope.** Yahoo Finance supplies the most recent regular-session trade it reports and daily price history. The trade may be delayed. To avoid partial bars, the current UTC day's close becomes eligible after 21:15 UTC. Returns use closing prices and exclude dividends. The chart uses common sessions among successfully fetched series sharing the newest close date. SEC submissions supply the latest tracked forms, including earnings and current reports. Company Facts supplies tagged USD revenue. The latest tagged financial period may precede a newer earnings release, particularly for foreign issuers. Each number links to its own source.

Live ad-tech valuation uses the selected snapshot's aligned closing prices with **FY2025** gross profit, economic shares and capital structure. New quarterly revenue is available for research. It does not replace the reviewed valuation inputs. Mixed dates, cached prices after a failed fetch, a split since the share-count date or a close over five calendar days old block new exports. Cybersecurity currently supports the market monitor, filing wire, financials and change history.

### CLI and MCP

```sh
python -m peerset sector adtech --refresh
python -m peerset sector cybersecurity --refresh
python -m peerset sector adtech
```

Set `PEERSET_USER_AGENT` to an identifying application and contact address for SEC requests. Set `PEERSET_SECTOR_DB` to an absolute database path to share snapshots across dashboard, CLI and MCP clients launched from different directories. The default is `build/sector.sqlite3` under the working directory. The browser talks only to the local server. A new installation needs internet access for its first refresh. [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)

Small models can call `sector_brief(sector="adtech", refresh=true)` for a compact, dated brief, then `sector_comps(snapshot=…, exclude="CRTO")` for a paired comparison. The full price series stays out of the prompt. The historical workflows and original small-model benchmark below use the frozen April case.

## Historical valuation case

**What happens to a valuation when the weakest comparable drops out?** The original case lets an analyst defend each inclusion, edit the inputs and measure how much the peer choice changes the result.

[Open the Excel model](examples/nexxen/valuation.xlsx) · [Open the valuation slide](examples/nexxen/valuation.pptx) · [Inspect the case inputs](cases/nexxen-adtech/inputs.json)

![Nexxen peer exclusion sensitivity](examples/nexxen/slide.png)

## Run the example

From the extracted project or repository root, use Python 3.10 or later. The valuation, exports and core tests use the Python standard library. The case runs offline.

```sh
python -m peerset evidence DV
python -m peerset value --exclude DV
python -m peerset export --out build/nexxen
python -m unittest discover -s tests -v
```

Open `valuation.xlsx` in the output folder. Start on **Valuation** for the five scenarios. **Build** shows each market cap, enterprise-value bridge and multiple. **Inputs** contains the editable assumptions. **Evidence** links the filings and price histories and identifies the relevant financial statements. PowerPoint contains an editable table and source links in the speaker notes.

To try a sensitivity, edit Viant's close in `Inputs!C10` from 10.86 to 6.50 in a copy of the workbook, save, and run the command below. The revised four-peer estimate is $10.39 and the ex-DV estimate is $9.60. The export reads the eight numeric inputs for each company, tags the changed assumptions on Evidence, and rebuilds both files. Keep a separate directory for each scenario. Re-running an export to an existing directory replaces the two generated files.

```sh
python -m peerset export --workbook build/nexxen/valuation.xlsx --out build/revised
```

## Case 01 · US-listed small-cap advertising technology

The case holds capital structure and gross profit at FY2025 year-end and uses closing prices on **April 30, 2026**. Each company's estimated equity capitalization on that basis falls below $2 billion. This historical convention keeps the five companies on one fiscal basis. Intervening buybacks, equity issuances and quarterly results can change a contemporaneous valuation.

| Peer | Reason to include | Main limitation |
| --- | --- | --- |
| PubMatic (PUBM) | Helps publishers sell advertising inventory. Nexxen identifies it as a supply-side competitor. | Underrepresents the advertiser side of Nexxen. |
| Viant Technology (DSP) | Advertisers buy media through its demand-side platform. Nexxen identifies Viant as a competitor. | Underrepresents publisher monetization. |
| Criteo (CRTO) | Competes for performance advertising budgets and operates in retail media. | Commerce exposure and its customer mix differ. |
| DoubleVerify (DV) | Sells measurement and verification to overlapping advertising buyers. | Its core service verifies ad quality. It has the weakest overlap with Nexxen's inventory transactions. |

The underlying business descriptions and financial statement locators are in the case files. [Roster and filings](cases/nexxen-adtech/case.json) · [Analyst evidence and source notes](cases/nexxen-adtech/inputs.json)

The four-peer median is **2.11–2.24× EV/gross profit**, implying **$12.88–$13.45** per Nexxen share. Removing DoubleVerify leaves **1.74×** and **$11.17**, a decline of **13.2%–16.9%** against the matching accounting endpoint. Removing Viant gives the same price because PubMatic becomes the middle observation in both three-peer sets. That tie is why the *business* rationale for exclusion matters.

### Rebuild the numbers

1. Equity market value = close × economic shares outstanding. EV = equity market value + funded debt + noncontrolling interests − cash − non-operating investments. Use USD millions and millions of shares. The example excludes finance and operating lease liabilities across the set. It uses outstanding economic shares, with no incremental option or restricted-stock dilution.
2. Compute each peer's EV/gross profit. DoubleVerify reports $748.291m of revenue and $133.499m of cost before D&A. Allocating none or all of its $56.579m of D&A to that cost gives gross profit of $614.792m or $558.213m. Both are analytical endpoints. Each endpoint uses the same method across all five peer sets. [DoubleVerify FY2025 10-K, statements of operations and Note 2](https://www.sec.gov/Archives/edgar/data/1819928/000110465926020499/dv-20251231x10k.htm)
3. Apply the median to Nexxen's $258.889m of gross profit. At the ex-DV median, implied EV is $450.63m. Add $133.308m of cash and $45m for the V investment, then divide $628.94m of implied equity by 56.284083m shares. The strategic stake enters at book value and affects every scenario. [Nexxen FY2025 20-F](https://www.sec.gov/Archives/edgar/data/1849396/000117891326000712/zk2634437.htm)
4. For Viant, pricing both Class A shares and exchangeable LLC interests captures the operating equity. Adding the corresponding NCI again would double count it. Criteo's separately held NCI enters at book value. The Evidence tab gives both reconciliations.

### Bring another issuer

Copy `cases/nexxen-adtech/`. In `case.json`, replace the as-of date, FY label, question, five company profiles, filing URLs, scenario descriptions and proposed weakest match. In `inputs.json`, supply the matching tickers, all eight numeric fields, a source locator, price-history link, accounting note and peer evidence for each. Use the same date, currency and funding convention across the peer set. Run `python -m peerset --case cases/YOUR-CASE export --out build/YOUR-CASE`. The current model supports USD, one issuer with reconciled positive gross profit, four peers with positive EV and gross profit, and a median EV/gross-profit valuation.

## Connect a small model

Install the optional MCP SDK in a virtual environment with `python -m pip install -r requirements-mcp.txt`. Point any stdio-capable MCP client at the environment's Python and the extracted repository. Use absolute paths appropriate to your machine. Set `PEERSET_OUTPUT_DIR` to the folder where the client should write exports.

```json
{
  "mcpServers": {
    "peerset": {
      "command": "/absolute/path/to/venv/bin/python",
      "args": ["-m", "peerset", "mcp"],
      "env": {
        "PYTHONPATH": "/absolute/path/to/PeerSet",
        "PEERSET_OUTPUT_DIR": "/absolute/path/to/valuations"
      }
    }
  }
}
```

On Windows the interpreter normally ends in `Scripts/python.exe`. Use `get_peer_evidence()` for the roster and `get_peer_evidence(ticker)` for a peer's business evidence. Ask the model to choose the weakest match before it sees the multiples. Then call `run_comps(exclude="DV")` for the paired base and exclusion, its accounting caveat and ties. `run_comps()` returns all scenarios. `export_valuation(exclude="DV")` writes a fresh workbook and slide. The optional [agent skill](skills/peerset/SKILL.md) describes the workflow. Case data and evidence are bundled locally. The model needs no browsing tool for this example.

## What worked on small models?

We tested three Unsloth Qwen3.5 Q4_K_M models locally. Each answered the same question with raw data alone, then with one of three deterministic tool outputs. Each request was independent. The score counts five fields: base price, ex-DV price, percentage change, the tied exclusion, and recognition of the D&A limitation.

| Model | Raw inputs | Full scenario table | Compact all-scenario output | Focused DV output |
| --- | ---: | ---: | ---: | ---: |
| 2B | 1/5 | 0/5 | 0/5 | 4/5 |
| 4B | 1/5 | 1/5 | 2/5 | 5/5 |
| 9B | 2/5 | 4/5 | 4/5 | 5/5 |

The 2B model still substituted the ex-DV price for the base price in the focused response. Its compact all-scenario answer contained three correct numbers but invalid JSON. A parse failure scores zero. For this case, returning only the requested comparison used fewer prompt tokens than sending all the scenario rows. The Excel and slide exports always take their numbers directly from the engine.

**Scope of the experiment.** One case, one completion per model and condition, temperature zero, seed 42, thinking disabled, RTX 4090, 8,192-token context. The prompt supplied the tool result. Autonomous tool selection, live filing retrieval and accuracy on unseen issuers remain unmeasured. A separate evidence-only prompt asked each model to identify the weakest inventory-platform match and cite its filing.

Re-run against a local OpenAI-compatible chat-completions endpoint with a loaded model. The runner records the model's response verbatim, pass/fail per field, prompt and completion tokens, and elapsed request time. Published records also contain the weight hash and device-wide peak memory observed during the run.

```sh
python benchmark/run.py --endpoint http://127.0.0.1:8080/v1 --model YOUR-MODEL --quantization Q4_K_M --out build/benchmark.json
```

[2B responses](benchmark/results/2B.json) · [4B responses](benchmark/results/4B.json) · [9B responses](benchmark/results/9B.json)

PeerSet software is distributed under the [MIT license](LICENSE). Linked filings, market-data services and model weights retain their respective terms.
