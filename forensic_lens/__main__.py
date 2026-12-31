"""Command line interface for the local verification workflow."""

from __future__ import annotations

import sys
from argparse import ArgumentParser
from pathlib import Path

from . import __version__
from .case import audit, seal, transfer
from .exercise import FIXTURES, exercise
from .report import write_reports
from .storage import checked


def parser():
    cli = ArgumentParser(
        prog="python -m forensic_lens",
        description="Verify authorized local working copies against independently retained SHA-256 checkpoints.",
    )
    cli.add_argument("--version", action="version", version=__version__)
    commands = cli.add_subparsers(dest="cmd", required=True)
    for verb, desc in (
        ("demo", "Replay the 35-record synthetic exercise"),
        ("seal", "Create a file inventory and initial receipt"),
        ("transfer", "Check the copy and record a handoff to a new custodian"),
        ("audit", "Compare an authorized copy with a pinned receipt"),
    ):
        p = commands.add_parser(verb, help=desc)
        if verb != "demo":
            p.add_argument("folder", type=Path, help="Local working copy")
        if verb in ("transfer", "audit"):
            p.add_argument("--receipt", required=True, type=Path)
            p.add_argument(
                "--pin", required=True, help="Independently retained SHA-256 of the receipt"
            )
        if verb in ("seal", "transfer"):
            p.add_argument("--actor", required=True, help="Current custodian alias")
        if verb == "seal":
            p.add_argument("--case", required=True, help="Pseudonymous case ID")
            p.add_argument(
                "--parents", type=Path, help="Optional JSON map of derivative to parent paths"
            )
        if verb == "transfer":
            p.add_argument("--to", required=True, help="New custodian alias")
        p.add_argument(
            "--out",
            required=True,
            type=Path,
            help="New path outside evidence, with an existing parent",
        )
    return cli


def main(argv=None) -> int:
    a = parser().parse_args(argv)
    try:
        if a.cmd in {"seal", "transfer"}:
            pin = (
                seal(a.folder, a.out, a.case, a.actor, a.parents)
                if a.cmd == "seal"
                else transfer(a.folder, a.receipt, a.pin, a.out, a.actor, a.to)
            )
            print("Save this SHA-256 checkpoint separately from the receipt.", file=sys.stderr)
            print(pin)
            return 0
        if a.cmd == "demo":
            root = FIXTURES
            data = exercise()
        else:
            root = checked(a.folder, directory=True)
            data = audit(root, a.receipt, a.pin)
        location = write_reports(data, a.out, root)
        s = data["summary"]
        print(
            f"{data['case_id']} | {data['status']} | {s['listed']} listed | {s['clear']} clear | {s['review']} to review"
        )
        print(f"Open {location / 'index.html'}")
        if a.cmd == "demo":
            matches = data["anchor"]["matched"] and (
                s["listed"],
                s["changed"],
                s["missing"],
                s["custody_faults"],
                s["lineage_holds"],
                s["clear"],
                s["unlisted"],
            ) == (35, 3, 1, 4, 2, 25, 0)
            print("Exercise reproduced." if matches else "Unexpected exercise result.")
            return 0 if matches else 1
        return int(data["status"] != "Clear")
    except (ValueError, OSError, RecursionError, OverflowError) as exc:
        print(f"Forensic Lens stopped. {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
