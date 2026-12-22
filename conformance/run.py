"""Test an editor's reader and writer over stdin and stdout."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from cases import cases


def same_values(expected, actual):
    # JSON booleans are distinct from numbers. Object order is insignificant.
    if isinstance(expected, dict):
        return (isinstance(actual, dict) and expected.keys() == actual.keys()
                and all(same_values(value, actual[key]) for key, value in expected.items()))
    if isinstance(expected, list):
        return (isinstance(actual, list) and len(expected) == len(actual)
                and all(same_values(a, b) for a, b in zip(expected, actual)))
    return isinstance(expected, bool) == isinstance(actual, bool) and expected == actual


def unique_object(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate key")
    return result


def exercise(case, command):
    arguments = [*command, "--read"] if case.read else command
    try:
        process = subprocess.run(
            arguments, input=case.raw, capture_output=True, timeout=30, check=False,
        )
    except subprocess.TimeoutExpired:
        return "timeout"
    if process.returncode not in (0, 1):
        return "command_failed"
    if not case.accept:
        if process.returncode == 0:
            return "accepted_invalid"
        return "partial_output" if process.stdout else None
    if process.returncode != 0:
        return "rejected_valid"
    try:
        output = json.loads(process.stdout.decode("utf-8"), object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        return "invalid_output"
    return None if same_values(json.loads(case.raw), output) else "changed_document"


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--json", action="store_true", help="write a CI report to stdout")
    parser.add_argument("--suite", choices=["all", "read", "export"], default="all")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- PROGRAM [ARG ...]")
    options = parser.parse_args()
    command = options.command
    if command[:1] == ["--"]:
        command = command[1:]
    if not command:
        command = [sys.executable, str(Path(__file__).with_name("python_sdk.py"))]
    results = []
    for case in cases():
        mode = "read" if case.read else "export"
        if options.suite not in ("all", mode):
            continue
        try:
            failure = exercise(case, command)
        except OSError as error:
            parser.error(f"Cannot start the implementation ({error.strerror})")
        result = {"name": case.name, "mode": mode}
        if failure:
            result["failure"] = failure
        results.append(result)
        if not options.json:
            print(f"{case.name}: {failure or 'OK'}")
    failed = sum("failure" in item for item in results)
    if options.json:
        print(json.dumps({"reportVersion": 1, "failed": failed, "results": results}))
    else:
        print(f"{len(results) - failed}/{len(results)} passed")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
