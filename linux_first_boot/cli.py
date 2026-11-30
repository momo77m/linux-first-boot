"""Command-line interface for linux-first-boot."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from linux_first_boot import __version__
from linux_first_boot.detector import FirstBootReport, detect_first_boot
from linux_first_boot.recorder import DEFAULT_MARKER_PATH, record_first_boot


def _format_age(days: Optional[int]) -> str:
    if days is None:
        return "unknown"
    years, rem_days = divmod(days, 365)
    months, rem_days = divmod(rem_days, 30)
    parts: list[str] = []
    if years:
        parts.append(f"{years}y")
    if months:
        parts.append(f"{months}m")
    parts.append(f"{rem_days}d")
    return f"{days} days ({' '.join(parts)})"


def _print_human(report: FirstBootReport, show_all: bool) -> None:
    if report.first_boot is None or report.primary_source is None:
        print("Could not determine the system's first-boot date.")
        return

    local_dt = report.first_boot.astimezone()
    print(f"First boot date : {local_dt.strftime('%Y-%m-%d %H:%M:%S %Z')} (UTC: {report.first_boot.strftime('%Y-%m-%d %H:%M:%S UTC')})")
    print(f"System age      : {_format_age(report.age_days)}")
    print(f"Primary source  : {report.primary_source.source} [{report.primary_source.confidence}] - {report.primary_source.detail}")

    if report.current_boot is not None:
        cur_local = report.current_boot.astimezone()
        print(f"Current boot    : {cur_local.strftime('%Y-%m-%d %H:%M:%S %Z')}")

    if show_all and report.candidates:
        print("\nAll detected sources:")
        for item in report.candidates:
            ts = item.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")
            print(f"  - {ts}  [{item.confidence:<6}] {item.source}: {item.detail}")


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for linux-first-boot."""
    parser = argparse.ArgumentParser(
        prog="linux-first-boot",
        description="Detect, record, and report when a Linux system was first started or installed.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Show all detected timestamp sources.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output the report as JSON.",
    )
    parser.add_argument(
        "--record",
        action="store_true",
        help="Record the current timestamp as the first-boot marker if not already present.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing first-boot marker when used with --record.",
    )
    parser.add_argument(
        "--marker-file",
        type=Path,
        default=DEFAULT_MARKER_PATH,
        help=f"Path to the first-boot marker file (default: {DEFAULT_MARKER_PATH}).",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.record:
        try:
            created, path, ts = record_first_boot(marker_path=args.marker_file, force=args.force)
        except PermissionError:
            print(
                f"Permission denied writing to {args.marker_file}. Try running with sudo.",
                file=sys.stderr,
            )
            return 1
        status = "Recorded" if created else "Already recorded"
        if args.as_json:
            print(json.dumps({"status": status.lower(), "path": str(path), "first_boot_utc": ts.isoformat()}, indent=2))
        else:
            print(f"{status}: {ts.strftime('%Y-%m-%d %H:%M:%S UTC')} -> {path}")
        return 0

    report = detect_first_boot(marker_path=args.marker_file)
    if args.as_json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        _print_human(report, show_all=args.all)

    return 0 if report.first_boot is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
