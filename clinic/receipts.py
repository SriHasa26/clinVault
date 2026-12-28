from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from clinic.ledger import POLICY, canonical, digest, fingerprint
from clinic.research import RESEARCH_QUESTION


def issue(query, count, manifest, status, started):
    question = canonical(query)
    receipt = {
        "id": str(uuid4()), "query": question, "count": count,
        "dataset": fingerprint(manifest), "normalization": manifest["rule_version"],
        "policy": POLICY, "timestamp": datetime.now(timezone.utc).isoformat(),
        "duration_ms": round((perf_counter() - started) * 1000, 3),
        "decision": "released",
        "verification": status if question == canonical(RESEARCH_QUESTION) else "not_run",
        "provenance": {"engine": "DuckDB", "as_of": manifest["as_of"],
                       "date_shifted": manifest["date_shift"]["applied"]},
    }
    return {**receipt, "checksum": digest(receipt)}
