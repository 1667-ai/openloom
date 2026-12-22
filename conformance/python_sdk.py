"""Bridge from the conformance protocol to an installed Python SDK."""

import json
import sys


def main():
    from openloom_format import InvalidExport, parse_openloom, serialize_openloom

    if sys.argv[1:] not in ([], ["--read"]):
        return 2
    try:
        document = parse_openloom(sys.stdin.buffer.read())
        text = json.dumps(document) if sys.argv[1:] else serialize_openloom(document)
    except InvalidExport as error:
        print(error.code, error.location, file=sys.stderr)
        return 1
    sys.stdout.buffer.write(text.encode("utf-8"))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        # A negative case passes on status 1. Never count an SDK failure as a rejection.
        print("Python conformance bridge failed.", file=sys.stderr)
        sys.exit(2)
