#!/usr/bin/env python3
"""Wait for checks on an explicitly pinned pull request head."""

import argparse
import json
import math
import subprocess
import sys
import time


def classify(data, expected):
    if not isinstance(data, dict) or data.get("headRefOid") != expected:
        raise ValueError("missing or changed PR head")
    checks = data.get("statusCheckRollup")
    if not isinstance(checks, list):
        raise ValueError("invalid check rollup")
    if not checks:
        return "no-checks"
    pending = False
    failed = False
    for check in checks:
        if not isinstance(check, dict):
            raise ValueError("invalid check")
        if "status" in check:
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
    return "failed" if failed else "pending" if pending else "passed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("number", type=int)
    parser.add_argument("sha")
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--interval", type=float, default=10)
    args = parser.parse_args()
    if args.number <= 0 or not all(
        math.isfinite(value) and value > 0 for value in (args.timeout, args.interval)
    ):
        parser.error(
            "use a positive PR number and finite positive timeout and interval"
        )
    deadline = time.monotonic() + args.timeout
    result = "api-error"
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
            result = classify(json.loads(response.stdout), args.sha)
        except (subprocess.SubprocessError, OSError, TypeError, ValueError) as error:
            print(f"Could not verify PR checks: {error}", file=sys.stderr)
            result = "api-error"
            break
        if result in {"passed", "failed"}:
            break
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
