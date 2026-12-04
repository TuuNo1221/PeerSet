from copy import deepcopy
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from peerset.discovery import Ambiguous, compare_ticker, normalize, resolve, revise_report, METRICS
from peerset.peer_export import export_report
from peerset.sector import SectorStore

NOW = datetime(2026, 12, 2, 12, tzinfo=timezone.utc)


def stock(symbol, cap, pe):
    return dict(
        symbol="NYSE:" + symbol,
        name=symbol,
        description=symbol + " Company",
        type="stock",
        typespecs=["common"],
        industry="Instruments",
        sector="Technology",
        market="america",
        currency="USD",
        market_cap_basic=cap,
        price_earnings_ttm=pe,
        price_sales_current=2,
        price_book_fq=1.5,
        close=100,
        is_primary=True,
        country="United States",
        isin="IS" + symbol,
        logoid=symbol,
        total_revenue_yoy_growth_ttm=5,
        net_margin_ttm=10,
        last_bar_update_time=NOW.timestamp(),
    )


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.issuer = stock("SUBJ", 100, 10)
        self.peers = [
            stock(sym, cap, ratio)
            for sym, cap, ratio in [
                ("ONE", 101, 10),
                ("TWO", 102, 20),
                ("THREE", 103, 30),
                ("FOUR", 104, 40),
            ]
        ]

    def compute(self, **kwargs):
        def query(payload):
            if "symbols" in payload or payload["filter"][0]["left"] == "name":
                return [self.issuer]
            return [self.issuer, *self.peers]

        return compare_ticker(
            "SUBJ", query, NOW, **{"profile": lambda s: frozenset(), **kwargs}
        )

    def test_input_and_ambiguous_listings(self):
        self.assertEqual(normalize(" 0700.hk "), "HKEX:700")
        self.assertEqual(normalize("brk-b"), "BRK.B")
        with self.assertRaises(ValueError):
            normalize("http://unknown")
        foreign = [
            dict(self.issuer, market="india", symbol=exchange + ":SUBJ")
            for exchange in ["BSE", "NSE"]
        ]
        with self.assertRaises(Ambiguous) as ambiguity:
            resolve("SUBJ", lambda _: foreign)
        self.assertEqual(len(ambiguity.exception.choices), 2)
        with self.assertRaisesRegex(ValueError, "common equity"):
            resolve("SUBJ", lambda _: [dict(self.issuer, type="fund")])

    def test_removes_duplicates_and_stale_peers_before_ranking(self):
        self.peers.extend(
            [
                dict(self.peers[0], symbol="OTHER:ONE", market_cap_basic=120),
                dict(self.peers[1], symbol="OLD:TWO", last_bar_update_time=1),
                dict(self.peers[2], symbol="NYSE:W", typespecs=["warrant"]),
            ]
        )
        report = self.compute()
        self.assertEqual(
            [p["ticker"] for p in report["peers"]], ["ONE", "TWO", "THREE", "FOUR"]
        )
        self.assertEqual(report["scenarios"][0]["price"], 250)
        self.assertEqual(report["scenarios"][-1]["price"], 200)
        self.assertAlmostEqual(report["scenarios"][-1]["change_pct"], -20)
        self.assertEqual(report["weakest"], "NYSE:FOUR")

    def test_peer_edits_reuse_snapshot_and_export_all_five(self):
        self.peers.extend([stock("FIVE", 105, 60), stock("LOSS", 106, -2)])
        original = self.compute()
        original["id"] = "first"
        symbols = original["original_symbols"]
        added = revise_report(original, symbols + ["NYSE:FIVE"])
        self.assertEqual(added["scenarios"][0]["price"], 300)
        self.assertEqual(added["original_base"]["price"], 250)
        self.assertEqual(added["weakest"], "NYSE:FIVE")
        swapped = revise_report(added, symbols[1:] + ["NYSE:LOSS"])
        self.assertEqual(swapped["scenarios"][0]["n"], 3)
        self.assertEqual(swapped["original_id"], "first")
        for key in ["field", "issuer", "checked"]:
            self.assertEqual(original[key], swapped[key])
        self.assertEqual(revise_report(swapped, symbols)["scenarios"], original["scenarios"])
        for invalid in [symbols[:3], symbols + [symbols[0]], symbols + ["NYSE:OTHER"]]:
            with self.assertRaises(ValueError):
                revise_report(original, invalid)
        with ZipFile(BytesIO(export_report(added))) as archive:
            with ZipFile(BytesIO(archive.read("comparison.pptx"))) as deck:
                slide = ET.fromstring(deck.read("ppt/slides/slide1.xml"))
                self.assertEqual(len(slide.findall(".//{*}tr")), 7)
                self.assertIn("Ex FIVE", list(slide.itertext()))
            with ZipFile(BytesIO(archive.read("comparison.xlsx"))) as book:
                sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
                self.assertIn("F8", sheet.findtext(".//{*}c[@r='B11']/{*}f"))

    def test_business_overlap_breaks_size_tie(self):
        report = self.compute(
            profile=lambda s: (
                {"robot", "sensor"} if s in ("NYSE:SUBJ", "NYSE:FOUR") else {"mining"}
            )
        )
        self.assertEqual(report["peers"][0]["ticker"], "FOUR")
        self.assertIn("robot", report["peers"][0]["reason"])

    def test_multiple_fallback_and_sparse_results(self):
        self.issuer["price_earnings_ttm"] = -2
        self.assertEqual(self.compute()["metric"], METRICS["price_sales_current"])
        self.issuer["sector"] = "Finance"
        self.assertEqual(self.compute()["metric"], METRICS["price_book_fq"])
        self.peers = self.peers[:2]
        report = self.compute()
        self.assertEqual(report["scenarios"][0]["n"], 2)
        self.assertIsNone(report["scenarios"][1]["price"])
        self.peers.clear()
        self.assertEqual(self.compute()["scenarios"], [])

    def test_pinned_excel_and_slide_match_report(self):
        with TemporaryDirectory() as folder:
            store = SectorStore(Path(folder) / "data.sqlite3")
            r = store.save_comparison(self.compute())
            self.assertEqual(store.comparison(r["id"]), r)
            update = deepcopy(r)
            update["issuer"]["price"] = 2500
            store.save_comparison(update)
            self.assertEqual(store.comparison(r["id"])["issuer"]["price"], 100)
        with ZipFile(BytesIO(export_report(r))) as archive:
            with ZipFile(BytesIO(archive.read("comparison.xlsx"))) as book:
                root = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
                cell = root.find(".//{*}c[@r='C10']")
                self.assertIn("B10", cell.findtext("{*}f"))
                self.assertAlmostEqual(float(cell.findtext("{*}v")), 250)
            with ZipFile(BytesIO(archive.read("comparison.pptx"))) as deck:
                xml = deck.read("ppt/slides/slide1.xml").decode()
                self.assertIn("250.00 USD", xml)
                self.assertNotIn("gross profit", xml)
                self.assertNotIn("{{", xml)
