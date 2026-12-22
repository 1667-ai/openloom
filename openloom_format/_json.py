"""UTF-8 JSON shared by the reader, adapters, and command line."""

import json
import math
from typing import Any

MAX_FILE_BYTES = 64 * 1024 * 1024


class InvalidExport(ValueError):
    """Report a validation failure without copying input values into the message."""

    def __init__(self, code: str, location: str, message: str):
        super().__init__(message)
        self.code = code
        self.location = location


def _unique_members(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidExport("duplicate_key", "document", "duplicate JSON member")
        result[key] = value
    return result


def _check_json_value(value):
    # Reject implicit changes such as Python tuples becoming arrays or non-string
    # keys becoming strings. Validate opaque extensions and escaped surrogates too.
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise InvalidExport("syntax", "document", "expected a string key")
            key.encode("utf-8")
            _check_json_value(child)
    elif isinstance(value, list):
        for child in value:
            _check_json_value(child)
    elif isinstance(value, str):
        value.encode("utf-8")
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise InvalidExport("syntax", "document", "expected a finite number")
    elif value is not None and not isinstance(value, int):
        raise InvalidExport("syntax", "document", "expected a JSON value")


def _check_size(size):
    if size > MAX_FILE_BYTES:
        raise InvalidExport("size", "document", "file exceeds the 64 MiB validator limit")


def parse_json(text: str | bytes) -> Any:
    """Decode a native file or Open Loom document without discarding duplicate keys."""
    try:
        if isinstance(text, bytes):
            _check_size(len(text))
            text = text.decode("utf-8")
        elif isinstance(text, str):
            _check_size(len(text.encode("utf-8")))
        else:
            raise InvalidExport("syntax", "document", "expected text or UTF-8 bytes")
        document = json.loads(text, object_pairs_hook=_unique_members)
        _check_json_value(document)
        return document
    except InvalidExport:
        raise
    except json.JSONDecodeError as error:
        location = f"line {error.lineno}, column {error.colno}"
        raise InvalidExport("syntax", location, "invalid JSON") from None
    except (ValueError, RecursionError):
        raise InvalidExport("syntax", "document", "invalid text, number, or nesting depth") from None


def encode_json(document: Any) -> str:
    """Encode the document without modifying dictionary keys or Unicode text."""
    try:
        _check_json_value(document)
        text = json.dumps(document, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        _check_size(len(text.encode("utf-8")))
        return text
    except InvalidExport:
        raise
    except (TypeError, ValueError, RecursionError):
        raise InvalidExport("syntax", "document", "invalid text, number, or nesting depth") from None
