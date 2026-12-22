"""Convert native text trees through Open Loom. Report changes to metadata."""

from .. import parse_openloom, validate_openloom
from .._json import encode_json
from ._flat import read_graph, read_note, write_graph, write_note
from ._socketteer import read_nested, write_nested
from ._tree import AdapterError, native_structure, record, wrap

_READERS = {"loomsidian": read_note, "socketteer": read_nested, "webloom": read_graph}
_WRITERS = {"loomsidian": write_note, "socketteer": write_nested, "webloom": write_graph}
FORMATS = ("open-loom", *_READERS)
__all__ = ["AdapterError", "FORMATS", "convert"]


def convert(document: dict | list, source: str, target: str) -> tuple[dict, list[str]]:
    """Return a converted document and warnings. Omit unsupported native fields."""
    if source not in FORMATS or target not in FORMATS or source == target:
        raise AdapterError("Choose two different supported formats.")
    warnings = set()
    text = encode_json(document)
    if source == "open-loom":
        intermediate = parse_openloom(text)
    else:
        if source != "socketteer":
            record(document)
        branches = _READERS[source](document, warnings)
        warnings.add("Imported supported tree fields only. Omitted native settings and extra fields.")
        intermediate = wrap(branches, warnings)
        validate_openloom(intermediate)
    if target == "open-loom":
        return intermediate, sorted(warnings)
    structure = native_structure(intermediate, target, warnings)
    native = _WRITERS[target](*structure, warnings)
    encode_json(native)
    return native, sorted(warnings)
