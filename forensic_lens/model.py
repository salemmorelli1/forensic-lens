"""Report model with independent file, custody, and declared provenance checks."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field

from . import __version__
from .storage import now


@dataclass
class Row:
    id: str
    file: str
    expected: str | None
    observed: str | None
    size: int | None
    parent: str | None = None
    expected_size: int | None = None
    group: str = "Working copy"
    source: str = "File"
    custody: str = "Valid"
    error: str = ""
    custody_error: str = ""
    head: str | None = None
    events: list[dict] = field(default_factory=list)
    note: str = ""
    content: str = ""
    finding: str = ""
    root: str | None = None
    depth: int = 0
    blocked_by: str | None = None
    lineage: str = ""

    def compare(self):
        if self.error:
            self.content = "Unreadable"
        elif self.expected is None:
            self.content = "Unlisted"
        elif self.observed is None:
            self.content = "Missing"
        elif self.observed != self.expected or (
            self.expected_size is not None and self.size != self.expected_size
        ):
            self.content = "Changed"
        else:
            self.content = "Matched"
        self.finding = (
            self.content
            if self.content != "Matched"
            else ("Custody" if self.custody != "Valid" else "Clear")
        )


def topological(parents: dict[str, str | None]) -> list[str]:
    """One declared source per item. Emit every source before any of its descendants."""
    done = set()
    result = []
    for start in parents:
        path = []
        seen = set()
        cur = start
        while cur is not None and cur not in done:
            if cur in seen:
                raise ValueError("Cycle in declared provenance")
            if cur not in parents:
                raise ValueError("Missing parent in declared provenance")
            seen.add(cur)
            path.append(cur)
            cur = parents[cur]
        result.extend(reversed(path))
        done.update(path)
    return result


def finish(
    rows: list[Row],
    *,
    case_id: str,
    mode: str,
    expected_pin: str,
    actual_pin: str,
    events: list[dict] | None = None,
    manifest_hash: str | None = None,
    issues: list[str] | None = None,
    created: str | None = None,
) -> dict:
    """A good file can still have an unreliable source. Keep both facts visible."""
    issues = list(issues or [])
    anchored = expected_pin == actual_pin
    if not anchored:
        issues.insert(
            0,
            "The reference digest differs from the supplied checkpoint. Treat the entire comparison as provisional.",
        )
    by_id = {r.id: r for r in rows}
    if len(rows) != len(by_id):
        raise ValueError("Duplicate evidence IDs")
    groups = defaultdict(list)
    for rid in topological({r.id: r.parent for r in rows}):
        r = by_id[rid]
        r.compare()
        if r.observed:
            groups[r.observed].append(r.id)
        if r.expected is None:
            r.lineage = "Unlisted"
        elif not r.parent:
            r.root = r.id
            r.lineage = "Origin"
        else:
            p = by_id[r.parent]
            r.root = p.root
            r.depth = p.depth + 1
            r.blocked_by = p.blocked_by or (
                p.id if p.finding not in {"Clear", "Reference"} else None
            )
            r.lineage = "Blocked" if r.blocked_by else "Derived"
            if r.blocked_by and r.finding == "Clear":
                r.finding = "Lineage"
        if issues and r.finding == "Clear":
            r.finding = "Reference"
    counts = Counter(r.finding for r in rows)
    duplicates = {k: sorted(v) for k, v in groups.items() if len(v) > 1}
    stats = dict(
        listed=sum(r.expected is not None for r in rows),
        matched=sum(r.content == "Matched" for r in rows),
        changed=counts["Changed"],
        missing=counts["Missing"],
        unreadable=counts["Unreadable"],
        unlisted=sum(r.expected is None for r in rows),
        custody_faults=sum(r.custody in {"Broken", "Missing"} for r in rows),
        direct=sum(r.finding not in {"Clear", "Lineage", "Reference"} for r in rows),
        lineage_holds=counts["Lineage"],
        reference_holds=counts["Reference"],
        clear=counts["Clear"],
        review=len(rows) - counts["Clear"],
        origins=sum(r.lineage == "Origin" and r.finding == "Clear" for r in rows),
        derived=sum(r.lineage == "Derived" and r.finding == "Clear" for r in rows),
        duplicate_groups=len(duplicates),
    )
    return dict(
        schema="forensic-lens/report-v1",
        version=__version__,
        case_id=case_id,
        mode=mode,
        created=created or now(),
        status="Review" if issues or stats["review"] else "Clear",
        anchor=dict(
            expected=expected_pin,
            observed=actual_pin,
            matched=anchored,
            subject="Exercise manifest" if mode == "Exercise" else "Receipt file",
        ),
        manifest_sha256=manifest_hash or actual_pin,
        issues=issues,
        events=events or [],
        summary=stats,
        duplicates=duplicates,
        rows=[asdict(row) for row in rows],
    )
