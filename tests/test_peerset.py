import json
from pathlib import Path
from shutil import copytree
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from peerset.export import apply_workbook_inputs, export_case, q, write_package, xml
from peerset.model import compact_result, DEFAULT_CASE, load_case, result, scenarios


class CaseTests(unittest.TestCase):
    def setUp(self):
        self.case = load_case()

    def test_independent_equity_bridge(self):
        # PUBM and DV are the middle two at both D&A endpoints.
        pubm = (9.78 * 46.887 - 145.518) / 179.841
        dv_enterprise = 11.02 * 161.9 - 259.038
        base, *_, ex_dv = scenarios(self.case)
        for label, denominator in [("zero", 614.792), ("full", 558.213)]:
            expected = (((pubm + dv_enterprise / denominator) / 2)
                        * 258.889 + 133.308 + 45) / 56.284083
            self.assertAlmostEqual(base[label]["price"], expected)
            self.assertAlmostEqual(ex_dv[label]["price"], 11.174354160027134)
            self.assertAlmostEqual(ex_dv[label]["change"], 11.174354160027134 / expected - 1)
        self.assertEqual({r["exclude"] for r in scenarios(self.case)}, {None, "PUBM", "DSP", "CRTO", "DV"})

    def test_focused_view_and_evidence(self):
        focus = compact_result(self.case, "DV")
        self.assertTrue(focus["excluded_peer_cost_da_allocation_uncertain"])
        for key in ("zero", "full"):
            self.assertEqual(focus["da_allocation_endpoints"][key]["other_exclusions_at_same_price"], ["DSP"])
        self.assertIn("sec.gov", self.case.evidence("DV")["source"])
        with self.assertRaises(ValueError):
            result(self.case, "NEXN")

    def test_replace_peer_and_validate_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "new-case"
            copytree(DEFAULT_CASE, path)
            meta = json.loads((path / "case.json").read_text("utf-8"))
            data = json.loads((path / "inputs.json").read_text("utf-8"))
            meta["companies"][-1]["ticker"] = "TEST"
            meta["weakest_match_hypothesis"] = "TEST"
            data["TEST"] = data.pop("DV")
            (path / "case.json").write_text(json.dumps(meta), encoding="utf-8")
            (path / "inputs.json").write_text(json.dumps(data), encoding="utf-8")
            case = load_case(path)
            self.assertEqual(scenarios(case)[-1]["exclude"], "TEST")
            data["TEST"]["unallocated"] = data["TEST"]["gp"]
            (path / "inputs.json").write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "denominator"):
                load_case(path)

    def test_excel_formulas_slide_and_edited_workbook(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            files = export_case(self.case, path)
            self.assertEqual(apply_workbook_inputs(self.case, files["workbook"]), self.case)
            with ZipFile(files["workbook"]) as book:
                val = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
                cells = {c.get("r"): c for c in val.iter(q("c"))}
                for index, row in enumerate(scenarios(self.case), 8):
                    for col, endpoint in [("E", "zero"), ("F", "full")]:
                        cell = cells[f"{col}{index}"]
                        self.assertIsNotNone(cell.find(q("f")))
                        self.assertAlmostEqual(float(cell.findtext(q("v"))), row[endpoint]["price"])
                inputs_name = "xl/worksheets/sheet3.xml"
                inputs = ET.fromstring(book.read(inputs_name))
                links = ET.fromstring(book.read("xl/worksheets/_rels/sheet4.xml.rels"))
                self.assertEqual(len(links), 10)
            cell = next(c for c in inputs.iter(q("c")) if c.get("r") == "C10")
            cell.find(q("v")).text = "6.5"
            changed = path / "edited.xlsx"
            write_package(files["workbook"], changed, {inputs_name: xml(inputs)})
            revised = apply_workbook_inputs(self.case, changed)
            self.assertEqual(revised.peers[1].price, 6.5)
            self.assertIn("price 10.86 to 6.5", revised.peers[1].note)
            new = export_case(revised, path / "revised")
            row = result(revised, "DV")["scenarios"][0]
            self.assertNotAlmostEqual(row["zero"]["price"], 11.174354160027134)
            with ZipFile(new["slide"]) as deck:
                slide = deck.read("ppt/slides/slide1.xml").decode()
                self.assertIn(f'${row["zero"]["price"]:.2f} per share', slide)
                self.assertNotIn("{{", slide)
                self.assertIn("<a:tbl", slide)


if __name__ == "__main__":
    unittest.main()
