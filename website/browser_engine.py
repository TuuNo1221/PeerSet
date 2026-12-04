"""Bridge the browser market request to the same valuation and export code as the local app."""
import json
from pathlib import Path

from js import marketScan
from peerset.discovery import Ambiguous, FIELDS, compare_ticker, revise_report
from peerset.peer_export import export_report


def scan(body):
    try:
        payload = json.loads(marketScan(json.dumps({**body, "columns": FIELDS})))
        return [dict(zip(FIELDS, item["d"], strict=True), symbol=item["s"]) for item in payload["data"]]
    except Exception as exc:
        raise ValueError("The global equity screener is unavailable. Retry the comparison shortly.") from exc


def lookup(ticker):
    try:
        report = compare_ticker(ticker, query=scan, profile=lambda _: frozenset(), mapper=map)
        report["source_cautions"] = ["Browser ranking uses industry, size, financials and geography. Company profile text is unavailable."]
        report["cautions"].extend(report["source_cautions"])
        return json.dumps(report, allow_nan=False)
    except Ambiguous as exc:
        return json.dumps({"error": str(exc), "choices": exc.choices})
    except ValueError as exc:
        return json.dumps({"error": str(exc)})


def revise(raw):
    data = json.loads(raw)
    return json.dumps(revise_report(data["report"], data["symbols"]), allow_nan=False)


def download(raw):
    Path("export.zip").write_bytes(export_report(json.loads(raw)))
