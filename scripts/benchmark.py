"""Measure the engines and the API on the published release. Prints no counts.

Starts a real server on a free local port, so timings include HTTP.

Usage: python -m scripts.benchmark --data <folder> [--out <releases folder>]
"""

from __future__ import annotations

import argparse
import socket
import statistics
import threading
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

import duckdb
import httpx
import uvicorn

from clinic.__main__ import state_dir
from clinic.api import create_app
from clinic.research import RESEARCH_QUESTION, members
from clinic.verification import current_release, load_manifest
from verify import reference


def measure(label: str, action: Callable[[], object], repeat: int, note: str = "") -> None:
    seconds = []
    for _ in range(repeat):
        started = time.perf_counter()
        action()
        seconds.append(time.perf_counter() - started)
    print(f"{label:<46} median {statistics.median(seconds) * 1000:9.1f} ms   "
          f"max {max(seconds) * 1000:9.1f} ms   n={repeat} {note}")


def outcome(response: httpx.Response) -> str:
    body = response.json()
    result = body.get("result", body)
    if "released" in result:
        return "released" if result["released"] else "refused"
    return str(response.status_code)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=state_dir() / "warehouse")
    args = parser.parse_args()
    release = current_release(args.out)
    manifest = load_manifest(release)
    as_of = date.fromisoformat(manifest["as_of"])

    print(f"date shift stage in the last run: {manifest['timings_seconds'].get('date_shift')} s")
    with duckdb.connect(str(release / "clinic.duckdb"), read_only=True) as con:
        measure("research query, SQL engine", lambda: members(con, RESEARCH_QUESTION), 20)
    measure("research query, Python reference", lambda: reference.cohort(args.data, as_of), 3)

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(
        create_app(args.out), host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)

    question = RESEARCH_QUESTION.model_dump()
    any_time = {**question, "labs": [{**question["labs"][0], "timing": "any_time"}]}
    requests = [
        ("GET /health", "GET", "/health", None),
        ("GET /summary", "GET", "/summary", None),
        ("GET /research-question", "GET", "/research-question", None),
        ("POST /query, the research question", "POST", "/query", question),
        ("POST /query, diagnosis only", "POST", "/query", {"diagnoses": ["44054006"]}),
        ("POST /query, same question without timing", "POST", "/query", any_time),
        ("POST /query, unknown code", "POST", "/query", {"diagnoses": ["999999999"]}),
        ("POST /query, injection attempt", "POST", "/query",
         {"diagnoses": ["1' OR '1'='1"]}),
    ]
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30) as client:
        for label, method, path, body in requests:
            note = outcome(client.request(method, path, json=body))
            measure(label, lambda: client.request(method, path, json=body), 20, note)
    server.should_exit = True
    thread.join(timeout=10)


if __name__ == "__main__":
    main()
