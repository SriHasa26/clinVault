"""Local, sensitive release history. One SQLite database per privacy domain."""
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from clinic.privacy import MIN_GROUP
from clinic.research import Query

POLICY = f"pairwise-v1-k{MIN_GROUP}"


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def canonical(query: Query) -> dict:
    result = query.model_dump()
    result["diagnoses"] = sorted(set(result["diagnoses"]))
    result["labs"] = [json.loads(lab) for lab in sorted(set(map(encode, result["labs"])))]
    return result


def fingerprint(manifest):
    return digest({k: manifest[k] for k in ("sources", "as_of", "rule_version", "date_shift")})


class Ledger:
    def __init__(self, out: Path, manifest: dict, published):
        tokens = sorted(published[0])
        self.index = {token: i for i, token in enumerate(tokens)}
        self.scope = digest([fingerprint(manifest), manifest["key_id"], POLICY, tokens])
        self.anchors = {self.mask(group) for group in published}
        folder = out.resolve() / "ledger"
        folder.mkdir(exist_ok=True)
        self.path = folder / (self.scope + ".sqlite")
        self.marker = folder.parent / (self.scope + ".initialized")
        # Exclusive creation before SQLite opens. An interrupted bootstrap fails closed.
        if not self.marker.exists() and not self.path.exists():
            try:
                self.marker.touch(exist_ok=False)
            except FileExistsError:
                return
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("CREATE TABLE history (id INTEGER PRIMARY KEY, masks TEXT, checksum TEXT)")
                self._save(db, self.anchors)

    def mask(self, group):
        return sum(1 << self.index[token] for token in set(group))

    def _save(self, db, masks):
        payload = encode(sorted(map(hex, masks)))
        db.execute("INSERT OR REPLACE INTO history VALUES (1, ?, ?)",
                   (payload, digest([self.scope, payload])))

    def allow(self, group) -> bool:
        candidate = self.mask(group)
        if not self.marker.is_file():
            raise ValueError("missing ledger marker")
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("ledger integrity")
            (payload, checksum), = db.execute("SELECT masks, checksum FROM history WHERE id=1")
            if checksum != digest([self.scope, payload]):
                raise ValueError("history integrity")
            previous = {int(value, 16) for value in json.loads(payload)}
            if not self.anchors <= previous:
                raise ValueError("missing public cohort")
            if candidate.bit_count() < MIN_GROUP:
                return False
            for other in previous:
                if any(0 < diff.bit_count() < MIN_GROUP
                       for diff in (candidate & ~other, other & ~candidate)):
                    return False
            if candidate not in previous:
                self._save(db, previous | {candidate})
            return True
