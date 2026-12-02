"""Local MCP server, using the official Python SDK."""
import os
from pathlib import Path
from tempfile import mkdtemp
from .model import compact_result, result


def serve(case):
    from mcp.server.fastmcp import FastMCP
    from .export import export_case
    server = FastMCP("PeerSet")

    @server.tool()
    def sector_brief(sector: str = "adtech", refresh: bool = False) -> dict:
        """Read a compact sector brief with dated prices, revenue and filings. Choose adtech or cybersecurity. Set refresh to retrieve public data."""
        from .sector import SectorStore, market_summary
        store = SectorStore()
        snap = store.refresh(sector) if refresh else store.read(sector)
        if not snap:
            raise ValueError("No cached snapshot. Use refresh=true.")
        return market_summary(snap)

    @server.tool()
    def sector_comps(snapshot: str, exclude: str = "CRTO") -> dict:
        """Compare refreshed ad-tech closes on the reviewed FY2025 basis using a sector_brief snapshot ID."""
        from .sector import SectorStore, valuation_case
        snap = SectorStore().read("adtech",snapshot)
        if not snap:
            raise ValueError("Unknown ad-tech snapshot.")
        case = valuation_case(snap)
        return {"basis":"FY2025 shares, capital structure and gross profit", "snapshot":snapshot,
                "comparison": compact_result(case,exclude.upper())}

    @server.tool()
    def get_peer_evidence(ticker: str = "") -> dict:
        """List the issuer and peer tickers, or read one company's filing evidence."""
        if not ticker:
            return {"issuer": case.issuer.ticker, "peers": [p.ticker for p in case.peers]}
        return case.evidence(ticker.upper())

    @server.tool()
    def run_comps(exclude: str = "") -> dict:
        """Get all five scenarios, or one specific peer exclusion. Prices are USD per share."""
        return compact_result(case, exclude.upper() or None)

    @server.tool()
    def export_valuation(exclude: str = "") -> dict:
        """Write an editable workbook and one slide to a new local output directory."""
        peer = exclude.upper() or case.meta["weakest_match_hypothesis"]
        result(case, peer)
        root = Path(os.environ.get("PEERSET_OUTPUT_DIR", "build")).resolve()
        root.mkdir(parents=True, exist_ok=True)
        return export_case(case, Path(mkdtemp(prefix="valuation-", dir=root)), peer)

    server.run(transport="stdio")
