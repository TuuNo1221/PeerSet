# PeerSet

Compare two or three stocks you already have in mind. **How your picks compare** brings business fit, valuation, financial strength and one risk to watch into a single summary. Select **Show me why** beside any conclusion for the figures and sources, or open the technical evaluation to compare price trends.

**[Open the web app](https://tuuno1221.github.io/PeerSet/)** · [Try MU vs SNDK](https://tuuno1221.github.io/PeerSet/picks.html?example=memory) · [Research one ticker](https://tuuno1221.github.io/PeerSet/desk.html)

[![PeerSet comparing Micron and Sandisk for an investor interested in AI working memory](examples/compare-picks.png)](https://tuuno1221.github.io/PeerSet/picks.html?example=memory)

## What you can decide

| Your question | What PeerSet shows |
| --- | --- |
| Which company fits my idea? | Switch the MU–SNDK example from AI working memory to flash storage and see why the closer match changes. Reviewed product descriptions link to company filings. Other businesses use industry classifications. |
| Which could handle a bad year? | Compare cash and short-term investments with bills due within one year. Read historical downturn evidence where available. |
| Am I paying too much? | Value each stock against its own peers, then remove each peer in turn. See whether the apparent discount survives. |
| Does the price trend support my choice? | Compare 20-day and 50-day moving averages and 14-day RSI, with dated readings and a plain-language interpretation. |

When the evidence is mixed or incomplete, the comparison explains what prevents a clear conclusion. The site supports English, 繁體中文 and 简体中文.

## Inspect a valuation

The research desk selects up to four comparable companies and explains each match. Swap a peer or add a fifth to see how the implied price changes on the same market snapshot. Download the displayed valuation as an editable Excel workbook and a one-slide PowerPoint.

The frozen Nexxen case is a worked example. On April 30, 2026, its four-peer estimate was **$12.88–$13.45 per share**. Excluding DoubleVerify, the weakest business match, gave **$11.17**. The workbook shows how the treatment of one peer’s costs produces the range.

[Excel model](examples/nexxen/valuation.xlsx) · [PowerPoint slide](examples/nexxen/valuation.pptx) · [Calculation and sources](GUIDE.md#rebuild-the-numbers)

## Run locally

With Git and Python 3.10 or later, clone the repository and start the dashboard. It uses the Python standard library.

```sh
git clone https://github.com/TuuNo1221/PeerSet.git
cd PeerSet
python -m peerset dashboard --open
```

To rebuild the historical workbook and slide offline, run `python -m peerset export --out build/nexxen`. Live ticker research requires access to TradingView’s public screener and depends on its coverage and availability.

## Use with a small model

The optional MCP server exposes compact peer evidence, valuation scenarios and exports. In the bundled Nexxen benchmark, the 4B and 9B models each scored 5/5 on the focused exclusion prompt. This was one case with one completion per condition. The valuation engine calculates the numbers.

[MCP setup](GUIDE.md#connect-a-small-model) · [Agent skill](skills/peerset/SKILL.md) · [Benchmark results and limitations](GUIDE.md#what-worked-on-small-models) · [Full research guide](GUIDE.md) · [MIT license](LICENSE)
