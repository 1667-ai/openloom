"""Convert one local JSON export. Write the new file to stdout and warnings to stderr."""

import argparse
from pathlib import Path
import sys

from . import InvalidExport
from ._json import MAX_FILE_BYTES, encode_json, parse_json
from .adapters import AdapterError, FORMATS, convert


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--from", dest="source", required=True, choices=FORMATS)
    parser.add_argument("--to", dest="target", required=True, choices=FORMATS)
    parser.add_argument("file", nargs="?", default="-", help="input file or - for stdin (default)")
    args = parser.parse_args()
    try:
        if args.file == "-":
            raw = sys.stdin.buffer.read(MAX_FILE_BYTES + 1)
        else:
            with Path(args.file).open("rb") as stream:
                raw = stream.read(MAX_FILE_BYTES + 1)
        document, warnings = convert(parse_json(raw), args.source, args.target)
        output = encode_json(document).encode("utf-8")
        for warning in warnings:
            print(f"Warning: {warning}", file=sys.stderr)
        sys.stdout.buffer.write(output)
    except (InvalidExport, AdapterError) as error:
        print(f"Conversion failed: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"Conversion failed: {error.strerror}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
