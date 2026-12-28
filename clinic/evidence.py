"""Strict projections for dashboard evidence."""
import json
from datetime import datetime, timedelta, timezone

from clinic.ledger import fingerprint, digest
from clinic.privacy import MIN_GROUP

PUBLIC = {
    "conditions.csv": "f2bf7d3ac48c8ef13ba24d3ab27eb6a2936e1ef117d458b6ac75af5dc2122203",
    "medications.csv": "24b77210359a7a68fdb040913c701d3500d7fce6902770d707160409345764c1",
    "observations.csv": "ef55fdfdb58fa4c7320bc335daba41ebde87c5891d544fac6c8d85642f5ab8d7",
    "patients.csv": "74d1c883ff5642b615709c3c5baae3772904840cd98f17317026ca424e8bfac3",
}
CHECKS = (
    "small refused", "complement refused", "difference refused",
    "race releases exactly one", "restart refuses difference", "reordered equivalent released",
    "corruption withholds answer", "SQL text rejected", "invalid operator rejected",
    "identifier redacted", "event.unknown_patient", "event.invalid_date",
    "obs.unsupported_unit", "obs.not_numeric", "row.duplicate",
)


def accounting(m):
    if {s["file"]: s["sha256"] for s in m["sources"]} != PUBLIC:
        return None
    rows = {file: {k: m["reconciliation"][file][k]
                   for k in ("source", "kept", "removed", "rejected")} for file in PUBLIC}
    if any(0 < n < MIN_GROUP for row in rows.values() for n in row.values()):
        return None
    if any(0 < n < MIN_GROUP for n in m["rules"].values()):
        return None
    return rows


def save(path, manifest, checks, refused, elapsed):
    report = dict(dataset=fingerprint(manifest), defenses=checks, refused=refused,
                  seconds=round(elapsed, 3), executed=datetime.now(timezone.utc).isoformat())
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(dict(report, checksum=digest(report))), encoding="utf8")
    temp.replace(path)


def load(path, manifest):
    try:
        if path.stat().st_size > 8192:
            raise ValueError
        obj = json.loads(path.read_text(encoding="utf8"))
        checksum = obj.pop("checksum")
        stamp = datetime.fromisoformat(obj["executed"])
        age = datetime.now(timezone.utc) - stamp
        checks = obj["defenses"]
        if (digest(obj) != checksum or set(checks) != set(CHECKS)
                or not all(type(checks[k]) is bool for k in CHECKS)
                or type(obj["refused"]) is not bool or type(obj["seconds"]) is not float
                or not 0 <= obj["seconds"] <= 86400 or age < timedelta()):
            raise ValueError
        if not manifest or obj["dataset"] != fingerprint(manifest) or age > timedelta(days=1):
            return {"state": "stale"}
        return dict(state="current", executed=stamp.astimezone(timezone.utc).isoformat(),
                    seconds=obj["seconds"], refused=obj["refused"],
                    checks=[checks[k] for k in CHECKS])
    except FileNotFoundError:
        return {"state": "missing"}
    except (ValueError, OSError, KeyError, TypeError, AttributeError, OverflowError):
        return {"state": "invalid"}
