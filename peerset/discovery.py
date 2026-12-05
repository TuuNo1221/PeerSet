"""Resolve listed equities and build a reproducible, four-peer trading comparison."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.client import HTTPException
import json
import gzip
from functools import lru_cache
from math import isfinite, log, log2
import re
from statistics import median
from urllib.parse import quote
from urllib.request import Request, urlopen

from .market import SECTORS

ENDPOINT = "https://scanner.tradingview.com/global/scan"
FIELDS = (
    "name description type typespecs industry sector market currency market_cap_basic "
    "price_earnings_ttm price_sales_current price_book_fq close is_primary country isin "
    "logoid total_revenue_yoy_growth_ttm net_margin_ttm last_bar_update_time "
    "cash_n_short_term_invest_fq total_current_liabilities_fq fiscal_period_end_fq SMA20 SMA50 RSI"
).split()
METRICS = {
    "price_earnings_ttm": "P/E (TTM)",
    "price_sales_current": "P/S (TTM)",
    "price_book_fq": "P/B (quarterly)",
}
SUFFIXES = {
    "HK": "HKEX",
    "L": "LSE",
    "TO": "TSX",
    "AX": "ASX",
    "T": "TSE",
    "PA": "EURONEXT",
    "DE": "XETR",
    "SS": "SSE",
    "SZ": "SZSE",
    "NS": "NSE",
    "BO": "BSE",
    "TW": "TWSE",
}
SCAN_LIMIT = 32


class Ambiguous(ValueError):
    def __init__(self, choices):
        super().__init__("Choose the exchange listing for this ticker.")
        self.choices = choices


def normalize(value):
    value = value.strip().upper()
    if not re.fullmatch(r"(?:[A-Z0-9_]{1,18}:)?[A-Z0-9][A-Z0-9._-]{0,20}", value):
        raise ValueError("Enter a stock ticker such as AAPL, BRK.B or HKEX:700.")
    if ":" not in value and "." in value:
        name, suffix = value.rsplit(".", 1)
        if suffix in SUFFIXES:
            if suffix == "HK" and name.isdigit():
                name = str(int(name))
            value = SUFFIXES[suffix] + ":" + name
    if re.fullmatch(r"[A-Z]+-[AB]", value):
        value = value[:-2] + "." + value[-1]
    return value


def positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def scan(body):
    request = Request(
        ENDPOINT,
        json.dumps({**body, "columns": FIELDS}).encode(),
        {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "PeerSet/2.1 research",
        },
    )
    try:
        with urlopen(request, timeout=18) as reply:
            payload = json.load(reply)
        result = []
        for item in payload["data"]:
            row = dict(zip(FIELDS, item["d"], strict=True))
            row["symbol"] = item["s"]
            result.append(row)
        return result
    except (OSError, HTTPException, KeyError, TypeError, ValueError) as exc:
        raise ValueError(
            "The global equity screener is unavailable. Retry the comparison shortly."
        ) from exc


def rule(field, operator, value):
    return {"left": field, "operation": operator, "right": value}


def equity(row):
    specs = set(row.get("typespecs") or [])
    return row["type"] in {"stock", "dr"} and not specs.intersection(
        {"preferred", "warrant", "fund", "etf", "closedend", "unit", "reit-fund"}
    )


def resolve(value, query):
    symbol = normalize(value)
    if ":" in symbol:
        rows = [
            r
            for r in query({"symbols": {"tickers": [symbol]}})
            if r["symbol"] == symbol
        ]
    else:
        rows = [
            r
            for r in query(
                {"filter": [rule("name", "equal", symbol)], "range": [0, 250]}
            )
            if r["name"] == symbol
        ]
        us = [r for r in rows if r["market"] == "america" and equity(r)]
        primary = [r for r in rows if r["is_primary"] and equity(r)]
        rows = us or primary or rows
    if not rows:
        raise ValueError(f"No covered listing for {symbol}. Try EXCHANGE:TICKER.")
    rows = [r for r in rows if equity(r)]
    if not rows:
        raise ValueError(
            "Select a listed common equity or depositary receipt. Funds and derivatives use different comparisons."
        )
    if len(rows) > 1:
        raise Ambiguous(
            sorted(
                ({"symbol": r["symbol"], "name": r["description"]} for r in rows),
                key=lambda r: r["symbol"],
            )
        )
    row = rows[0]
    if not row["industry"] or not positive(row["market_cap_basic"]):
        raise ValueError(
            "The issuer lacks the industry or market capitalization needed to select peers."
        )
    return row


def group(ticker):
    for sector in SECTORS.values():
        symbols = {profile[0] for profile in sector["companies"]}
        if ticker in symbols:
            return sector["name"], symbols
    return "", set()


def parallel_map(function, values):
    with ThreadPoolExecutor(max_workers=3) as workers:
        return list(workers.map(function, values))


def collect_candidates(issuer, query, mapper=parallel_map):
    cap = issuer["market_cap_basic"]
    filters = [
        rule("industry", "equal", issuer["industry"]),
        rule("type", "equal", "stock"),
        rule("is_primary", "equal", True),
    ]
    requests = []
    for region in ([], [rule("market", "equal", issuer["market"])]):
        for op, direction in [("eless", "desc"), ("greater", "asc")]:
            requests.append(
                {
                    "filter": filters + region + [rule("market_cap_basic", op, cap)],
                    "sort": {"sortBy": "market_cap_basic", "sortOrder": direction},
                    "range": [0, SCAN_LIMIT],
                }
            )
    label, tickers = (
        group(issuer["name"]) if issuer["market"] == "america" else ("", set())
    )
    if tickers:
        requests.append(
            {
                "filter": [
                    rule("name", "in_range", sorted(tickers)),
                    rule("market", "equal", "america"),
                ],
                "range": [0, 30],
            }
        )
    pool = {}
    for rows in mapper(query, requests):
        pool.update((r["symbol"], r) for r in rows)
    return list(pool.values()), label, tickers


def identifiers(row):
    name = re.sub(
        r"\s+(class|series)\s+[a-z0-9-]+.*$", "", row["description"].casefold()
    )
    return {("name", name), ("symbol", row["symbol"])} | {
        (field, row[field]) for field in ("isin", "logoid") if row.get(field)
    }


def source(symbol):
    return (
        "https://www.tradingview.com/symbols/"
        + quote(symbol.replace(":", "-"), safe=".-_")
        + "/"
    )


@lru_cache(maxsize=256)
def profile_tokens(symbol):
    """Extract terms from the provider's company profile. Never return its full text."""
    req = Request(
        source(symbol),
        headers={"User-Agent": "PeerSet/2.1 research", "Accept-Encoding": "gzip"},
    )
    with urlopen(req, timeout=5) as reply:
        raw = reply.read(4_000_000)
        if reply.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    html = raw.decode("utf-8", errors="replace")
    match = re.search(r'"ast_business_description"\s*:\s*(?=\{)', html)
    if not match:
        return frozenset()
    ast = json.JSONDecoder().raw_decode(html, match.end())[0]
    text = " ".join(x for x in ast.get("children", []) if isinstance(x, str))
    text = re.split(r"\b(?:The [Cc]ompany was founded|It was founded)", text)[0].lower()
    stop = set(
        (
            "about across activity activities also among based business businesses company company's companies "
            "corporation operates operating operation operations segment segments other offers offering include includes "
            "including provides providing provision primarily engages engaged services service solutions products product "
            "customers various group through three manufacture manufacturing development develops headquarters headquartered "
            "founded incorporated markets market sales sale distributes distribution together subsidiaries following "
            "limited consists well related specializes countries international domestic that with from into than them "
            "such their these those some over within which under through company also both each year and the "
            "while been there they primarily currently operates worldwide formerly headquartered headquarter "
            "entities entity global range clients client profit main headquarters operating"
        ).split()
    )
    return frozenset(w for w in re.findall(r"[a-z]{4,}", text) if w not in stop)


