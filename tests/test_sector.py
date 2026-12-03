from copy import deepcopy
from datetime import date, datetime, timezone
from pathlib import Path
import tempfile
import unittest

from peerset.market import SECTORS, collect, daily_prices, revenue
from peerset.sector import SectorStore, differences, market_summary, valuation_case

NOW = datetime(2026, 12, 2, 14, tzinfo=timezone.utc)


def timestamp(day):
    return int(datetime.fromisoformat(day+"T14:30:00+00:00").timestamp())


def sample(sector, previous=None):
    rows = []
    for ticker, name, _, segment in SECTORS[sector]["companies"]:
        q = {"price":20, "date":"2026-12-01", "source":"https://example.com/prices",
             "series":[["2026-11-30",19],["2026-12-01",20]], "splits":[]}
        rows.append(dict(ticker=ticker,name=name,segment=segment,quote=q,filings=[],revenue=None,
                         status={"quote":"fetched","filings":"no coverage","revenue":"no coverage"},
                         checked={"quote":NOW.isoformat()}))
    return {"sector":sector,"companies":rows,"updated":NOW.isoformat()}


class SectorTests(unittest.TestCase):
    def test_menu_uses_saved_comparisons_and_aligned_sector_returns(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SectorStore(Path(tmp) / "desk.sqlite3")
            menu = store.desk_overview()
            self.assertEqual(menu["recent"], [])
            self.assertEqual(menu["filings"], [])
            self.assertEqual({s["id"] for s in menu["sectors"]}, set(SECTORS))
            self.assertTrue(all(s["median"] is None for s in menu["sectors"]))

            report = dict(issuer=dict(symbol="TEST", name="Example", currency="USD"),
                          checked=NOW.isoformat(), metric="P/E", scenarios=[], peers=[])
            store.save_comparison(report)
            latest = store.save_comparison(dict(report, scenarios=[dict(price=24, median=12)]))

            def watchlist(sector, previous):
                snap = sample(sector)
                rows = snap["companies"]
                rows[0]["status"]["quote"] = "cached"
                rows[1]["quote"]["date"] = "2026-11-30"
                filing = dict(url="https://example.com/filing", accession="1",
                              form="10-Q", date="2026-12-01")
                rows[0]["filings"] = [filing, filing]
                return snap

            store.refresh("adtech", watchlist)
            menu = store.desk_overview()
            self.assertEqual([r["id"] for r in menu["recent"]], [latest["id"]])
            self.assertEqual(menu["recent"][0]["implied"], 24)
            card = next(s for s in menu["sectors"] if s["id"] == "adtech")
            self.assertEqual((card["close"], card["priced"]), ("2026-12-01", 3))
            self.assertAlmostEqual(card["median"], 100 * (20 / 19 - 1))
            self.assertEqual([f["accession"] for f in menu["filings"]], ["1"])

    def test_completed_close_and_latest_trade_have_separate_clocks(self):
        data = {"chart":{"result":[{"meta":{"symbol":"PUBM","currency":"USD","regularMarketPrice":25,
                          "regularMarketTime":int(NOW.timestamp())},
                    "timestamp":[timestamp("2026-12-01"),timestamp("2026-12-02")],
                    "indicators":{"quote":[{"close":[20,25]}]}}]}}
        prices = daily_prices("PUBM",NOW,lambda url:data)
        self.assertEqual((prices["date"],prices["price"]),("2026-12-01",20))
        self.assertEqual(prices["latest"]["price"],25)
        with self.assertRaises(ValueError):
            daily_prices("NEXN",NOW,lambda url:data)

    def test_quarter_yoy_does_not_compare_ytd_or_use_future_revision(self):
        def fact(start,end,filed,val):
            return dict(start=start,end=end,filed=filed,val=val,form="10-Q",accn="0001-26-000002")
        values=[fact("2026-01-01","2026-09-30","2026-11-01",500),
                fact("2026-07-01","2026-09-30","2026-11-01",120),
                fact("2025-07-01","2025-09-30","2026-11-01",100),
                fact("2026-07-01","2026-09-30","2026-12-03",200)]
        doc={"cik":1,"facts":{"us-gaap":{"Revenues":{"units":{"USD":values}}}}}
        r=revenue(1,NOW.date(),lambda url:doc)
        self.assertEqual(r["period"],"Quarter")
        self.assertAlmostEqual(r["yoy"],20)

    def test_provider_failure_preserves_precise_source_state(self):
        def offline(url):
            raise OSError("offline")
        snap=collect("adtech",sample("adtech"),offline,NOW)
        self.assertEqual(snap["companies"][0]["status"]["quote"],"cached")
        self.assertEqual(snap["companies"][0]["status"]["revenue"],"unavailable")
        with self.assertRaisesRegex(ValueError,"successful price"):
            valuation_case(snap,today=NOW.date())

    def test_active_roster_and_export_quality_rules(self):
        snap=sample("adtech")
        case=valuation_case(snap,today=NOW.date())
        self.assertEqual([p.ticker for p in case.peers],["PUBM","DSP","CRTO","MGNI"])
        with self.assertRaisesRegex(ValueError,"freshness"):
            valuation_case(snap,today=date(2026,12,15))
        snap["companies"][1]["quote"]["date"]="2026-11-30"
        with self.assertRaisesRegex(ValueError,"mixed market dates"):
            valuation_case(snap,today=NOW.date())
        snap["companies"][1]["quote"]["splits"]=["2026-06-10"]
        with self.assertRaisesRegex(ValueError,"split"):
            valuation_case(snap,today=NOW.date())

    def test_pinned_snapshots_and_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=SectorStore(Path(tmp)/"desk.sqlite3")
            first=store.refresh("adtech",sample,cooldown=-float("inf"))
            def update(sector,old):
                new=deepcopy(old)
                new["companies"][0]["quote"]["price"]=21
                return new
            second=store.refresh("adtech",update,cooldown=-float("inf"))
            self.assertEqual(store.read("adtech",first["id"])["companies"][0]["quote"]["price"],20)
            self.assertEqual(store.history("adtech")[0]["id"],second["id"])
            delta=second["changes"]["events"][0]
            self.assertEqual((delta["ticker"],delta["before"],delta["after"]),("NEXN",20,21))
            self.assertEqual(market_summary(second)["snapshot"],second["id"])
            self.assertIsNone(store.read("cybersecurity",second["id"]))
