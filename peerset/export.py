"""Populate the checked-in, editable Office templates. Standard-library runtime."""
import os
import posixpath
from dataclasses import replace
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED

from .model import FIELDS, result, scenarios, validate

TEMPLATES = Path(__file__).with_name("templates")
SHEET = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships"
ET.register_namespace("x", SHEET)
ET.register_namespace("r", REL)


def q(tag):
    return f"{{{SHEET}}}{tag}"


def xml(element):
    return ET.tostring(element, encoding="utf-8", xml_declaration=True)


def apply_workbook_inputs(case, source):
    """Read analyst-entered literals from the PeerSet Inputs tab by ticker."""
    try:
        with ZipFile(source) as book:
            manifest = ET.fromstring(book.read("xl/workbook.xml"))
            refs = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
            sheet = next(s for s in manifest.iter(q("sheet")) if s.get("name") == "Inputs")
            ref = next(r for r in refs if r.get("Id") == sheet.get(f"{{{REL}}}id"))
            target = posixpath.normpath(posixpath.join("xl", ref.attrib["Target"])).lstrip("/")
            sheet = ET.fromstring(book.read(target))
            strings = []
            if "xl/sharedStrings.xml" in book.namelist():
                shared = ET.fromstring(book.read("xl/sharedStrings.xml"))
                strings = ["".join(t.text or "" for t in s.iter(q("t"))) for s in shared]
    except (BadZipFile, StopIteration, KeyError, ET.ParseError) as exc:
        raise ValueError("Expected a PeerSet .xlsx workbook with an Inputs tab.") from exc
    cells = {c.get("r"): c for c in sheet.iter(q("c"))}
    companies = []
    for row, company in enumerate(case.companies, 8):
        label = cells.get(f"B{row}")
        if label is None:
            raise ValueError(f"Inputs!B{row} must contain {company.ticker}.")
        ticker = label.findtext(q("v"), "")
        if label.get("t") == "inlineStr":
            ticker = "".join(t.text or "" for t in label.iter(q("t")))
        elif label.get("t") == "s":
            ticker = strings[int(ticker)]
        if ticker != company.ticker:
            raise ValueError(f"Inputs!B{row} must match case ticker {company.ticker}.")
        values = {}
        changes = []
        for field, col in zip(FIELDS, "CDEFGHIJ", strict=True):
            addr = f"{col}{row}"
            cell = cells.get(addr)
            if cell is None or cell.get("t", "n") != "n" or cell.find(q("f")) is not None:
                raise ValueError(f"Inputs!{addr} requires a numeric literal.")
            try:
                value = float(cell.findtext(q("v"), ""))
            except ValueError as exc:
                raise ValueError(f"Inputs!{addr} requires a numeric literal.") from exc
            previous = getattr(company, field)
            if value != previous:
                changes.append(f"{field} {previous:g} to {value:g}")
            values[field] = value
        note = company.note
        if changes:
            note = "Workbook overrides: " + ", ".join(changes) + ". Original basis: " + note
        company = replace(company, note=note, **values)
        validate(company)
        companies.append(company)
    meta = dict(case.meta)
    if any(before != after for before, after in zip(case.companies, companies, strict=True)):
        meta["workbook_overrides"] = True
    return replace(case, meta=meta, issuer=companies[0], peers=tuple(companies[1:]))


def write_package(template, dest, updates):
    with ZipFile(template) as source, ZipFile(dest, "w", ZIP_DEFLATED) as output:
        for member in source.namelist():
            output.writestr(member, updates.pop(member, None) or source.read(member))
        for member, content in updates.items():
            output.writestr(member, content)


def fill(sheet, updates):
    """Set literal values or formula caches while retaining template styles and formulas."""
    cells = {c.get("r"): c for c in sheet.iter(q("c"))}
    for address, value in updates.items():
        cell = cells[address]
        for child in list(cell):
            if child.tag != q("f"):
                cell.remove(child)
        if isinstance(value, str):
            if cell.find(q("f")) is None:
                cell.set("t", "inlineStr")
                ET.SubElement(ET.SubElement(cell, q("is")), q("t")).text = value
                continue
            cell.set("t", "str")
        else:
            cell.set("t", "n")
        ET.SubElement(cell, q("v")).text = str(value)