def terms_or_empty(args):
    loader, symbol = args
    try:
        return loader(symbol)
    except (ValueError, KeyError, OSError, HTTPException, EOFError):
        return frozenset()


def distance(issuer, peer):
    cap_ratio = peer["market_cap_basic"] / issuer["market_cap_basic"]
    penalty = abs(log2(cap_ratio)) + (0.35 if peer["market"] != issuer["market"] else 0)
    for key in ("total_revenue_yoy_growth_ttm", "net_margin_ttm"):
        a, b = issuer.get(key), peer.get(key)
        penalty += (
            min(abs(a - b) / 50, 1) * 0.35
            if all(type(v) in (int, float) and isfinite(v) for v in (a, b))
            else 0.35
        )
    return penalty


def recent(row, now):
    stamp = row.get("last_bar_update_time")
    return (
        positive(stamp)
        and -300 <= now.timestamp() - stamp <= 7 * 86400
        and positive(row.get("close"))
    )


def rank(issuer, candidates, label, curated, now, profile, mapper=parallel_map, limit=4):
    ordered = []
    for p in candidates:
        reviewed = p["market"] == "america" and p["name"] in curated
        if (
            not equity(p)
            or not positive(p.get("market_cap_basic"))
            or not recent(p, now)
            or (
                not reviewed
                and (p["industry"] != issuer["industry"] or not p["is_primary"])
            )
        ):
            continue
        geography = issuer["sector"] == "Finance" and issuer["country"] != p["country"]
        ordered.append(
            (
                not reviewed,
                distance(issuer, p) + (2 if geography else 0),
                p["symbol"],
                p,
            )
        )
    seen = identifiers(issuer)
    shortlist = []
    for entry in sorted(ordered, key=lambda entry: entry[:3]):
        p = entry[3]
        ids = identifiers(p)
        if seen & ids:
            continue
        seen.update(ids)
        shortlist.append(entry)
        if len(shortlist) == 12:
            break
    symbols = [issuer["symbol"]] + [entry[2] for entry in shortlist]
    documents = list(mapper(terms_or_empty, [(profile, s) for s in symbols]))
    weights = {
        w: 1 + log((len(documents) + 1) / (1 + sum(w in doc for doc in documents)))
        for w in set().union(*documents)
    }
    ranked = []
    for (unreviewed, dist, symbol, p), tokens in zip(shortlist, documents[1:]):
        common = tokens & documents[0]
        coverage = sum(weights[t] for t in tokens | documents[0])
        overlap = sum(weights[t] for t in common) / coverage if coverage else 0
        terms = sorted(common, key=lambda t: (-weights[t], t))[:3]
        ranked.append((unreviewed, dist - 8 * overlap, symbol, p, terms))
    selected = []
    for unreviewed, _, _, p, terms in sorted(ranked, key=lambda entry: entry[:3])[:limit]:
        basis = (
            f"Both companies are classified in {issuer['industry']}"
            if unreviewed
            else f"Both are in PeerSet’s reviewed {label.lower()} coverage"
        )
        scale = p["market_cap_basic"] / issuer["market_cap_basic"]
        reason = f"{basis}. Market cap is {scale:.2g}× the issuer's. " + (
            "Same listing market."
            if p["market"] == issuer["market"]
            else f"Listed in {p['market']}."
        )
        if terms:
            reason += " Both profiles mention " + ", ".join(terms) + "."
        selected.append((p, reason))
    return selected


