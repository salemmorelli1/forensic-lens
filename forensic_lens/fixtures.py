"""Generate a new synthetic exercise without modifying the bundled reference copy."""

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .case import START
from .exercise import ACTIONS
from .storage import canonical, sha

# Each tuple is (channel, verdict, optional 1-based parent). Reports refer to a fictional follow-up.
CASES = {
    101: [("release", 1), ("release", 1, 1), ("inventory", 1), ("retest", 1), ("owner", 1)],
    102: [("owner", 1), ("inventory", 0), ("release", 1), ("retest", 1)],
    103: [("inventory", 0), ("owner", 1), ("owner", 1, 2), ("retest", 0)],
    104: [("release", 1), ("release", 1, 1), ("inventory", 1), ("retest", 0)],
    105: [("release", 1), ("release", 1, 1), ("release", 1, 2), ("owner", 0), ("inventory", 0)],
    106: [("owner", 1), ("owner", 1, 1), ("owner", 1, 2), ("owner", 1, 1), ("retest", 0)],
    107: [("retest", 1), ("inventory", 1), ("owner", 1), ("release", 1)],
    108: [("retest", 1), ("inventory", 0), ("owner", 1), ("release", 1)],
}
NOTES = {
    "release": (
        "Build register lists the previous release.",
        "Build register lists the approved release.",
    ),
    "inventory": (
        "Inventory still shows the previous build.",
        "Inventory contains the approved build.",
    ),
    "owner": (
        "The release owner reports a pending update.",
        "The release owner reports a completed update.",
    ),
    "retest": (
        "The independent acceptance check failed.",
        "The independent acceptance check passed.",
    ),
}


def _stamp(t):
    return t.isoformat().replace("+00:00", "Z")


def _write(path, value):
    path.write_bytes((json.dumps(value, indent=2) + "\n").encode())


def generate(root: Path):
    root.mkdir(parents=True, exist_ok=False)
    for folder in ("records", "custody"):
        (root / folder).mkdir()
    seals = []
    for number, items in CASES.items():
        for i, item in enumerate(items, 1):
            channel, outcome, *args = item
            eid = f"E-{number}-{i:02d}"
            parent = f"E-{number}-{args[0]:02d}" if args else None
            instant = datetime(2026, 2, number - 100, 10, i * 6, tzinfo=timezone.utc)
            meta = dict(id=eid, ticket=f"PS-{number}", channel=channel, parent=parent)
            note = (
                NOTES[channel][outcome]
                if not args
                else f"Summary copied from {parent}. No new observation."
            )
            result = "pass" if outcome else "fail"
            payload = dict(meta, observed=_stamp(instant), result=result, note=note)
            filename = eid + ".json"
            record = root / "records" / filename
            history = root / "custody" / filename
            _write(record, payload)
            digest = sha(record.read_bytes())
            prev = START
            events = []
            for step, (action, role) in enumerate(ACTIONS, 1):
                event = dict(
                    step=step,
                    action=action,
                    role=role,
                    at=_stamp(instant + timedelta(minutes=step)),
                    id=eid,
                    sha256=digest,
                    prev=prev,
                )
                events.append(event)
                prev = sha(canonical(event))
            seals.append(dict(meta, sha256=digest, head=prev))
            # Create transparent quality faults after sealing, without touching external files.
            if eid in ("E-102-04", "E-105-01", "E-108-03"):
                record.write_bytes(record.read_bytes() + b"\n")
            if eid in ("E-104-04", "E-108-04"):
                events[-1]["at"] = _stamp(instant + timedelta(minutes=4))
            if eid not in ("E-103-01", "E-108-01"):
                _write(history, events)
            if eid == "E-108-02":
                record.unlink()
    _write(root / "manifest.json", seals)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_directory", type=Path)
    generate(p.parse_args().new_directory)
