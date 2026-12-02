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
