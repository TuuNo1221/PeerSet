import argparse
import json
from pathlib import Path
from .model import DEFAULT_CASE, load_case, result


def main():
    parser = argparse.ArgumentParser(prog="python -m peerset")
    parser.add_argument("--case", type=Path, default=DEFAULT_CASE)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("value", help="Compute the base and exclusions")
    run.add_argument("--exclude")
    evidence = commands.add_parser("evidence", help="Show peer evidence without multiples")
    evidence.add_argument("ticker")
    export = commands.add_parser("export", help="Write Excel and PowerPoint files")
    export.add_argument("--out", type=Path, default=Path("build"))
    export.add_argument("--exclude", help="Choose the peer highlighted in the slide")
    export.add_argument("--workbook", type=Path, help="Read edited numeric inputs from an existing PeerSet workbook")
    commands.add_parser("mcp", help="Serve local tools on stdio")
    dashboard = commands.add_parser("dashboard", help="Open the live sector research dashboard")
    dashboard.add_argument("--port", type=int, default=8765)
    dashboard.add_argument("--open", action="store_true", help="Open in your browser")
    sector = commands.add_parser("sector", help="Refresh or inspect a sector snapshot")
    sector.add_argument("sector_id", choices=["adtech","cybersecurity"])
    sector.add_argument("--refresh", action="store_true")
    compare = commands.add_parser("compare", help="Find peers automatically and compare a listed equity")
    compare.add_argument("ticker")
    compare.add_argument("--out",type=Path,help="Write the Excel, slide and snapshot as a ZIP")
    args = parser.parse_args()
    try:
        if args.command == "compare":
            from .discovery import Ambiguous,compare_ticker
            from .peer_export import export_report
            try:
                report=compare_ticker(args.ticker)
            except Ambiguous as exc:
                raise ValueError(str(exc)+" "+", ".join(c["symbol"] for c in exc.choices)) from exc
            if args.out:
                args.out.parent.mkdir(parents=True,exist_ok=True)
                args.out.write_bytes(export_report(report))
            print(json.dumps(report,indent=2,allow_nan=False))
            return
        if args.command == "dashboard":
            from .dashboard import serve_dashboard
            return serve_dashboard(args.port,args.open)
        if args.command == "sector":
            from .sector import SectorStore, market_summary
            store = SectorStore()
            snap = store.refresh(args.sector_id) if args.refresh else store.read(args.sector_id)
            if not snap:
                raise ValueError("No saved sector snapshot. Run with --refresh.")
            print(json.dumps(market_summary(snap),indent=2))
            return
        case = load_case(args.case)
        if args.command == "mcp":
            from .server import serve
            serve(case)
            return
        if args.command == "export":
            from .export import apply_workbook_inputs, export_case
            if args.workbook:
                case = apply_workbook_inputs(case, args.workbook)
            data = export_case(case, args.out, args.exclude)
        elif args.command == "evidence":
            data = case.evidence(args.ticker.upper())
        else:
            data = result(case, args.exclude.upper() if args.exclude else None)
        print(json.dumps(data, indent=2, ensure_ascii=True, allow_nan=False))
    except (KeyError, ValueError, OSError, TypeError) as exc:
        parser.exit(2, f"peerset: {exc}\n")


if __name__ == "__main__":
    main()
