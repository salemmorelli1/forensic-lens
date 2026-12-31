"""Portable reports. No file contents from folder audits are embedded."""

from __future__ import annotations

from pathlib import Path

from .storage import canonical, create_file, destination, pretty, sha

UI = Path(__file__).resolve().parent / "ui"


def render(data: dict) -> bytes:
    # Escape HTML-sensitive characters even in the non-executable JSON data element.
    embedded = (
        canonical(data)
        .decode("ascii")
        .replace("&", r"\u0026")
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
    )
    template = (UI / "index.html").read_text(encoding="utf-8")
    html = (
        template.replace("/*%%STYLE%%*/", (UI / "style.css").read_text(encoding="utf-8"))
        .replace("/*%%APP%%*/", (UI / "app.js").read_text(encoding="utf-8"))
        .replace("%%DATA%%", embedded)
    )
    return html.encode("utf-8")


def brief(data: dict) -> bytes:
    s = data["summary"]
    anchor = data["anchor"]
    out = [
        f"FORENSIC LENS    /    {data['case_id']}    /    {data['status'].upper()}",
        f"{data['mode']}   |   {data['created']}   |   engine {data['version']}",
        "",
        f"{s['listed']} listed files, {s['matched']} matched by content, {s['clear']} clear across all checks.",
        f"{s['changed']} changed, {s['missing']} missing, {s['unreadable']} unreadable, {s['unlisted']} unlisted.",
        f"{s['custody_faults']} items with custody faults, {s['lineage_holds']} additional lineage holds.",
        f"{s['duplicate_groups']} groups of identical measured content. Counts by check may overlap.",
        "",
        f"{anchor['subject']}    |    {'matched' if anchor['matched'] else 'MISMATCH'}",
        f"Expected  {anchor['expected']}",
        f"Observed  {anchor['observed']}",
        *data["issues"],
        "",
        f"REVIEW QUEUE    /    {s['review']} item(s)",
    ]
    for row in data["rows"]:
        if row["finding"] == "Clear":
            continue
        out.extend(
            [
                "",
                f"[{row['finding']}] {row['file']}",
                f"Content {row['content']}   |   Custody {row['custody']}   |   Provenance {row['lineage']}",
                f"Expected  {row['expected'] or '—'}",
                f"Observed  {row['observed'] or '—'}",
            ]
        )
        if row["blocked_by"]:
            out.append("Check source " + row["blocked_by"])
        out.extend(v for v in [row["error"], row["custody_error"]] if v)
    out.extend(
        [
            "",
            "NEXT STEPS",
            (
                "Preserve the working copy. Confirm the external checkpoint and resolve flagged records with the custodian."
                if data["status"] == "Review"
                else "Keep the receipt and its independent checkpoint for the next audit."
            ),
            "Checks concern file bytes and recorded claims. Identity, intent, and legal admissibility remain outside this report.",
            "Keep the report private. Paths, labels and hashes may disclose sensitive information.",
        ]
    )
    return ("\n".join(out) + "\n").encode("utf-8")


def write_reports(data: dict, out: Path, root: Path) -> Path:
    folder = destination(out, root)
    files = {"report.json": pretty(data), "brief.txt": brief(data), "index.html": render(data)}
    folder.mkdir(mode=0o700)
    for name, raw in files.items():
        create_file(folder / name, raw)
    listing = "".join(f"{sha(raw)}  {name}\n" for name, raw in files.items())
    create_file(folder / "SHA256SUMS.txt", listing.encode("ascii"))
    return folder