def display(row, reason):
    stamp = row.get("last_bar_update_time")
    return dict(
        symbol=row["symbol"],
        ticker=row["name"],
        company_id=row.get("logoid") or row.get("isin") or row["symbol"],
        name=row["description"],
        industry=row["industry"],
        market=row["market"],
        currency=row["currency"],
        price=row["close"],
        cap=row["market_cap_basic"],
        growth=row.get("total_revenue_yoy_growth_ttm"),
        margin=row.get("net_margin_ttm"),
        sector=row.get("sector"),
        cash=row.get("cash_n_short_term_invest_fq"),
        current_liabilities=row.get("total_current_liabilities_fq"),
        quarter_end=row.get("fiscal_period_end_fq"),
        multiples={key: row.get(key) for key in METRICS},
        reason=reason,
        quoted_at=datetime.fromtimestamp(stamp, timezone.utc).isoformat(
            timespec="seconds"
        )
        if positive(stamp)
        else None,
        source=source(row["symbol"]),
    )


def compare_ticker(value, query=scan, now=None, profile=profile_tokens, mapper=parallel_map):
    now = now or datetime.now(timezone.utc)
    issuer = resolve(value, query)
    candidates, label, curated = collect_candidates(issuer, query, mapper)
    ranked = rank(issuer, candidates, label, curated, now, profile, mapper, limit=12)
    pool = [display(p, why) for p, why in ranked]
    peers = pool[:4]
    # Prefer P/B for financial firms. Select by available coverage before preference.
    finance = issuer["sector"] == "Finance"
    keys = ["price_book_fq", "price_earnings_ttm"] if finance else list(METRICS)
    choices = [
        (sum(positive(p["multiples"][k]) for p in peers), -i, k)
        for i, k in enumerate(keys)
        if positive(issuer.get(k))
    ]
    _, _, key = max(choices, default=(0, 0, None))
    subject = display(issuer, "Reference issuer")
    subject["indicators"] = {key: issuer.get(key) for key in ("SMA20", "SMA50", "RSI")}
    field = key if recent(issuer, now) else None
    report = dict(issuer=subject, checked=now.isoformat(timespec="seconds"),
                  pool=pool, original_symbols=[p["symbol"] for p in peers],
                  field=field, metric=METRICS.get(field), reviewed=bool(label))
    result = value_peers(report, peers)
    result["original_base"] = next(iter(result["scenarios"]), None)
    return result


