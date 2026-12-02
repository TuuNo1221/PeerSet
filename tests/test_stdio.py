"""Optional end-to-end check when the official MCP SDK is installed."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:
    ClientSession = None


@unittest.skipUnless(ClientSession, "install requirements-mcp.txt for the stdio test")
class StdioTests(unittest.TestCase):
    def test_tool_round_trip(self):
        asyncio.run(self.exchange())

    async def exchange(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(__file__).resolve().parents[1]
            params = StdioServerParameters(command=sys.executable, args=["-m", "peerset", "mcp"],
                                          cwd=str(root), env={"PEERSET_OUTPUT_DIR": folder})
            async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
                await client.initialize()
                listing = await client.list_tools()
                self.assertEqual({t.name for t in listing.tools},
                                 {"get_peer_evidence", "run_comps", "export_valuation", "sector_brief", "sector_comps","compare_equity"})

                async def call(name, **params):
                    reply = await client.call_tool(name, params)
                    self.assertFalse(reply.isError, reply)
                    return json.loads(reply.content[0].text)

                roster = await call("get_peer_evidence")
                self.assertEqual(roster["issuer"], "NEXN")
                self.assertEqual(len(roster["peers"]), 4)
                self.assertIn("sec.gov", (await call("get_peer_evidence", ticker="dv"))["source"])
                focus = await call("run_comps", exclude="dv")
                self.assertEqual(focus["da_allocation_endpoints"]["zero"]["price_after_exclusion_usd"], 11.17)
                exported = await call("export_valuation", exclude="DSP")
                for key in ("workbook", "slide"):
                    target = Path(exported[key])
                    self.assertTrue(target.is_file() and target.is_relative_to(folder))
                self.assertTrue((await client.call_tool("run_comps", {"exclude": "UNKNOWN"})).isError)
