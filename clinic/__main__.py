"""Command line: python -m clinic run | verify | serve"""

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from clinic import PipelineError
from clinic.pipeline import RunConfig, RunResult, run_pipeline
from clinic.privacy import KEY_ENV, load_key, unsafe_reason
from clinic.verification import run_verification


def state_dir() -> Path:
    """Default home for the key and the output: local, never synced, outside the repo."""
    base = os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share"
    return Path(base) / "clinvault"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clinic", description="ClinVault clinical data pipeline")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="isolated verification and adversarial lab")
    demo.add_argument("--data", type=Path, default=Path("../coherent-clinical-data-csv"))
    run = commands.add_parser("run", help="clean, de-identify and publish a data folder")
    verify = commands.add_parser("verify", help="check a release against the reference engine")
    serve = commands.add_parser("serve", help="serve aggregate answers over HTTP")
    for command in (run, verify, serve):
        command.add_argument("--out", type=Path, default=state_dir() / "warehouse",
                             help="folder holding the published releases")
    for command in (run, verify):
        command.add_argument("--data", type=Path, required=True,
                             help="folder with the four CSV files")
        command.add_argument("--key-file", type=Path,
                             help=f"secret (default: {KEY_ENV}, else a local key file)")
    serve.add_argument("--host", default="127.0.0.1", help="local only by default")
    serve.add_argument("--port", type=int, default=8000)
    run.add_argument("--create-key", action="store_true", help="create the key file if absent")
    run.add_argument("--no-date-shift", action="store_true",
                     help="keep exact event dates (more revealing)")
    run.add_argument("--as-of", type=date.fromisoformat, default=date.today(),
                     help="dates after this are impossible (YYYY-MM-DD, default today)")
    run.add_argument("--memory-limit", default="1500MB")
    run.add_argument("--threads", type=int, default=4)
    run.add_argument("--allow-unsafe-location", action="store_true",
                     help="permit a key or output inside OneDrive or a Git repository")
    return parser


def _key(args: argparse.Namespace, create: bool) -> bytes:
    """Resolve the secret, refusing unsafe places for it unless explicitly allowed."""
    key_file = args.key_file
    if key_file is None and not os.environ.get(KEY_ENV):
        key_file = state_dir() / "pseudonym.key"
    if not getattr(args, "allow_unsafe_location", False) and args.command == "run":
        for label, path in (("output folder", args.out), ("key file", key_file)):
            if path and (reason := unsafe_reason(path)):
                raise PipelineError(f"the {label} is {reason}. Choose another path, "
                                    "or pass --allow-unsafe-location")
    return load_key(key_file, create)


def _run(args: argparse.Namespace) -> None:
    key = _key(args, args.create_key)
    if reason := unsafe_reason(args.data):
        print(f"warning: the source data folder is {reason}", file=sys.stderr)
    _summarise(run_pipeline(RunConfig(
        args.data, args.out, key, args.as_of, args.memory_limit, args.threads,
        shift_dates=not args.no_date_shift)))


def _verify(args: argparse.Namespace) -> int:
    report = run_verification(args.out, args.data, _key(args, create=False))

    def difference(count: int) -> str:
        return "<10" if 0 < count < 10 else str(count)

    for label, agreement, good, bad in (
        ("SQL engine vs independent reference", report.against_reference,
         "engines agree", "ENGINES DISAGREE"),
        ("shifted vs unshifted", report.shift_effect,
         "membership unchanged", "SHIFTING CHANGED MEMBERSHIP"),
    ):
        outcome = good if agreement.agreed else (
            f"{bad}: {difference(len(agreement.only_primary))} only in the release, "
            f"{difference(len(agreement.only_reference))} only in the other")
        print(f"{label}: {outcome}")
    answer = report.count if report.count is not None else "refused (fewer than 10 patients)"
    print(f"research answer: {answer}")
    print("seconds:", ", ".join(f"{k} {v}" for k, v in report.seconds.items()))
    return 0 if report.agreed and report.invariant else 3


def _serve(args: argparse.Namespace) -> None:
    import uvicorn

    from clinic.api import create_app

    hosts = ["127.0.0.1", "localhost"]
    if args.host not in hosts:
        print("warning: the API has no login. Anyone who can reach it can query it.",
              file=sys.stderr)
        hosts.append(args.host)
    uvicorn.run(create_app(args.out, allowed_hosts=hosts), host=args.host, port=args.port)


def _summarise(result: RunResult) -> None:
    manifest = result.manifest
    print(f"published: {result.release_dir}")
    print(f"as of: {manifest['as_of']}")
    print(f"\n{'file':<18}{'source':>10}{'kept':>10}{'rejected':>10}{'removed':>9}")
    for name, c in manifest["reconciliation"].items():
        print(f"{name:<18}{c['source']:>10}{c['kept']:>10}{c['rejected']:>10}{c['removed']:>9}")
    print("\nrows affected per rule (rules that fired):")
    for rule, count in manifest["rules"].items():
        if count:
            print(f"  {rule:<32}{count:>9}")
    print("\noutput tables:",
          ", ".join(f"{t} {i['rows']}" for t, i in manifest["outputs"].items()))
    scan = manifest["leak_scan"]
    print(f"leak scan: passed, {scan['identifiers_checked']} identifiers against "
          f"{scan['values_checked']} values")
    timings = manifest["timings_seconds"]
    print("seconds:", ", ".join(f"{k} {v}" for k, v in timings.items()),
          f"| total {sum(timings.values()):.1f}")


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "demo":
            from clinic.demo import demonstrate
            return demonstrate(args.data, state_dir() / "defenses.json")
        return {"run": _run, "verify": _verify, "serve": _serve}[args.command](args) or 0
    except PipelineError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # the message may quote source values, so only the type is shown
        notes = "; ".join(getattr(error, "__notes__", []))
        print(f"error: unexpected {type(error).__name__} ({notes}). Nothing was published.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
