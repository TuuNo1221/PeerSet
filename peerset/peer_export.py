"""Export the displayed ticker comparison, preserving its inputs and selection evidence."""

from io import BytesIO
import json
import re
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

from .discovery import METRICS
from .export import PACKAGE, REL, SHEET, TEMPLATES, write_package, xml

STYLE = """<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF173C42"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="4"><xf xfId="0"/><xf xfId="0" fontId="1" fillId="2" applyFont="1" applyFill="1"/><xf xfId="0" numFmtId="2" applyNumberFormat="1"/><xf xfId="0" numFmtId="10" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>"""


def worksheet(rows, widths, headers):
    root = ET.Element("worksheet", xmlns=SHEET)
    cols = ET.SubElement(root, "cols")
    for i, width in enumerate(widths, 1):
        ET.SubElement(
            cols, "col", min=str(i), max=str(i), width=str(width), customWidth="1"
        )
    data = ET.SubElement(root, "sheetData")
    for i, values in enumerate(rows, 1):
        row = ET.SubElement(data, "row", r=str(i))
        for j, value in enumerate(values):
            if value is None:
                continue
            addr = chr(65 + j) + str(i)
            cell = ET.SubElement(row, "c", r=addr)
            if i in headers:
                cell.set("s", "1")
            if isinstance(value, tuple):
                expression, cache, style = value
                cell.set("s", str(style))
                if cache is None:
                    cell.set("t", "str")
                ET.SubElement(cell, "f").text = expression
                ET.SubElement(cell, "v").text = "" if cache is None else str(cache)
            elif isinstance(value, (float, int)):
                cell.set("s", "2")
                ET.SubElement(cell, "v").text = str(value)
            else:
                cell.set("t", "inlineStr")
                ET.SubElement(ET.SubElement(cell, "is"), "t").text = str(value)
    return xml(root)


def workbook(report):
    firm = report["issuer"]
    key = report["field"]
    rows = [
        ["PeerSet | " + firm["symbol"], report["checked"]],
        [
            "Role",
            "Listing",
            "Quote unit",
            "Price",
            "Selected multiple",
            "Positive multiple",
            *METRICS.values(),
        ],
    ]
    evidence = [
        [
            "Listing",
            "Company",
            "Industry",
            "Selection evidence",
            "Quote timestamp UTC",
            "Source",
        ]
    ]
    for i, c in enumerate([firm, *report["peers"]], 3):
        raw = c["multiples"].get(key)
        selected = None
        if key:
            address = chr(ord("G") + list(METRICS).index(key)) + str(i)
            selected = (f'IF(ISNUMBER({address}),{address},"")', raw, 2)
        rows.append(
            [
                "Issuer" if i == 3 else "Peer",
                c["symbol"],
                c["currency"],
                c["price"],
                selected,
                (
                    f'IF(AND(ISNUMBER(E{i}),E{i}>0),E{i},"")',
                    raw if raw and raw > 0 else None,
                    2,
                ),
                *c["multiples"].values(),
            ]
        )
        evidence.append(
            [
                c["symbol"],
                c["name"],
                c["industry"],
                c["reason"],
                c["quoted_at"],
                c["source"],
            ]
        )
    rows.extend(
        [
            [],
            [
                "Excluded listing",
                "Peer median",
                "Implied price",
                "Change from base",
                "Usable peers",
            ],
        ]
    )
    head = len(rows)
    for idx, r in enumerate(report["scenarios"]):
        line = len(rows) + 1
        cells = ",".join(
            f"F{i}"
            for i, p in enumerate(report["peers"], 4)
            if p["symbol"] != r["exclude"]
        )
        count = f"COUNT({cells})"
        rows.append(
            [
                r["exclude"] or "All selected peers",
                (f'IF({count}>=2,MEDIAN({cells}),"")', r["median"], 2),
                (
                    f'IFERROR(IF(ISNUMBER(B{line}),$D$3*B{line}/$F$3,""),"")',
                    r["price"],
                    2,
                ),
                (
                    f'IFERROR(IF(ISNUMBER(C{line}),C{line}/$C${head + 1}-1,""),"")',
                    r["change_pct"] / 100 if r["change_pct"] is not None else None,
                    3,
                ),
                (count, r["n"], 0),
            ]
        )
    rows.extend(
        [
            [],
            ["Basis", report["metric"] or "Unavailable"],
            [
                "Method",
                "Issuer price × peer median multiple ÷ issuer multiple. Edit price in D and ratios in G:I.",
            ],
            ["Coverage", report["note"]],
        ]
    )
    rows.extend(["Review", warning] for warning in report["cautions"])
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    types = ET.Element(
        "Types", xmlns="http://schemas.openxmlformats.org/package/2006/content-types"
    )
    for ext, typ in [
        ("rels", "application/vnd.openxmlformats-package.relationships+xml"),
        ("xml", "application/xml"),
    ]:
        ET.SubElement(types, "Default", Extension=ext, ContentType=typ)
    for name, typ in [
        ("workbook.xml", "sheet.main+xml"),
        ("styles.xml", "styles+xml"),
        ("worksheets/sheet1.xml", "worksheet+xml"),
        ("worksheets/sheet2.xml", "worksheet+xml"),
    ]:
        ET.SubElement(types, "Override", PartName="/xl/" + name, ContentType=mime + typ)

    def relationships(items):
        root = ET.Element("Relationships", xmlns=PACKAGE)
        for i, (kind, target) in enumerate(items, 1):
            ET.SubElement(
                root, "Relationship", Id=f"rId{i}", Type=REL + "/" + kind, Target=target
            )
        return xml(root)

    binary = BytesIO()
    with ZipFile(binary, "w", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", xml(types))
        z.writestr(
            "_rels/.rels", relationships([("officeDocument", "xl/workbook.xml")])
        )
        z.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{SHEET}" xmlns:r="{REL}"><sheets><sheet name="Comparison" sheetId="1" r:id="rId1"/><sheet name="Evidence" sheetId="2" r:id="rId2"/></sheets><calcPr fullCalcOnLoad="1"/></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            relationships(
                [
                    ("worksheet", "worksheets/sheet1.xml"),
                    ("worksheet", "worksheets/sheet2.xml"),
                    ("styles", "styles.xml"),
                ]
            ),
        )
        z.writestr("xl/styles.xml", STYLE)
        z.writestr(
            "xl/worksheets/sheet1.xml",
            worksheet(rows, [24, 35, 16, 22, 19, 20, 18, 18, 18], {1, 2, head}),
        )
        z.writestr(
            "xl/worksheets/sheet2.xml",
            worksheet(evidence, [23, 38, 34, 100, 32, 70], {1}),
        )
    return binary.getvalue()


