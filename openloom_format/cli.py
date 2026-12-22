"""Validate local Open Loom 2.0 and proposed 2.1 JSON exports."""

import argparse
import json
from pathlib import Path
import sys

from ._json import InvalidExport, MAX_FILE_BYTES, parse_json
from .validation import _check_document


def diagnose(name):
    try:
        if name == "-":
            raw = sys.stdin.buffer.read(MAX_FILE_BYTES + 1)
        else:
            with Path(name).open("rb") as source:
                raw = source.read(MAX_FILE_BYTES + 1)
        _check_document(parse_json(raw))
    except InvalidExport as error:
        return error
    except OSError as error:
        return InvalidExport("read", "document", error.strerror or "cannot read input")
    return None


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, allow_abbrev=False,
        epilog="Example: openloom-check --json - < examples/dialogue.openloom",
    )
    parser.add_argument("--version", action="version", version="Open Loom validator 0.1.0-dev")
    parser.add_argument("--json", action="store_true", help="write one JSON report to stdout")
    parser.add_argument("files", metavar="FILE", nargs="+", help="local file or - for stdin")
    arguments = parser.parse_args()
    if arguments.files.count("-") > 1:
        parser.error("use stdin only once")
    results = []
    for name in arguments.files:
        error = diagnose(name)
        result = {"input": name, "valid": error is None}
        if error is not None:
            result["error"] = {"code": error.code, "location": error.location, "message": str(error)}
            if not arguments.json:
                print(f"{name}: {error.location}: {error}", file=sys.stderr)
        elif not arguments.json:
            print(f"{name}: OK")
        results.append(result)
    if arguments.json:
        print(json.dumps({"reportVersion": 1, "results": results}))
    return int(any(not item["valid"] for item in results))
