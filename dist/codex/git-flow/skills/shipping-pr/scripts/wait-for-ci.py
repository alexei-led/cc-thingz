#!/usr/bin/env python3
"""Wait for checks on an explicitly pinned pull request head."""

import argparse
import json
import math
import subprocess
import sys
import time


class HeadChanged(ValueError):
    pass


def classify(data, expected):
    head = data.get("headRefOid") if isinstance(data, dict) else None
    if not isinstance(head, str) or not head:
        raise ValueError("missing PR head")
    if head != expected:
        raise HeadChanged(f"PR head changed from {expected} to {head}")
    checks = data.get("statusCheckRollup")
    if not isinstance(checks, list):
        raise ValueError("invalid check rollup")
    if not checks:
        return "no-checks", ()
    identities = []
    pending = False
    failed = False
    for check in checks:
        if not isinstance(check, dict):
            raise ValueError("invalid check")
        if "status" in check:
            name = check.get("name")
            workflow = check.get("workflowName", "")
            if not isinstance(name, str) or not name or not isinstance(workflow, str):
                raise ValueError("invalid check run identity")
            identities.append(("run", workflow, name))
            status = check["status"]
            conclusion = check.get("conclusion")
            if status in ("QUEUED", "IN_PROGRESS", "PENDING", "WAITING", "REQUESTED"):
                pending = True
            elif status == "COMPLETED" and conclusion in {
                "SUCCESS",
                "NEUTRAL",
                "SKIPPED",
            }:
                pass
            elif status == "COMPLETED" and conclusion in {
                "FAILURE",
                "CANCELLED",
                "TIMED_OUT",
                "ACTION_REQUIRED",
                "STALE",
                "STARTUP_FAILURE",
            }:
                failed = True
            else:
                raise ValueError("unknown check run state")
        elif "state" in check:
            name = check.get("context")
            if not isinstance(name, str) or not name:
                raise ValueError("invalid status context identity")
            identities.append(("context", "", name))
            state = check["state"]
            if state in {"PENDING", "EXPECTED"}:
                pending = True
            elif state == "SUCCESS":
                pass
            elif state in {"FAILURE", "ERROR"}:
                failed = True
            else:
                raise ValueError("unknown status context state")
        else:
            raise ValueError("unknown check type")
    status = "failed" if failed else "pending" if pending else "passed"
    return status, tuple(sorted(identities))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("number", type=int)
    parser.add_argument("sha")
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--interval", type=float, default=10)
    parser.add_argument(
        "--require-check",
        action="append",
        default=[],
        help="exact check name; repeat for each expected check",
    )
    args = parser.parse_args()
    required = set(args.require_check)
    if args.number <= 0 or not all(
        math.isfinite(value) and value > 0 for value in (args.timeout, args.interval)
    ):
        parser.error(
            "use a positive PR number and finite positive timeout and interval"
        )
    deadline = time.monotonic() + args.timeout
    result = "api-error"
    previous_green = ()
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            response = subprocess.run(
                [
                    "gh",
                    "pr",
                    "view",
                    str(args.number),
                    "-R",
                    args.repo,
                    "--json",
                    "headRefOid,statusCheckRollup",
                ],
                capture_output=True,
                text=True,
                timeout=remaining,
                check=True,
            )
            result, identities = classify(json.loads(response.stdout), args.sha)
        except (subprocess.SubprocessError, OSError, TypeError, ValueError) as error:
            print(f"Could not verify PR checks: {error}", file=sys.stderr)
            result = "api-error"
            identities = ()
            if isinstance(error, HeadChanged):
                break
        if result == "failed":
            break
        if result == "passed" and required.issubset(name for _, _, name in identities):
            if previous_green == identities:
                break
            previous_green = identities
        else:
            previous_green = ()
        if result == "passed":
            result = "pending"
        remaining = deadline - time.monotonic()
        if remaining <= args.interval:
            if remaining > 0:
                time.sleep(remaining)
            break
        time.sleep(args.interval)
    print(result)
    return {"passed": 0, "failed": 1, "pending": 2, "no-checks": 3, "api-error": 4}[
        result
    ]


if __name__ == "__main__":
    raise SystemExit(main())
