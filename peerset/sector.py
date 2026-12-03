"""Persist dated sector snapshots and feed reviewed peer inputs into the valuation engine."""
from dataclasses import replace
from contextlib import contextmanager, closing
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
from statistics import median
import sqlite3
import time
from uuid import uuid4

from .market import SECTORS, collect
from .model import Case, Company, compact_result, load_case, validate

MAGNITE_FILING = "https://www.sec.gov/Archives/edgar/data/1595974/000159597426000007/mgni-20251231.htm"


class SectorStore:
    def __init__(self, path=None):
        self.path = Path(path or os.getenv("PEERSET_SECTOR_DB", "build/sector.sqlite3")).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS snapshots
                (id TEXT PRIMARY KEY, sector TEXT, stamp TEXT, body TEXT);
                CREATE INDEX IF NOT EXISTS by_sector ON snapshots(sector, stamp);
                CREATE TABLE IF NOT EXISTS refreshes (sector TEXT PRIMARY KEY, token TEXT, started REAL);
                CREATE TABLE IF NOT EXISTS comparisons (id TEXT PRIMARY KEY, body TEXT);
            """)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            yield db

    def read(self, sector, snapshot=None):
        if sector not in SECTORS:
            raise ValueError("Unknown sector")
        with self.connect() as db:
            if snapshot:
                row = db.execute("SELECT body FROM snapshots WHERE sector=? AND id=?", (sector, snapshot)).fetchone()
            else:
                row = db.execute("SELECT body FROM snapshots WHERE sector=? ORDER BY stamp DESC, rowid DESC LIMIT 1", (sector,)).fetchone()
        return json.loads(row[0]) if row else None

    def save_comparison(self, report):
        record = dict(report,id=uuid4().hex)
        with self.connect() as db:
            db.execute("INSERT INTO comparisons VALUES (?,?)",(record["id"],json.dumps(record,allow_nan=False)))
            db.execute("DELETE FROM comparisons WHERE rowid NOT IN (SELECT rowid FROM comparisons ORDER BY rowid DESC LIMIT 50)")
        return record

    def comparison(self, identifier):
        with self.connect() as db:
            row=db.execute("SELECT body FROM comparisons WHERE id=?",(identifier,)).fetchone()
        return json.loads(row[0]) if row else None

    def desk_overview(self):
        """A local landing-page summary. Opening the menu never starts a market refresh."""
        recent = []
        symbols = set()
        with self.connect() as db:
            for (body,) in db.execute("SELECT body FROM comparisons ORDER BY rowid DESC"):
                report = json.loads(body)
                issuer = report["issuer"]
                if issuer["symbol"] in symbols:
                    continue
                symbols.add(issuer["symbol"])
                base = next(iter(report["scenarios"]), {})
                recent.append(dict(id=report["id"], symbol=issuer["symbol"], name=issuer["name"],
                                   currency=issuer["currency"], checked=report["checked"],
                                   metric=report["metric"], median=base.get("median"),
                                   implied=base.get("price"), count=len(report["peers"])))
                if len(recent) == 5:
                    break
        sectors, filings = [], {}
        for key, config in SECTORS.items():
            snap = self.read(key) or {}
            rows = snap.get("companies", [])
            dates = [row["quote"]["date"] for row in rows if row.get("quote")]
            latest = max(dates, default=None)
            returns = []
            for row in rows:
                quote = row.get("quote") or {}
                series = quote.get("series", [])
                if quote.get("date") == latest and row["status"]["quote"] == "fetched" and len(series) >= 2:
                    returns.append(100 * (series[-1][1] / series[-2][1] - 1))
                for filing in row.get("filings") or []:
                    filings[filing["url"]] = dict(ticker=row["ticker"], **filing)
            sectors.append(dict(id=key, name=config["name"], tickers=[p[0] for p in config["companies"]],
                                close=latest, priced=len(returns), median=median(returns) if returns else None))
        wire = sorted(filings.values(), key=lambda f:(f["date"],f["accession"]), reverse=True)
        return {"recent":recent,"sectors":sectors,"filings":wire[:5]}

    def refresh(self, sector, pull=collect, cooldown=60):
        old = self.read(sector)
        token = uuid4().hex
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            busy = db.execute("SELECT started FROM refreshes WHERE sector=?", (sector,)).fetchone()
            if busy and time.time() - busy[0] < 240:
                raise ValueError("A refresh is already running for this sector.")
            if old and (datetime.now(timezone.utc)-datetime.fromisoformat(old["updated"])).total_seconds() < cooldown:
                return old
            db.execute("INSERT OR REPLACE INTO refreshes VALUES(?,?,?)", (sector, token, time.time()))
        try:
            snap = pull(sector, old)
            snap["id"] = token
            snap["changes"] = differences(old, snap)
            with self.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                owner = db.execute("SELECT token FROM refreshes WHERE sector=?", (sector,)).fetchone()
                if owner != (token,):
                    raise ValueError("A newer refresh owns this sector.")
                db.execute("INSERT INTO snapshots VALUES(?,?,?,?)", (token, sector, snap["updated"], json.dumps(snap)))
                db.execute("""DELETE FROM snapshots WHERE sector=? AND id NOT IN
                              (SELECT id FROM snapshots WHERE sector=? ORDER BY stamp DESC, rowid DESC LIMIT 30)""",(sector,sector))
            return snap
        finally:
            with self.connect() as db:
                db.execute("DELETE FROM refreshes WHERE sector=? AND token=?", (sector,token))

    def history(self, sector):
        if sector not in SECTORS:
            raise ValueError("Unknown sector")
        with self.connect() as db:
            return [dict(id=r[0],updated=r[1]) for r in db.execute(
                "SELECT id,stamp FROM snapshots WHERE sector=? ORDER BY stamp DESC, rowid DESC LIMIT 30", (sector,))]


def differences(previous, current):
    if previous is None:
        return None
    old = {r["ticker"]:r for r in previous["companies"]}
    events = []
    for row in current["companies"]:
        ticker = row["ticker"]
        before = old.get(ticker, {})
        if row["status"]["quote"] == "fetched" and before.get("quote"):
            a, b = before["quote"], row["quote"]
            if a["date"] != b["date"] or a["price"] != b["price"]:
                events.append(dict(ticker=ticker, kind="close", before=a["price"], after=b["price"], date=b["date"],url=b["source"]))
        if before.get("filings") and row["status"]["filings"] == "fetched":
            seen = {f["accession"] for f in before["filings"]}
            for filing in row["filings"]:
                if filing["accession"] not in seen:
                    events.append(dict(ticker=ticker, kind="filing", **filing))
        if row["status"]["revenue"] == "fetched" and before.get("revenue"):
            a,b = before["revenue"],row["revenue"]
            if (a["end"],a["usd_m"]) != (b["end"],b["usd_m"]):
                events.append(dict(ticker=ticker,kind="revenue", date=b["end"], before=a["usd_m"],
                                   after=b["usd_m"], url=b["source"]))
    return {"since":previous["updated"], "events":events}


def market_summary(snap):
    rows = []
    for company in snap["companies"]:
        q = company["quote"] or {}
        series = q.get("series", [])
        ret = (series[-1][1] / series[-2][1] - 1) * 100 if len(series) > 1 else None
        rows.append(dict(ticker=company["ticker"], price_usd=q.get("price"), session=q.get("date"), latest_trade=q.get("latest"),
                         day_change_pct=round(ret, 2) if ret is not None else None, status=company["status"],
                         revenue=company["revenue"], latest_filing=(company["filings"] or [None])[0]))
    return dict(sector=snap["sector"], snapshot=snap["id"], checked=snap["updated"], changes=snap.get("changes"), companies=rows)


def valuation_case(snap, today=None):
    if snap["sector"] != "adtech":
        raise ValueError("Reviewed valuation inputs are available for advertising technology.")
    base = load_case()
    # Magnite gross funded debt at principal. FY25 gross profit rounded to $0.1m in earnings release.
    magnite = Company("MGNI","Magnite","peer","Supply-side and connected TV overlap.",MAGNITE_FILING,
                      1,142.964,565.5,0,553.362,0,447.3,0,
                      "Debt at gross principal including convertible notes. FY2025 inputs. Gross profit rounded to $0.1m.",
                      "10-K consolidated balance sheets, MD&A key operating metrics and Note 12.",
                      "Magnite helps publishers sell digital inventory, including connected TV. Its publisher focus covers only one side of Nexxen.",
                      "https://finance.yahoo.com/quote/MGNI/history/")
    inputs = {c.ticker:c for c in (*base.companies, magnite)}
    priced, dates = [], set()
    today = today or datetime.now(timezone.utc).date()
    for row in snap["companies"]:
        q = row["quote"]
        if row["status"]["quote"] != "fetched" or not q:
            raise ValueError(f"{row['ticker']} needs a successful price refresh.")
        day = date.fromisoformat(q["date"])
        if not 0 <= (today-day).days <= 5:
            raise ValueError(f"{row['ticker']} close is outside the five-calendar-day freshness window.")
        if any("2025-12-31" < d <= q["date"] for d in q["splits"]):
            raise ValueError(f"{row['ticker']} has a split since FY2025. Review the share basis.")
        dates.add(day)
        c = inputs[row["ticker"]]
        note = c.note
        if c.ticker == "CRTO":
            note += " July 2026 ADS conversion to ordinary shares was one for one."
        c = replace(c, price=q["price"],price_url=q["source"], note=note)
        validate(c)
        priced.append(c)
    if len(dates) != 1:
        raise ValueError("Coverage has mixed market dates. Refresh after providers align.")
    meta = dict(base.meta, valuation_date=dates.pop().isoformat(), weakest_match_hypothesis="CRTO")
    return Case(meta, priced[0], tuple(priced[1:]))


def valuation_view(snap):
    try:
        case = valuation_case(snap)
        return {"result":compact_result(case), "peers":[p.ticker for p in case.peers],
                "multiples":{c.ticker:round(c.multiple(False),2) for c in case.companies},
                "default":"CRTO","basis":"FY2025 gross profit, share count and capital structure; refreshed market close."}
    except ValueError as exc:
        return {"error":str(exc)}
