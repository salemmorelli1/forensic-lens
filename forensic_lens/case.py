"""Versioned, hash-linked folder receipts. Each handoff creates a new file."""

from __future__ import annotations

from pathlib import Path

from .model import Row, finish, topological
from .storage import (
    MAX_FILES,
    MAX_JSON,
    canonical,
    checked,
    create_file,
    destination,
    digest,
    fields,
    inventory,
    label,
    namecheck,
    now,
    parse,
    parse_time,
    pretty,
    read_json_bytes,
    sha,
)

FORMAT = "forensic-lens/receipt-v1"
START = "0" * 64
MAX_EVENTS = 2048


def _files(manifest: dict) -> dict[str, dict]:
    fields(manifest, "case_id files", "manifest")
    label(manifest["case_id"])
    values = manifest["files"]
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_FILES:
        raise ValueError("Invalid manifest size")
    table = {}
    for row in values:
        fields(row, "file size sha256 parent", "file entry")
        key = namecheck(row["file"])
        if key in table:
            raise ValueError("Duplicate file in manifest")
        digest(row["sha256"])
        if type(row["size"]) is not int or not 0 <= row["size"] < 2**53:
            raise ValueError("Invalid file size")
        if row["parent"] is not None:
            namecheck(row["parent"])
        table[key] = row
    topological({k: v["parent"] for k, v in table.items()})
    return table


def _event(
    action: str, actor: str, holder: str, manifest_hash: str, history: list, at: str | None
) -> dict:
    body = dict(
        seq=len(history) + 1,
        action=action,
        actor=label(actor),
        holder=label(holder),
        at=at or now(),
        manifest=manifest_hash,
        prev=history[-1]["hash"] if history else START,
    )
    return {**body, "hash": sha(canonical(body))}


def history_error(events, manifest_hash: str) -> str:
    if not isinstance(events, list) or not 1 <= len(events) <= MAX_EVENTS:
        return "Missing or unsupported custody history"
    prev = START
    last = None
    holder = None
    for i, e in enumerate(events, 1):
        try:
            fields(e, "seq action actor holder at manifest prev hash", "event")
            instant = parse_time(e["at"])
            label(e["actor"])
            label(e["holder"])
            if type(e["seq"]) is not int or e["seq"] != i:
                raise ValueError("Wrong sequence number")
            if last is not None and instant <= last:
                raise ValueError("Time did not advance")
            if i == 1:
                if e["action"] != "Seal" or e["actor"] != e["holder"]:
                    raise ValueError("Invalid initial custodian")
            elif e["action"] != "Transfer" or e["actor"] != holder or e["holder"] == holder:
                raise ValueError("Transfer must start with the current holder and change custody")
            if e["manifest"] != manifest_hash:
                raise ValueError("Manifest binding changed")
            if e["prev"] != prev:
                raise ValueError("Previous link mismatch")
            if e["hash"] != sha(canonical({k: v for k, v in e.items() if k != "hash"})):
                raise ValueError("Event digest mismatch")
            prev = e["hash"]
            last = instant
            holder = e["holder"]
        except (ValueError, TypeError, OverflowError) as exc:
            return f"Event {i} · {exc}"
    return ""


def _save(path: Path, receipt: dict) -> str:
    _files(receipt["manifest"])
    error = history_error(receipt["events"], sha(canonical(receipt["manifest"])))
    if error:
        raise ValueError(error)
    raw = pretty(receipt)
    if len(raw) > MAX_JSON:
        raise ValueError("Receipt too large. Split the exercise into smaller cases")
    create_file(path, raw)
    return sha(raw)


def seal(
    folder: Path,
    output: Path,
    case_id: str,
    actor: str,
    parents: Path | None = None,
    *,
    at: str | None = None,
) -> str:
    root = checked(folder, directory=True)
    target = destination(output, root)
    label(actor)
    label(case_id)
    links = parse(read_json_bytes(parents)) if parents is not None else {}
    if not isinstance(links, dict):
        raise ValueError("Supply a JSON object mapping each derivative to one parent")
    for k, v in links.items():
        namecheck(k)
        namecheck(v)
    measured = inventory(root)
    if not measured:
        raise ValueError("Empty input tree")
    if links.keys() - measured.keys():
        raise ValueError("Unknown derivative in parent map")
    if any(x.error for x in measured.values()):
        raise ValueError("Incomplete inventory. Resolve unreadable or unsupported entries first")
    manifest = dict(
        case_id=case_id,
        files=[
            dict(file=k, size=v.size, sha256=v.sha256, parent=links.get(k))
            for k, v in measured.items()
        ],
    )
    start = _event("Seal", actor, actor, sha(canonical(manifest)), [], at)
    return _save(target, dict(schema=FORMAT, manifest=manifest, events=[start]))


def _load(path: Path):
    raw = read_json_bytes(path)
    receipt = parse(raw)
    fields(receipt, "schema manifest events", "receipt")
    if receipt["schema"] != FORMAT:
        raise ValueError("Unknown receipt format")
    table = _files(receipt["manifest"])
    binding = sha(canonical(receipt["manifest"]))
    return receipt, table, sha(raw), binding


def transfer(
    folder: Path,
    receipt: Path,
    pin: str,
    output: Path,
    actor: str,
    to: str,
    *,
    at: str | None = None,
) -> str:
    """Require a clean inventory and a valid existing receipt before recording a transfer."""
    root = checked(folder, directory=True)
    target = destination(output, root)
    data, expected, actual, binding = _load(receipt)
    if actual != digest(pin):
        raise ValueError("Receipt checkpoint mismatch")
    events = data["events"]
    error = history_error(events, binding)
    if error:
        raise ValueError(error)
    measured = inventory(root)
    if expected.keys() != measured.keys() or any(
        (v.sha256, v.size) != (expected[k]["sha256"], expected[k]["size"])
        for k, v in measured.items()
    ):
        raise ValueError("Inventory differs from receipt. Audit the copy before any handoff")
    events.append(_event("Transfer", actor, to, binding, events, at))
    return _save(target, data)


def audit(folder: Path, receipt: Path, pin: str) -> dict:
    digest(pin)
    root = checked(folder, directory=True)
    data, expected, actual, binding = _load(receipt)
    events = data["events"]
    error = history_error(events, binding)
    observed = inventory(root)
    items = []
    for key in sorted(expected.keys() | observed.keys()):
        f = expected.get(key, {})
        obs = observed.get(key)
        items.append(
            Row(
                id=key,
                file=key,
                expected=f.get("sha256"),
                expected_size=f.get("size"),
                parent=f.get("parent"),
                observed=obs.sha256 if obs else None,
                size=obs.size if obs else None,
                error=obs.error if obs and obs.error else "",
                group=data["manifest"]["case_id"],
                source="Derivative" if f.get("parent") else ("File" if f else "Extra"),
                custody=("Broken" if error else "Valid") if f else "Unlisted",
                custody_error=error if f else "",
                head=events[-1]["hash"] if f and not error else None,
            )
        )
    return finish(
        items,
        case_id=data["manifest"]["case_id"],
        mode="Folder",
        expected_pin=pin,
        actual_pin=actual,
        manifest_hash=binding,
        events=[] if error else events,
        issues=[error] if error else [],
    )
