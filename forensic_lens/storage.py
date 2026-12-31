"""Conservative local I/O. The caller supplies a stationary, private working tree."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

BLOCK = 1024 * 1024
MAX_JSON = 16 * BLOCK
MAX_FILES = 10_000
HEX = re.compile(r"[a-f0-9]{64}\Z")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{6})?Z\Z")
WINDOWS_RESERVED = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?\Z", re.I)


def canonical(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def pretty(value) -> bytes:
    return (
        json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False) + "\n"
    ).encode("ascii")


def sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def _unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("Duplicate key in JSON")
        out[key] = value
    return out


def _bad_float(_):
    raise ValueError("Only integers are supported in receipts")


def parse(blob: bytes):
    return json.loads(
        blob.decode("utf-8"),
        object_pairs_hook=_unique,
        parse_constant=_bad_float,
        parse_float=_bad_float,
    )


def fields(obj, expected: str, what: str):
    if not isinstance(obj, dict) or obj.keys() != set(expected.split()):
        raise ValueError(f"Invalid {what} fields")


def label(value: str) -> str:
    if not isinstance(value, str) or not LABEL.fullmatch(value):
        raise ValueError(
            "Use a short pseudonymous ID with only letters, digits, dots, dashes or underscores"
        )
    return value


def digest(value: str) -> str:
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise ValueError("Expected a 64-character lower-case SHA-256 value")
    return value


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def parse_time(value: str) -> datetime:
    if not isinstance(value, str) or not STAMP.fullmatch(value):
        raise ValueError("Expected a UTC timestamp ending in Z")
    return datetime.fromisoformat(value)


def namecheck(name: str) -> str:
    if (
        not isinstance(name, str)
        or not name
        or len(name) > 1024
        or any(
            unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} or c in '\\:*?"<>|'
            for c in name
        )
        or any(
            not p or p.endswith((" ", ".")) or WINDOWS_RESERVED.fullmatch(p)
            for p in name.split("/")
        )
    ):
        raise ValueError(
            "Unsupported relative path. Use portable file names without control characters"
        )
    return name


def linked(st: os.stat_result) -> bool:
    return stat.S_ISLNK(st.st_mode) or bool(
        getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def checked(path: Path, *, directory: bool) -> Path:
    """Reject links in the supplied path, including existing parent components."""
    if os.name == "nt" and path.anchor.startswith("\\\\"):
        raise ValueError("Use a local drive for this exercise")
    absolute = path.absolute()
    for part in (*reversed(absolute.parents), absolute):
        info = part.lstat()
        if linked(info):
            raise ValueError("Linked paths and reparse points are unsupported")
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise ValueError("Expected a regular local directory or file")
    return absolute.resolve(strict=True)


def destination(path: Path, root: Path | None = None) -> Path:
    if not path.name or path.name in {".", ".."}:
        raise ValueError("Choose a new output name")
    namecheck(path.name)
    parent = checked(path.parent, directory=True)
    if root is not None:
        # Check physical ancestors as well as lexical containment (case aliases).
        if any(p.samefile(root) for p in [parent, *parent.parents]):
            raise ValueError("Output must be outside the evidence tree")
    result = parent / path.name
    if os.path.lexists(result):
        raise ValueError("Output exists. Choose a fresh name to preserve previous results")
    return result


def create_file(path: Path, blob: bytes):
    # Exclusive creation, restrictive initial permissions on POSIX.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(blob)


def _identity(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def _read(path: Path, limit: int | None = None):
    start = path.lstat()
    if linked(start) or not stat.S_ISREG(start.st_mode):
        raise ValueError("Only ordinary files are supported")
    hasher = hashlib.sha256()
    data = bytearray()
    size = 0
    flags = (
        os.O_RDONLY
        | getattr(os, "O_BINARY", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    with os.fdopen(os.open(path, flags), "rb") as f:
        opened = os.fstat(f.fileno())
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(start, opened):
            raise ValueError("File identity changed before reading")
        while chunk := f.read(BLOCK):
            size += len(chunk)
            if limit is not None:
                if size > limit:
                    raise ValueError("JSON input exceeds the supported size")
                data.extend(chunk)
            hasher.update(chunk)
        end = os.fstat(f.fileno())
    after = path.lstat()
    if (
        linked(after)
        or _identity(opened) != _identity(end)
        or _identity(start) != _identity(after)
        or size != end.st_size
    ):
        raise ValueError("File changed during reading")
    return hasher.hexdigest(), size, bytes(data)


def read_json_bytes(path: Path, limit: int = MAX_JSON) -> bytes:
    return _read(checked(path, directory=False), limit)[2]


@dataclass(frozen=True)
class Measurement:
    sha256: str | None
    size: int | None
    error: str | None = None


def inventory(root: Path) -> dict[str, Measurement]:
    """Paths come only from local enumeration. Never open names supplied by a receipt."""
    queue = [root]
    files = {}
    keys = set()
    while queue:
        here = queue.pop()
        st = here.lstat()
        if linked(st) or not stat.S_ISDIR(st.st_mode):
            raise ValueError("Directory changed during enumeration")
        for child in sorted(here.iterdir()):
            name = namecheck(child.relative_to(root).as_posix())
            key = unicodedata.normalize("NFC", name).casefold()
            if key in keys:
                raise ValueError("Ambiguous case or Unicode spelling in tree")
            keys.add(key)
            if len(keys) > MAX_FILES:
                raise ValueError(f"Tree exceeds {MAX_FILES} entries")
            info = child.lstat()
            if linked(info) or info.st_dev != st.st_dev:
                files[name] = Measurement(
                    None, None, "Link, reparse point or mounted entry excluded"
                )
            elif stat.S_ISDIR(info.st_mode):
                queue.append(child)
            elif not stat.S_ISREG(info.st_mode):
                files[name] = Measurement(None, None, "Special file excluded")
            else:
                try:
                    h, n, _ = _read(child)
                    files[name] = Measurement(h, n)
                except (ValueError, OSError):
                    files[name] = Measurement(None, None, "Unreadable or changed during reading")
        if _identity(st) != _identity(here.lstat()):
            raise ValueError("Directory changed during enumeration")
    return dict(sorted(files.items()))
