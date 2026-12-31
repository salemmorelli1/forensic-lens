"""Adapter for the synthetic Cyber Evidence Lab exercise, with per-item custody logs."""

from __future__ import annotations

import re
from pathlib import Path

from .case import START
from .model import Row, finish
from .storage import (
    canonical,
    checked,
    digest,
    fields,
    inventory,
    parse,
    parse_time,
    read_json_bytes,
    sha,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures_data"
PIN = "76e8d18792947554c2e410ae2e89b74a4df1e5c974197cab07adb66737329d91"
ACTIONS = (("Collect", "Intake"), ("Preserve", "Custodian"), ("Review", "Verifier"))
ID = re.compile(r"E-[0-9]{3}-[0-9]{2}\Z")
CHANNELS = ("owner", "inventory", "release", "retest")


def _validate(manifest):
    if not isinstance(manifest, list) or not manifest:
        raise ValueError("Empty exercise manifest")
    index = {}
    for s in manifest:
        fields(s, "id ticket channel parent sha256 head", "exercise manifest")
        key = s["id"]
        if not isinstance(key, str) or not ID.fullmatch(key) or key in index:
            raise ValueError("Invalid or duplicate record")
        if s["ticket"] != "PS-" + key[2:5] or s["channel"] not in CHANNELS:
            raise ValueError("Unexpected exercise source")
        digest(s["sha256"])
        digest(s["head"])
        index[key] = s
    for s in manifest:
        key = s["parent"]
        if key is None:
            continue
        if (
            not isinstance(key, str)
            or key not in index
            or any(index[key][k] != s[k] for k in ("channel", "ticket"))
        ):
            raise ValueError("Missing or conflicting exercise parent")
    return index


def _history(log, seal, observed):
    if not isinstance(log, list) or len(log) != len(ACTIONS):
        raise ValueError("Expected three custody events")
    prev = START
    last = parse_time(observed) if observed else None
    timeline = []
    for i, (e, (action, role)) in enumerate(zip(log, ACTIONS, strict=True), 1):
        fields(e, "step action role at id sha256 prev", "exercise event")
        if type(e["step"]) is not int or (e["step"], e["action"], e["role"]) != (i, action, role):
            raise ValueError(f"Unexpected sequence or role at event {i}")
        if e["id"] != seal["id"] or e["sha256"] != seal["sha256"] or e["prev"] != prev:
            raise ValueError(f"Receipt or link mismatch at event {i}")
        instant = parse_time(e["at"])
        if last and instant <= last:
            raise ValueError(f"Timestamp out of order at event {i}")
        last = instant
        prev = sha(canonical(e))
        timeline.append(
            dict(
                seq=i, action=action, actor=role, holder=role, at=e["at"], hash=prev, prev=e["prev"]
            )
        )
    if prev != seal["head"]:
        raise ValueError("Event 3 digest differs from the sealed custody head")
    return timeline


def exercise(root: Path = FIXTURES, *, created: str | None = None) -> dict:
    root = checked(root, directory=True)
    blob = read_json_bytes(root / "manifest.json")
    table = _validate(parse(blob))
    rows = []
    expected_paths = set()
    for key, s in table.items():
        path = f"records/{key}.json"
        log = f"custody/{key}.json"
        expected_paths.update([path, log])
        row = Row(
            key,
            path,
            s["sha256"],
            None,
            None,
            parent=s["parent"],
            group=s["ticket"],
            source=s["channel"].title(),
            head=s["head"],
        )
        observed = None
        try:
            data = read_json_bytes(root / path, 32768)
            row.observed = sha(data)
            row.size = len(data)
            if row.observed == row.expected:
                r = parse(data)
                fields(r, "id ticket channel parent observed result note", "exercise record")
                if any(s[k] != r[k] for k in ("id", "ticket", "channel", "parent")) or r[
                    "result"
                ] not in ("pass", "fail"):
                    raise ValueError("Exercise metadata mismatch")
                if not isinstance(r["note"], str) or len(r["note"]) > 180:
                    raise ValueError("Invalid exercise note")
                parse_time(r["observed"])
                observed = r["observed"]
                row.note = r["note"]
        except FileNotFoundError:
            pass
        except (ValueError, OSError, RecursionError):
            row.error = "Unsupported, unreadable or malformed exercise record"
        try:
            row.events = _history(parse(read_json_bytes(root / log, 32768)), s, observed)
        except FileNotFoundError:
            row.custody = "Missing"
            row.custody_error = "No custody log at " + log
        except (ValueError, OSError, RecursionError) as exc:
            row.custody = "Broken"
            row.custody_error = (
                str(exc) if isinstance(exc, ValueError) else "Cannot verify this custody log"
            )
        rows.append(row)
    for folder in ("records", "custody"):
        try:
            actual = inventory(checked(root / folder, directory=True))
        except FileNotFoundError:
            continue
        for name, obs in actual.items():
            path = folder + "/" + name
            if path not in expected_paths:
                rows.append(
                    Row(
                        path,
                        path,
                        None,
                        obs.sha256,
                        obs.size,
                        group="Extra",
                        custody="Unlisted",
                        error=obs.error or "",
                    )
                )
    return finish(
        rows,
        case_id="FL-035",
        mode="Exercise",
        expected_pin=PIN,
        actual_pin=sha(blob),
        created=created,
    )
