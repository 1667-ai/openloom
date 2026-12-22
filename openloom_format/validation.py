"""Open Loom document checks shared by the SDK and the command line."""

from datetime import datetime
from functools import cache
from graphlib import CycleError, TopologicalSorter
from importlib.resources import files
import json
from pathlib import Path
import re
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from ._json import InvalidExport, encode_json, parse_json

GENERATION_FIELDS = {"tokens", "request", "finishReason"}
FORMATS = FormatChecker()


@FORMATS.checks("date-time", raises=ValueError)
def timestamp(value):
    if not isinstance(value, str):
        return True  # The schema checks the type.
    if not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:[0-5][0-9])", value,
    ):
        return False
    return datetime.fromisoformat(value).tzinfo is not None


def schema_text() -> str:
    """Return the bundled export schema as UTF-8 JSON text."""
    resource = files("openloom_format").joinpath("openloom.schema.json")
    if not resource.is_file():
        # The wheel includes the repository's schema as a package resource.
        resource = Path(__file__).resolve().parents[1] / "openloom.schema.json"
    return resource.read_text(encoding="utf-8")


@cache
def _validator(future_minor: bool) -> Draft202012Validator:
    schema = json.loads(schema_text())
    if future_minor:
        # A future minor may add request fields. Never relax the export schema.
        schema["properties"]["version"] = {"type": "string", "pattern": r"^2\.[0-9]+$"}
        request = schema["$defs"]["request"]
        del request["additionalProperties"]
        del request["properties"]["messages"]["items"]["additionalProperties"]
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FORMATS)


def check_tokens(content, tokens, location):
    index = int(tokens.get("block", 0))
    if index >= len(content) or content[index]["type"] != "text":
        raise InvalidExport("token_block", location + ".block", "expected a text block")
    text = content[index]["text"].encode("utf-8")
    recorded = b"".join(item["text"].encode("utf-8") for item in tokens["items"])
    if "startByte" in tokens:
        if not text.startswith(recorded, int(tokens["startByte"])):
            raise InvalidExport("token_mismatch", location, "token text does not match at startByte")
    elif text != recorded:
        raise InvalidExport("token_mismatch", location, "expected full block coverage without startByte")


def check_tree(tree, location):
    nodes = tree["nodes"]
    identifiers = set(nodes)
    graph = TopologicalSorter()
    uses_draft = "currentPath" in tree
    for index, (key, node) in enumerate(nodes.items()):
        node_path = f"{location}.nodes[{index}]"
        if key != node["id"]:
            raise InvalidExport("identifier", node_path + ".id", "node ID does not match its map key")
        if "editedFrom" in node and node["editedFrom"] not in nodes:
            raise InvalidExport("reference", node_path + ".editedFrom", "reference to an absent node")
        graph.add(key)
        generation = node.get("generation", {})
        if GENERATION_FIELDS.intersection(generation):
            uses_draft = True
            if node["author"]["role"] not in ("model", "mixed"):
                raise InvalidExport(
                    "authorship", node_path + ".author.role",
                    "generation evidence requires model or mixed authorship",
                )
        if "tokens" in generation:
            check_tokens(node["content"], generation["tokens"], node_path + ".generation.tokens")

    if len(nodes) > 1 and not tree["edges"]:
        raise InvalidExport("edges", location + ".edges", "a tree with multiple nodes needs edges")
    roots = set(nodes)
    steps = set()
    for index, edge in enumerate(tree["edges"]):
        edge_path = f"{location}.edges[{index}]"
        if "id" in edge:
            if edge["id"] in identifiers:
                raise InvalidExport("identifier", edge_path + ".id", "duplicate node or edge ID")
            identifiers.add(edge["id"])
        target = edge["targetNodeId"]
        if target not in nodes:
            raise InvalidExport("reference", edge_path + ".targetNodeId", "reference to an absent node")
        for position, source in enumerate(edge["sources"]):
            parent = source["nodeId"]
            if parent not in nodes:
                raise InvalidExport(
                    "reference", f"{edge_path}.sources[{position}].nodeId",
                    "reference to an absent node",
                )
            if edge["type"] == "continuation":
                roots.discard(target)
                graph.add(target, parent)
                if source.get("role", "primary") == "primary":
                    steps.add((parent, target))
    try:
        graph.prepare()
    except CycleError:
        raise InvalidExport("cycle", location + ".edges", "continuation cycle") from None
    if roots != set(tree["rootNodeIds"]):
        raise InvalidExport("roots", location + ".rootNodeIds", "roots disagree with continuation edges")
    if "currentNodeId" in tree and tree["currentNodeId"] not in nodes:
        raise InvalidExport("reference", location + ".currentNodeId", "reference to an absent node")
    if "currentPath" in tree:
        path = tree["currentPath"]
        if path[0] not in roots or path[-1] != tree["currentNodeId"]:
            raise InvalidExport("path", location + ".currentPath", "expected a root to currentNodeId path")
        if any(pair not in steps for pair in zip(path, path[1:])):
            raise InvalidExport("path", location + ".currentPath", "path must follow primary continuations")
    return uses_draft


def schema_diagnostic(document, error):
    # Replace free-form keys with their position in the file. Never print values.
    location = ""
    item = document
    in_map = False
    for key in error.path:
        if in_map:
            location += f"[{list(item).index(key)}]"
            in_map = False
        elif isinstance(key, int):
            location += f"[{key}]"
        else:
            location += ("." if location else "") + key
            in_map = key in ("nodes", "agents")
        item = item[key]
    rule = error.validator
    if rule == "required":
        missing = [key for key in error.validator_value if key not in item]
        reason = "missing " + ", ".join(missing)
    elif rule == "oneOf":
        reason = "supply either prompt or messages"
    elif rule == "additionalProperties":
        reason = "unexpected request or message field"
    elif rule == "format":
        reason = "expected an ISO 8601 timestamp with a time zone"
    else:
        reason = f"expected {rule} {error.validator_value}"
    return InvalidExport("schema", location or "document", reason)


def _check_document(document, *, future_minor=False):
    validator = _validator(future_minor)
    error = next(validator.iter_errors(document), None)
    if error is not None:
        raise schema_diagnostic(document, error)
    trees = document["trees"]
    if len({tree["id"] for tree in trees}) != len(trees):
        raise InvalidExport("identifier", "trees", "duplicate tree ID")
    uses_draft = False
    for index, tree in enumerate(trees):
        uses_draft |= check_tree(tree, f"trees[{index}]")
    expected = "2.1" if uses_draft else "2.0"
    if not future_minor and document["version"] != expected:
        raise InvalidExport("version", "version", f"these fields require version {expected}")


def parse_openloom(text: str | bytes) -> dict[str, Any]:
    """Read an Open Loom 2.x document and preserve unknown fields."""
    document = parse_json(text)
    version = document.get("version") if isinstance(document, dict) else None
    future = isinstance(version, str) and re.fullmatch(r"2\.(?:[2-9]|[1-9][0-9]+)", version) is not None
    _check_document(document, future_minor=future)
    return document


def serialize_openloom(document: dict[str, Any]) -> str:
    """Validate a 2.0 or proposed 2.1 export and return compact JSON text."""
    text = encode_json(document)
    _check_document(document)
    return text


def validate_openloom(document: dict[str, Any]) -> None:
    """Raise InvalidExport if the document cannot be exported as 2.0 or proposed 2.1."""
    serialize_openloom(document)