def revise_report(report, symbols):
    """Revalue a selection using only the original listing observations and metric."""
    if "pool" not in report:
        raise ValueError("Run a new comparison to edit peers.")
    if not isinstance(symbols, list) or not all(isinstance(s, str) for s in symbols):
        raise ValueError("Invalid peer selection.")
    chosen = set(symbols)
    peers = [p for p in report["pool"] if p["symbol"] in chosen]
    original_count = len(report["original_symbols"])
    if not (original_count <= len(peers) <= 5 and len(peers) == len(symbols) == len(chosen)):
        raise ValueError("Choose distinct peers from the saved shortlist.")
    return value_peers(dict(report, original_id=report.get("original_id") or report.get("id")), peers)


def value_peers(snapshot, peers):
    subject, key = snapshot["issuer"], snapshot["field"]
    cautions = list(snapshot.get("source_cautions", []))
    if len(peers) < 4:
        cautions.append("Fewer than four distinct, eligible peers were available.")
    if any(c["market"] != subject["market"] for c in peers):
        cautions.append(
            "The set spans listing markets with potentially different pricing and accounting."
        )
    if any(not 0.25 <= c["cap"] / subject["cap"] <= 4 for c in peers):
        cautions.append(
            "At least one peer differs in market capitalization by more than fourfold."
        )
    if not snapshot["reviewed"] and peers:
        cautions.append(
            "Industry classifications can group companies with different businesses. Review the linked profiles."
        )
    report = dict(
        snapshot,
        peers=peers,
        scenarios=[],
        weakest=peers[-1]["symbol"] if peers else None,
        cautions=cautions,
    )
    usable = [p["multiples"][key] for p in peers if key and positive(p["multiples"][key])]
    if key and len(usable) < len(peers):
        cautions.append(
            "Some peers have missing or nonpositive multiples and are excluded from the median."
        )
    if len(usable) < 2:
        report["note"] = (
            "An implied price needs a recent issuer quote and at least two positive peer multiples on a common basis."
        )
        return report
    report.update(
        metric=METRICS[key],
        field=key,
        note="The highest-ranked business matches are selected before checking valuation multiples.",
    )
    if max(usable) / min(usable) > 5:
        cautions.append(
            f"Positive peer multiples span {min(usable):.1f}× to {max(usable):.1f}×. The implied price is sensitive to this wide spread."
        )
    for omitted in [None] + [p["symbol"] for p in peers]:
        values = [
            p["multiples"][key]
            for p in peers
            if p["symbol"] != omitted and positive(p["multiples"][key])
        ]
        mid = median(values) if len(values) >= 2 else None
        price = subject["price"] * mid / subject["multiples"][key] if mid else None
        base = report["scenarios"][0]["price"] if omitted else price
        report["scenarios"].append(
            dict(
                exclude=omitted,
                n=len(values),
                median=mid,
                price=price,
                change_pct=100 * (price / base - 1) if price is not None else None,
            )
        )
    return report
