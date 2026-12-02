"""Valuation arithmetic. All balance-sheet figures and share counts are in millions."""
from dataclasses import dataclass
from datetime import date
from math import isfinite
from pathlib import Path
from statistics import median
import json


DEFAULT_CASE = Path(__file__).resolve().parents[1] / "cases" / "nexxen-adtech"
FIELDS = ("price", "shares", "debt", "nci", "cash", "investments", "gp", "unallocated")


@dataclass(frozen=True)
class Company:
    ticker: str
    name: str
    role: str
    rationale: str
    annual_filing: str
    price: float
    shares: float
    debt: float
    nci: float
    cash: float
    investments: float
    gp: float
    unallocated: float
    note: str
    locator: str
    evidence: str
    price_url: str

    @property
    def equity(self):
        return self.price * self.shares

    @property
    def adjustment(self):
        return self.debt + self.nci - self.cash - self.investments

    @property
    def enterprise(self):
        return self.equity + self.adjustment

    def multiple(self, allocate_all):
        return self.enterprise / (self.gp - self.unallocated * allocate_all)


@dataclass(frozen=True)
class Case:
    meta: dict
    issuer: Company
    peers: tuple

    @property
    def companies(self):
        return (self.issuer, *self.peers)

    def evidence(self, ticker):
        for company in self.companies:
            if company.ticker == ticker:
                return dict(ticker=ticker, name=company.name, evidence=company.evidence,
                            financial_basis=company.note, locator=company.locator,
                            source=company.annual_filing)
        raise ValueError(f"Unknown ticker {ticker!r}")


def validate(company):
    for field in FIELDS:
        value = getattr(company, field)
        if type(value) not in (int, float) or not isfinite(value) or value < 0:
            raise ValueError(f"{company.ticker}.{field}: expected a finite nonnegative number.")
    if min(company.price, company.shares, company.gp - company.unallocated) <= 0:
        raise ValueError(f"{company.ticker}: positive price, shares and denominator required.")
    if company.enterprise <= 0:
        raise ValueError(f"{company.ticker}: nonpositive EV needs analyst review.")
    if company.role == "issuer" and company.unallocated:
        raise ValueError("Supply a reconciled issuer gross profit.")


def load_case(folder=DEFAULT_CASE):
    folder = Path(folder)
    meta = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    inputs = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
    date.fromisoformat(meta["valuation_date"])
    if meta["currency"] != "USD":
        raise ValueError("Convert all case inputs to USD before loading.")
    companies = []
    for profile in meta["companies"]:
        company = Company(**profile, **inputs[profile["ticker"]])
        validate(company)
        companies.append(company)
    issuers = [c for c in companies if c.role == "issuer"]
    peers = tuple(c for c in companies if c.role == "peer")
    tickers = {c.ticker for c in companies}
    if len(issuers) != 1 or len(peers) != 4 or len(companies) != 5 or tickers != set(inputs) or len(tickers) != 5:
        raise ValueError("Expected one issuer and four uniquely identified peers with matching inputs.")
    if issuers[0].unallocated or meta["weakest_match_hypothesis"] not in {c.ticker for c in peers}:
        raise ValueError("Supply a reconciled issuer gross profit and a valid proposed exclusion.")
    return Case(meta, issuers[0], peers)


def scenarios(case):
    rows = []
    for excluded in (None, *(p.ticker for p in case.peers)):
        included = [p for p in case.peers if p.ticker != excluded]
        row = {"exclude": excluded, "included": [p.ticker for p in included]}
        for label, allocated in (("zero", False), ("full", True)):
            mult = median(p.multiple(allocated) for p in included)
            ev = mult * case.issuer.gp
            equity = ev - case.issuer.adjustment
            price = equity / case.issuer.shares
            if not rows and price == 0:
                raise ValueError("The base implied equity is zero. Relative changes are undefined.")
            delta = 0 if not rows else price / rows[0][label]["price"] - 1
            row[label] = dict(median=mult, enterprise=ev, equity=equity, price=price, change=delta)
        rows.append(row)
    return rows


def result(case, exclude=None):
    rows = scenarios(case)
    if exclude:
        rows = [r for r in rows if r["exclude"] == exclude]
        if not rows:
            raise ValueError(f"Exclusion must be one of {', '.join(p.ticker for p in case.peers)}.")
    return dict(issuer=case.issuer.ticker, valuation_date=case.meta["valuation_date"],
                currency=case.meta["currency"], reference_close=case.issuer.price,
                basis="FY gross profit; zero/full allocate 0%/100% of unallocated D&A to cost of revenue.",
                scenarios=rows)


def compact_result(case, exclude=None):
    """Small-model view. Show the requested exclusion next to its own base."""
    rows = scenarios(case)
    if exclude:
        selected = result(case, exclude)["scenarios"][0]
        base = rows[0]
        endpoints = {}
        for label in ("zero", "full"):
            target_price = selected[label]["price"]
            endpoints[label] = {
                "base_price_usd": round(base[label]["price"], 2),
                "price_after_exclusion_usd": round(target_price, 2),
                "change_percent": round(selected[label]["change"] * 100, 1),
                "other_exclusions_at_same_price": [
                    r["exclude"] for r in rows[1:] if r["exclude"] != exclude
                    and abs(r[label]["price"] - target_price) < 1e-9
                ],
            }
        peer = next(p for p in case.peers if p.ticker == exclude)
        return {"issuer": case.issuer.ticker, "date": case.meta["valuation_date"],
                "excluded_peer": exclude, "da_allocation_endpoints": endpoints,
                "excluded_peer_cost_da_allocation_uncertain": peer.unallocated > 0}
    return {
        "issuer": case.issuer.ticker,
        "date": case.meta["valuation_date"],
        "unit": "USD/share; change is percent versus all four peers at the same D&A allocation",
        "zero_da": {r["exclude"] or "BASE": {
            "price": round(r["zero"]["price"], 2), "change_pct": round(r["zero"]["change"]*100, 1)
        } for r in rows},
        "full_da": {r["exclude"] or "BASE": {
            "price": round(r["full"]["price"], 2), "change_pct": round(r["full"]["change"]*100, 1)
        } for r in rows},
    }
