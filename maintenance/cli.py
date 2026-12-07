"""CLI wrapper for controlled maintenance tools."""

import argparse
import asyncio
import json
from maintenance.tools import (
    create_fix,
    deploy_production,
    deploy_staging,
    get_production_status,
    get_recent_errors,
    inspect_failed_sessions,
    inspect_matching_metrics,
    rollback_deployment,
    run_test_suite,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Say Hello maintenance tools")
    parser.add_argument(
        "tool",
        choices=[
            "get_production_status",
            "get_recent_errors",
            "inspect_failed_sessions",
            "inspect_matching_metrics",
            "run_test_suite",
            "create_fix",
            "deploy_staging",
            "deploy_production",
            "rollback_deployment",
        ],
    )
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--branch", default="")
    parser.add_argument("--description", default="")
    parser.add_argument("--approved", action="store_true")
    args = parser.parse_args()

    if args.tool == "get_production_status":
        out = asyncio.run(get_production_status())
    elif args.tool == "get_recent_errors":
        out = get_recent_errors(limit=args.limit)
    elif args.tool == "inspect_failed_sessions":
        out = asyncio.run(inspect_failed_sessions(limit=args.limit))
    elif args.tool == "inspect_matching_metrics":
        out = asyncio.run(inspect_matching_metrics())
    elif args.tool == "run_test_suite":
        out = run_test_suite()
    elif args.tool == "create_fix":
        out = create_fix(args.branch, args.description)
    elif args.tool == "deploy_staging":
        out = deploy_staging()
    elif args.tool == "deploy_production":
        out = deploy_production(approved=args.approved)
    else:
        out = rollback_deployment(approved=args.approved)

    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