def workbook(case, path):
    rows = scenarios(case)
    state = [{}, {}, {}, {}]
    state[0]["B5"] = f"{case.issuer.name}  |  {case.meta['financial_period']}  |  {case.meta['valuation_date']}  |  USD"
    if case.meta.get("workbook_overrides"):
        state[0]["B5"] += "  |  Analyst sensitivity — see Evidence for revised inputs"
    state[0]["B14"] = "Reference close ($)"
    state[0]["C14"] = case.issuer.price
    urls = {}
    for i, c in enumerate(case.companies, 8):
        def putrow(sheet, cols, values):
            for col, value in zip(cols, values, strict=True):
                state[sheet][f"{col}{i}"] = value
        putrow(2, "BCDEFGHIJ", [c.ticker, *(getattr(c, k) for k in FIELDS)])
        putrow(1, "BCDEFGHI", [c.ticker,c.equity,c.adjustment,c.enterprise,c.gp,
                               c.gp-c.unallocated,c.multiple(False),c.multiple(True)])
        putrow(3, "BCDEFGH", [c.ticker,c.name,c.evidence,c.note,c.locator,"Open filing","Trading history"])
        urls[f"G{i}"] = c.annual_filing
        urls[f"H{i}"] = c.price_url
        row = rows[i-8]
        a,b = row["zero"],row["full"]
        putrow(0, "BCDEFGH", [row["exclude"] or "All four",a["median"],b["median"],
                              a["price"],b["price"],a["change"],b["change"]])
    changes = {}
    with ZipFile(TEMPLATES/"model.xlsx") as template:
        for i, values in enumerate(state, 1):
            name = f"xl/worksheets/sheet{i}.xml"
            sheet = ET.fromstring(template.read(name))
            if i == 1:
                cell = next(c for c in sheet.iter(q("c")) if c.get("r") == "C14")
                ET.SubElement(cell,q("f")).text = "Inputs!C8"
            fill(sheet, values)
            if i == 4:
                links = ET.Element(q("hyperlinks"))
                sheet.insert(list(sheet).index(sheet.find(q("sheetData")))+1,links)
                rels = ET.Element("Relationships", {"xmlns":PACKAGE})
                for j,(addr,url) in enumerate(urls.items(),1):
                    rid = f"rId{j}"
                    ET.SubElement(links,q("hyperlink"),{"ref":addr,f"{{{REL}}}id":rid})
                    ET.SubElement(rels,"Relationship",{"Id":rid,"Type":REL+"/hyperlink",
                                                       "Target":url,"TargetMode":"External"})
                changes["xl/worksheets/_rels/sheet4.xml.rels"] = xml(rels)
            changes[name] = xml(sheet)
        book = ET.fromstring(template.read("xl/workbook.xml"))
        ET.SubElement(book,q("calcPr"),{"calcMode":"auto","fullCalcOnLoad":"1"})
        changes["xl/workbook.xml"] = xml(book)
    write_package(TEMPLATES/"model.xlsx", path, changes)


def pair(a, b, pattern):
    left,right = (format(x, pattern) for x in (a,b))
    return left if left == right else left + " – " + right


def slide(case, target, path):
    rows = scenarios(case)
    row = next(r for r in rows if r["exclude"] == target)
    a,b = row["zero"],row["full"]
    peer = next(c for c in case.peers if c.ticker == target)
    implied = pair(a["price"],b["price"],".2f")
    lo, hi = sorted([a["change"], b["change"]])
    if hi < 0:
        changes = pair(-hi, -lo, ".1%").replace(" – ", " to ") + " below"
    elif lo > 0:
        changes = pair(lo, hi, ".1%").replace(" – ", " to ") + " above"
    else:
        changes = pair(lo, hi, "+.1%").replace(" – ", " to ") + " versus"
    values = {
        "kicker":f"{case.issuer.name.upper()}   /   EQUITY RESEARCH",
        "headline":f"Excluding {target} implies ${implied} per share",
        "subhead":f"{changes} the four-peer case, using {case.meta['financial_period']} gross profit.",
        "rationale":peer.evidence, "reference":f"{case.issuer.ticker} reference close   ${case.issuer.price:.2f}",
        "basis":"Ranges allocate 0% or 100% of unallocated depreciation and amortization to the cost of revenue. They show accounting sensitivity.",
        "footer":f"PeerSet   |   {case.meta['valuation_date']}   |   Closing prices with fiscal year-end capital structures   |   USD",
        "notes":"Verify Valuation!B8:H12, Build!B8:I12 and Inputs!B8:J12. The Evidence tab contains source links. "
                + " ".join(c.ticker+" "+c.annual_filing+" "+c.price_url for c in case.companies)
    }
    if not any(c.unallocated for c in case.companies):
        values["basis"] = f"Gross profit, shares and the enterprise-value bridge use {case.meta['financial_period']} financials. Prices use the displayed market date."
    if case.meta.get("workbook_overrides"):
        values["footer"] = f"PeerSet   |   {case.meta['valuation_date']} case with analyst overrides   |   Revised inputs on Evidence   |   USD"
        values["reference"] = f"{case.issuer.ticker} price input   ${case.issuer.price:.2f}"
    for i,r in enumerate(rows):
        values[f"set{i}"] = "All four peers" if not r["exclude"] else "Ex "+r["exclude"]
        values[f"mult{i}"] = pair(r["zero"]["median"],r["full"]["median"],".2f")+"×"
        values[f"price{i}"] = "$"+pair(r["zero"]["price"],r["full"]["price"],".2f")
    updates = {}
    with ZipFile(TEMPLATES/"slide.pptx") as template:
        for name in ("ppt/slides/slide1.xml","ppt/notesSlides/notesSlide1.xml"):
            raw = template.read(name).decode("utf-8-sig")
            updates[name] = re.sub(r"\{\{(\w+)\}\}",lambda match:escape(values[match[1]]),raw).encode()
    write_package(TEMPLATES/"slide.pptx",path,updates)


def export_case(case, out, exclude=None):
    target = (exclude or case.meta["weakest_match_hypothesis"]).upper()
    result(case, target)
    out = Path(out).resolve()
    out.mkdir(parents=True,exist_ok=True)
    names = ("valuation.xlsx","valuation.pptx")
    with TemporaryDirectory(dir=out) as temp:
        path = Path(temp)
        workbook(case,path/names[0])
        slide(case,target,path/names[1])
        # A locked slide on Windows must not leave a revised workbook beside an old slide.
        old_book = path / "previous.xlsx"
        if (out / names[0]).exists():
            shutil.copyfile(out / names[0], old_book)
        os.replace(path / names[0], out / names[0])
        try:
            os.replace(path / names[1], out / names[1])
        except OSError:
            if old_book.exists():
                os.replace(old_book, out / names[0])
            else:
                (out / names[0]).unlink()
            raise
    return {"workbook":str(out/names[0]),"slide":str(out/names[1]),"featured_exclusion":target}
