"""CLI / Windows Task Scheduler entrypoint for one daily ScriptedWebs agent run."""

from __future__ import annotations

import argparse
import json

from app.agent_runner import run_daily_agent
from app.database import init_db


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ScriptedWebs daily Instagram marketing agent.")
    parser.add_argument("--location", type=str, default=None, help="Any city/area in India (e.g. 'Pune, Maharashtra')")
    parser.add_argument("--niches", type=str, default=None, help="Comma-separated niches")
    parser.add_argument("--limit", type=int, default=3, help="Leads to discover per niche")
    parser.add_argument("--publish", action="store_true", help="Publish today's post via Instagram Graph API")
    args = parser.parse_args()

    init_db()
    niches = [n.strip() for n in args.niches.split(",")] if args.niches else None
    summary = run_daily_agent(
        location=args.location,
        niches=niches,
        leads_per_niche=args.limit,
        auto_publish=True if args.publish else None,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
