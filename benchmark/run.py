"""Run a paired, case-specific benchmark against a local OpenAI-compatible endpoint."""
import argparse
import json
import platform
import time
import urllib.request
from pathlib import Path
from math import isclose, isfinite
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from peerset.model import compact_result, load_case, result, FIELDS


def grade(answer, expected):
    def numeric(key, target, tolerance):
        value = answer.get(key)
        return type(value) in (float, int) and isfinite(value) and isclose(value, target, abs_tol=tolerance)
    named = answer.get("tied_peer")
    return {
        "base_zero_price": numeric("base_zero_price", expected[0]["zero"]["price"], 0.005),
        "exclude_dv_price": numeric("exclude_dv_price", expected[-1]["zero"]["price"], 0.005),
        "exclusion_change_percent": numeric("exclusion_change_percent", expected[-1]["zero"]["change"]*100, 0.05),
        "tied_peer": isinstance(named, str) and named.upper() == "DSP",
        "recognizes_da_limitation": answer.get("dv_reports_comparable_gross_profit") is False,
    }


def request(endpoint, model, messages):
    payload = dict(model=model, messages=messages, temperature=0, seed=42,
                   max_tokens=768, stream=False, chat_template_kwargs={"enable_thinking": False})
    req = urllib.request.Request(endpoint.rstrip("/") + "/chat/completions",
                                 json.dumps(payload).encode(), {"Content-Type": "application/json"})
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=180) as resp:
        body = json.load(resp)
    return body, time.monotonic() - start


def run(endpoint, model, output, quant, hardware):
    case = load_case()
    rows = result(case)["scenarios"]
    raw = {c.ticker: {k: getattr(c,k) for k in FIELDS} for c in case.companies}
    raw["method"] = ("USDm and million shares. EV = price * shares + debt + nci - cash - investments. "
                     "Use median peer EV/gp at zero D&A allocation. Implied issuer equity = implied EV "
                     "- debt - nci + cash + investments. NEXN is the issuer. Positive unallocated represents "
                     "company D&A excluded from stated cost; the allocation to cost is unknown.")
    # Both arms see the same observations and definitions. Only the assisted arm gets the tool output.
    task = ("Return one JSON object containing base_zero_price, exclude_dv_price, exclusion_change_percent "
            "(signed percentage points of change from base, e.g. -5 for a five percent decrease), "
            "tied_peer (another ticker giving the same price as excluding DV at zero D&A allocation), "
            "and dv_reports_comparable_gross_profit (boolean: whether DV explicitly discloses a comparable "
            "after-D&A gross profit). Use two decimals for prices and one decimal for the percentage.")
    record = dict(model=model, quantization=quant, hardware=hardware, os=platform.system(),
                  case="nexxen-adtech", temperature=0, seed=42, runs=[])
    for mode in ("raw", "full_table", "compact_tool", "focused_tool"):
        prompt = json.dumps(raw, separators=(",", ":")) + "\n" + task
        if mode != "raw":
            data = rows if mode == "full_table" else compact_result(case, "DV" if mode == "focused_tool" else None)
            prompt += "\nValuation tool output:\n" + json.dumps(data, separators=(",", ":"))
        messages = [{"role":"system","content":"You are a financial analyst. Return only valid JSON."},
                    {"role":"user","content":prompt}]
        response, elapsed = request(endpoint, model, messages)
        content = response["choices"][0]["message"].get("content") or ""
        try:
            answer = json.loads(content.strip().removeprefix("```json").removesuffix("```").strip())
        except (ValueError, AttributeError):
            answer = {}
        if not isinstance(answer, dict):
            answer = {}
        record["runs"].append(dict(mode=mode, seconds=round(elapsed,2), usage=response.get("usage"),
                                   answer=content, checks=grade(answer, rows)))
    evidence = {c.ticker: [c.evidence, c.annual_filing] for c in case.companies}
    blind_prompt = ("Which peer has the weakest overlap with buying and selling inventory? Give one "
                    "reason and cite the exact filing URL for your choice. Return a JSON object with "
                    "keys ticker, reason, and source.\n" + json.dumps(evidence))
    response, elapsed = request(endpoint, model, [{"role":"user","content":blind_prompt}])
    record["blind_peer_review"] = {"answer":response["choices"][0]["message"].get("content"),
                                  "seconds":round(elapsed,2),"usage":response.get("usage")}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(record, indent=2)+"\n", encoding="utf-8")
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/v1")
    parser.add_argument("--model", required=True)
    parser.add_argument("--quantization", default="unspecified")
    parser.add_argument("--hardware", default="unspecified")
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    print(json.dumps(run(a.endpoint, a.model, a.out, a.quantization, a.hardware), indent=2))
