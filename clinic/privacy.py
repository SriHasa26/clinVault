"""Pseudonyms, key handling, safe output locations and the identifier leak scan."""

import hashlib
import hmac
import os
import re
import secrets
from collections.abc import Iterable
from pathlib import Path

import duckdb

from clinic import PipelineError

MIN_GROUP = 10
MAX_SHIFT_DAYS = 365
MIN_KEY_LENGTH = 32
KEY_ENV = "CLINVAULT_KEY"
_WORD = re.compile(r"[^\W_]+(?:['\-][^\W_]+)*")


def pseudonym(key: bytes, kind: str, value: str) -> str:
    """Stable HMAC-SHA256 token. `kind` keeps patient and encounter ids apart."""
    digest = hmac.new(key, f"{kind}\x1f{value}".encode(), hashlib.sha256).hexdigest()
    return f"{kind[0].upper()}_{digest[:32]}"


def date_offset(key: bytes, patient_id: str) -> int:
    """This patient's secret date shift: 1 to MAX_SHIFT_DAYS days, either direction.

    Uses its own derived key, so offsets share nothing with the pseudonyms.
    """
    subkey = hmac.new(key, b"clinvault:date-shift:v1", hashlib.sha256).digest()
    digest = hmac.new(subkey, patient_id.encode(), hashlib.sha256).digest()
    step = int.from_bytes(digest[:8], "big") % (2 * MAX_SHIFT_DAYS)
    return step - MAX_SHIFT_DAYS if step < MAX_SHIFT_DAYS else step - MAX_SHIFT_DAYS + 1


def load_key(path: Path | None, create: bool) -> bytes:
    """Read the secret from `path`, or from the environment when `path` is None."""
    if path is None:
        key = os.environ.get(KEY_ENV, "").strip().encode()
        source = KEY_ENV
    else:
        if not path.exists():
            if not create:
                raise PipelineError(
                    f"no key file at {path}. Pass --create-key to make one, or set {KEY_ENV}")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="ascii") as handle:
                handle.write(secrets.token_hex(32))
            path.chmod(0o600)
        key = path.read_bytes().strip()
        source = "the key file"
    if len(key) < MIN_KEY_LENGTH:
        raise PipelineError(f"{source} must hold at least {MIN_KEY_LENGTH} characters")
    return key


def unsafe_reason(path: Path) -> str | None:
    """Why secrets or patient-level output should not be written to `path`."""
    resolved = path.resolve()
    synced_root = os.environ.get("OneDrive")
    if synced_root and resolved.is_relative_to(Path(synced_root).resolve()):
        return "inside a OneDrive folder"
    for folder in (resolved, *resolved.parents):
        if folder.name.lower().startswith("onedrive"):
            return "inside a OneDrive folder"
        if (folder / ".git").exists():
            return "inside a Git repository"
    return None


class IdentifierIndex:
    """Finds known patient identifiers in text without ever reporting which one."""

    def __init__(self, names: Iterable[str], codes: Iterable[str],
                 addresses: Iterable[str]) -> None:
        names = [n for n in names if n and len(n) >= 3]
        codes = [c.lower() for c in codes if c and len(c) >= 4]
        self.names = {n for n in names if _WORD.fullmatch(n)}
        self.lower_names = {n.lower() for n in self.names}
        self.codes = {c for c in codes if _WORD.fullmatch(c)}
        # Multi-word values cannot be found word by word.
        phrases = [*addresses, *(n for n in names if " " in n)]
        # Indexed by first word, so a text is only compared with plausible phrases.
        self.phrases: dict[str, set[str]] = {}
        for phrase in (p.lower() for p in phrases if p and " " in p):
            if words := _WORD.findall(phrase):
                self.phrases.setdefault(words[0], set()).add(phrase)

    def __len__(self) -> int:
        return len(self.names) + len(self.codes) + sum(map(len, self.phrases.values()))

    def find(self, text: str, match_name_case: bool = False) -> bool:
        lowered = text.lower()
        for word in _WORD.findall(text):
            folded = word.lower()
            if folded in self.codes:
                return True
            if (word in self.names) if match_name_case else (folded in self.lower_names):
                return True
            if any(phrase in lowered for phrase in self.phrases.get(folded, ())):
                return True
        return False


def scan_release(folder: Path, index: IdentifierIndex) -> dict[str, object]:
    """Fail if any identifier appears in a release. Run before publication."""
    checked = 0
    database = folder / "clinic.duckdb"
    if database.exists():
        with duckdb.connect(str(database), read_only=True) as con:
            columns = con.execute(
                "SELECT table_name, column_name, data_type FROM information_schema.columns "
                "WHERE data_type LIKE 'VARCHAR%'").fetchall()
            for table, column, data_type in columns:
                value = f'unnest("{column}")' if data_type.endswith("[]") else f'"{column}"'
                cursor = con.execute(f'SELECT DISTINCT {value} FROM "{table}"')
                while batch := cursor.fetchmany(10_000):
                    for (text,) in batch:
                        checked += 1
                        if text is not None and index.find(text):
                            raise PipelineError(f"leak scan failed: identifier in {table}.{column}")
    # Side files hold only fixed wording and numbers, so names must match case there.
    for path in sorted(folder.glob("*")):
        if path.suffix in (".csv", ".json", ".md"):
            with path.open(encoding="utf-8") as handle:
                for line in handle:
                    checked += 1
                    if index.find(line, match_name_case=True):
                        raise PipelineError(f"leak scan failed: identifier in {path.name}")
    return {"passed": True, "identifiers_checked": len(index), "values_checked": checked}
