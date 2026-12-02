# PeerSet

**What happens to a valuation when the weakest comparable drops out?** PeerSet builds a trading-comps workbook and one editable PowerPoint slide for one issuer and four peers. An analyst can defend the roster from filings, change the inputs, and see which part of the conclusion depends on a single company. A small local model can query the same calculations over MCP.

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
