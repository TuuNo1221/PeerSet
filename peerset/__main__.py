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
    args = parser.parse_args()
    try:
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
