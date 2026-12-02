"""Public daily market prices, SEC filings and period-matched XBRL revenue."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from math import isfinite
import json
import os
import time
from threading import Lock
from http.client import HTTPException
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

SECTORS = json.loads(Path(__file__).with_name("sectors.json").read_text("utf-8"))
FORMS = {"10-Q", "10-K", "8-K", "6-K", "20-F", "40-F", "25-NSE", "15-12B"}
TAGS = [("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
        ("us-gaap", "RevenueFromContractWithCustomerIncludingAssessedTax"),
        ("us-gaap", "Revenues"), ("us-gaap", "SalesRevenueNet"), ("ifrs-full", "Revenue")]
_sec_lock = Lock()
_next_sec_request = 0.0


def get_json(url):
    global _next_sec_request
    if url.startswith("https://data.sec.gov/"):
        with _sec_lock:
            time.sleep(max(0, _next_sec_request - time.monotonic()))
            _next_sec_request = time.monotonic() + 0.2
    agent = os.getenv("PEERSET_USER_AGENT", "PeerSet/2.0 public sector research")
    with urlopen(Request(url, headers={"User-Agent": agent, "Accept": "application/json"}), timeout=12) as response:
        return json.load(response)


def daily_prices(ticker, now, fetch):
    # Include all splits since the reviewed shares date for the valuation bridge.
    start = min(now.date() - timedelta(days=110), date(2025, 12, 31))
    epoch = int(datetime.combine(start, datetime.min.time(), timezone.utc).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d"
           f"&period1={epoch}&period2={int(now.timestamp())}&events=splits")
    data = fetch(url)["chart"]["result"][0]
    meta = data["meta"]
    if meta["symbol"].upper() != ticker or meta.get("currency") != "USD":
        raise ValueError("Quote identity or currency mismatch")
    cutoff = now.date() if (now.hour, now.minute) >= (21, 15) else now.date() - timedelta(days=1)
    by_day = {}
    for ts, close in zip(data["timestamp"], data["indicators"]["quote"][0]["close"], strict=True):
        day = datetime.fromtimestamp(ts, timezone.utc).date()
        if day <= cutoff and isinstance(close, (int, float)) and isfinite(close) and close > 0:
            by_day[day.isoformat()] = round(close, 5)
    history = sorted(by_day.items())[-68:]
    if not history:
        raise ValueError("No completed USD trading sessions")
    splits = [datetime.fromtimestamp(e["date"], timezone.utc).date().isoformat()
              for e in data.get("events", {}).get("splits", {}).values()]
    trade = meta.get("regularMarketPrice")
    traded = meta.get("regularMarketTime")
    latest = None
    if isinstance(trade,(float,int)) and isfinite(trade) and trade > 0 and isinstance(traded,int) and 0 < traded <= now.timestamp():
        latest = {"price":trade,"at":datetime.fromtimestamp(traded, timezone.utc).isoformat(timespec="seconds")}
    return {"series": history, "date": history[-1][0], "price": history[-1][1], "splits": splits, "latest":latest,
            "source": f"https://finance.yahoo.com/quote/{ticker}/history/"}


def filings(cik, today, fetch):
    url = f"https://data.sec.gov/submissions/CIK{cik:010}.json"
    doc = fetch(url)
    if int(doc["cik"]) != cik:
        raise ValueError("SEC issuer mismatch")
    recent = doc["filings"]["recent"]
    found = []
    for form, day, accession, name in zip(*(recent[k] for k in ("form","filingDate","accessionNumber","primaryDocument")), strict=True):
        if form.removesuffix("/A") in FORMS and day <= today.isoformat():
            link = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{quote(name, safe='/')}"
            found.append({"date": day, "form": form, "url": link, "accession": accession})
    return sorted(found, key=lambda f: (f["date"], f["accession"]), reverse=True)[:8]


def revenue(cik, today, fetch):
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json"
    doc = fetch(url)
    if int(doc["cik"]) != cik:
        raise ValueError("SEC issuer mismatch")
    candidates = []
    for ns, tag in TAGS:
        units = doc["facts"].get(ns, {}).get(tag, {}).get("units", {})
        for item in units.get("USD", []):
            if (not item.get("start") or item["filed"] > today.isoformat() or item["end"] > today.isoformat()
                or item.get("form","").removesuffix("/A") not in {"10-Q","10-K","20-F","6-K","40-F"}):
                continue
            duration = (date.fromisoformat(item["end"]) - date.fromisoformat(item["start"])).days + 1
            if any(lo <= duration <= hi for lo, hi in [(75,105),(165,200),(252,295),(345,380)]):
                candidates.append((item, duration, tag))
    if not candidates:
        return None
    # At a common period end prefer standalone quarter, then latest filed revision.
    end = max(item["end"] for item, _, _ in candidates)
    end_items = [r for r in candidates if r[0]["end"] == end]
    duration = min(n for _, n, _ in end_items)
    cur, _, tag = max((r for r in end_items if r[1] == duration), key=lambda r:r[0]["filed"])
    prior = [r[0] for r in candidates if r[2] == tag and abs(r[1] - duration) <= 8 and
             357 <= (date.fromisoformat(end)-date.fromisoformat(r[0]["end"])).days <= 373 and r[0]["filed"] <= cur["filed"]]
    prev = max(prior, key=lambda r:(r["filed"], r["end"])) if prior else {}
    accession = cur["accn"]
    return {"usd_m": cur["val"]/1e6, "start": cur["start"], "end": end, "filed": cur["filed"],
            "period": "Quarter" if duration <= 105 else "Half year" if duration <= 200 else "Nine months" if duration <= 295 else "Full year",
            "yoy": (cur["val"]/prev["val"]-1)*100 if prev.get("val",0)>0 else None, "tag":tag,
            "source": f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}-index.htm"}


def collect(sector, previous=None, fetch=get_json, now=None):
    now = now or datetime.now(timezone.utc)
    stamp = now.isoformat(timespec="seconds")
    old = {r["ticker"]:r for r in (previous or {}).get("companies", [])}
    roster = SECTORS[sector]

    def company(profile):
        ticker, name, cik, segment = profile
        row = dict(ticker=ticker, name=name, segment=segment, status={}, checked={})
        cached = old.get(ticker, {})
        for key, pull in [("quote", lambda: daily_prices(ticker, now, fetch)),
                          ("filings", lambda: filings(cik, now.date(), fetch)),
                          ("revenue", lambda: revenue(cik, now.date(), fetch))]:
            try:
                row[key] = pull()
                row["status"][key] = "fetched" if row[key] else "no coverage"
                row["checked"][key] = stamp
            except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError) as err:
                row[key] = cached.get(key)
                row["checked"][key] = cached.get("checked", {}).get(key)
                row["status"][key] = "cached" if row[key] else "unavailable"
                row.setdefault("errors", {})[key] = f"{type(err).__name__}: {err}"[:220]
        return row

    # Two workers, with at most one outstanding request per worker.
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(company, roster["companies"]))
    return dict(sector=sector, name=roster["name"], description=roster["description"],
                updated=stamp, companies=rows, retired=roster["retired"])