def slide(report):
    issuer = report["issuer"]
    scenarios = report["scenarios"]
    weak = report["peers"][-1] if report["peers"] else None
    price = scenarios[0]["price"] if scenarios else None
    unit = issuer["currency"]
    values = {
        "kicker": issuer["symbol"] + "   /   TRADING COMPARABLES",
        "headline": f"Peer median implies {price:,.2f} {unit} per share"
        if price is not None
        else "Peer comparison · valuation unavailable",
        "subhead": f"{len(report['peers'])} selected peers   |   "
        + (report["metric"] or "Insufficient common multiples"),
        "reference": f"Issuer quote   {issuer['price']} {unit}",
        "rationale": weak["ticker"] + " ranked last. " + weak["reason"]
        if weak
        else "No eligible peer was found.",
        "basis": "Implied price scales the issuer quote by the peer median divided by the issuer multiple. Only positive multiples enter the median.",
        "footer": "PeerSet   |   Retrieved "
        + report["checked"][:16].replace("T", " ")
        + " UTC   |   Quote timestamps on Evidence",
        "notes": " ".join(report["cautions"])
        + " Selection evidence and sources: "
        + " ".join(c["symbol"] + " " + c["source"] for c in [issuer, *report["peers"]]),
    }
    for i in range(max(5, 1 + len(report["peers"]))):
        item = scenarios[i] if i < len(scenarios) else {}
        values[f"set{i}"] = (
            ("All peers" if not i else "Ex " + report["peers"][i - 1]["ticker"])
            if i <= len(report["peers"])
            else ""
        )
        values[f"mult{i}"] = (
            f"{item['median']:.2f}×" if item.get("median") is not None else "—"
        )
        values[f"price{i}"] = (
            f"{item['price']:,.2f}" if item.get("price") is not None else "—"
        )
    dest = BytesIO()
    with ZipFile(TEMPLATES / "slide.pptx") as template:
        updates = {}
        for file in ("ppt/slides/slide1.xml", "ppt/notesSlides/notesSlide1.xml"):
            raw = template.read(file).decode("utf-8-sig")
            if file == "ppt/slides/slide1.xml" and len(report["peers"]) == 5:
                # Keep the table inside its original frame when the fifth peer is included.
                rows = re.findall(r'<a:tr\b[^>]*>.*?</a:tr>', raw, re.DOTALL)
                extra = re.sub(r'\{\{(set|mult|price)4\}\}', r'{{\g<1>5}}', rows[-1])
                raw = raw.replace(rows[-1], rows[-1] + extra)
                raw = re.sub(r'<a:tr h="(\d+)"', lambda m: f'<a:tr h="{int(m[1]) * 6 // 7}"', raw)
            raw = raw.replace(
                "EV / gross profit", escape(report["metric"] or "Multiple")
            ).replace(
                "Implied USD / share", escape("Implied " + str(unit) + " / share")
            )
            updates[file] = re.sub(
                r"\{\{(\w+)\}\}", lambda m: escape(values[m[1]]), raw
            ).encode()
    write_package(TEMPLATES / "slide.pptx", dest, updates)
    return dest.getvalue()


def export_report(report):
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        z.writestr("comparison.xlsx", workbook(report))
        z.writestr("comparison.pptx", slide(report))
        z.writestr("snapshot.json", json.dumps(report, indent=2, allow_nan=False))
    return buf.getvalue()
