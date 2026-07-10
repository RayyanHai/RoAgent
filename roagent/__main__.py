"""CLI entrypoint: `roagent scan` (or `python -m roagent scan`)."""

from __future__ import annotations

import argparse
import json
import sys

from roagent import analyst, config, report, scanner


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="roagent",
        description="AI agent that researches the Roblox game market: charts, "
                    "revenue estimates, trends, and build-next opportunities.",
    )
    sub = parser.add_subparsers(dest="command")

    scan_p = sub.add_parser("scan", help="run a full market scan and write a report")
    scan_p.add_argument("--no-ai", action="store_true",
                        help="skip the Claude analysis pass (data-only report)")
    scan_p.add_argument("--games-per-sort", type=int, default=None,
                        help=f"games to pull per chart sort (default {config.GAMES_PER_SORT})")
    scan_p.add_argument("--json", action="store_true",
                        help="also dump the raw scan payload as JSON next to the report")
    scan_p.add_argument("--quiet", action="store_true", help="suppress streaming output")

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(0)

    print("RoAgent: scanning the Roblox front page...", file=sys.stderr)
    scan = scanner.run_scan(games_per_sort=args.games_per_sort)

    ai_markdown = None
    if not args.no_ai:
        if analyst.have_credentials():
            print("RoAgent: running AI analyst (Claude + web search)...", file=sys.stderr)
            try:
                ai_markdown = analyst.analyze(_slim_for_llm(scan), verbose=not args.quiet)
            except Exception as e:  # keep the data report even if the AI pass dies
                print(f"RoAgent: AI analysis failed ({e}); writing data-only report",
                      file=sys.stderr)
        else:
            print("RoAgent: no ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN found — "
                  "skipping AI analysis. Set one to unlock trend clustering, "
                  "revenue cross-checks and opportunity generation.", file=sys.stderr)

    content = report.build_report(scan, ai_markdown)
    path = report.write_report(content)

    if args.json:
        json_path = path.with_suffix(".json")
        json_path.write_text(json.dumps(scan, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"RoAgent: raw payload -> {json_path}", file=sys.stderr)

    print(f"\nRoAgent: report written -> {path}")


def _slim_for_llm(scan: dict) -> dict:
    """Trim the payload so token spend goes to analysis, not raw data."""
    slim = dict(scan)
    slim["games"] = [
        {k: v for k, v in g.items() if k not in ("max_players",)}
        for g in scan["games"][:60]
    ]
    return slim


if __name__ == "__main__":
    main()
