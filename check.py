"""Validate local Open Loom 2.0 and proposed 2.1 JSON exports."""

import argparse
from datetime import datetime
from graphlib import CycleError, TopologicalSorter
import json
import math
from pathlib import Path
import sys

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA = Path(__file__).with_name("openloom.schema.json")
GENERATION_FIELDS = {"tokens", "request", "finishReason"}
FORMATS = FormatChecker()
MAX_FILE_BYTES = 64 * 1024 * 1024


@FORMATS.checks("date-time", raises=ValueError)
def timestamp(value):
    if not isinstance(value, str):
        return True  # The schema checks the type.
    return datetime.fromisoformat(value).tzinfo is not None


class InvalidExport(ValueError):
    def __init__(self, code, location, message):
        super().__init__(message)
        self.code = code
        self.location = location


def finite_number(literal):
    value = float(literal)
    if not math.isfinite(value):
        raise InvalidExport("syntax", "document", "expected a finite number")
    return value


def unique_members(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidExport("duplicate_key", "document", "duplicate JSON member")
        result[key] = value
    return result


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


def check_document(source, validator):
    raw = source.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise InvalidExport("size", "document", "file exceeds the 64 MiB validator limit")
    document = json.loads(
        raw.decode("utf-8"), object_pairs_hook=unique_members,
        parse_float=finite_number, parse_constant=finite_number,
    )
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
    if document["version"] != expected:
        raise InvalidExport("version", "version", f"these fields require version {expected}")


def diagnose(name, validator):
    try:
        if name == "-":
            check_document(sys.stdin.buffer, validator)
        else:
            with Path(name).open("rb") as source:
                check_document(source, validator)
    except InvalidExport as error:
        return error
    except OSError as error:
        return InvalidExport("read", "document", error.strerror or "cannot read input")
    except json.JSONDecodeError as error:
        return InvalidExport("syntax", f"line {error.lineno}, column {error.colno}", "invalid JSON")
    except (ValueError, RecursionError):
        return InvalidExport("syntax", "document", "invalid text, number, or nesting depth")
    return None


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, allow_abbrev=False,
        epilog="Example: python3 check.py --json - < examples/dialogue.openloom",
    )
    parser.add_argument("--version", action="version", version="Open Loom validator 0.1.0-dev")
    parser.add_argument("--json", action="store_true", help="write one JSON report to stdout")
    parser.add_argument("files", metavar="FILE", nargs="+", help="local file or - for stdin")
    arguments = parser.parse_args()
    if arguments.files.count("-") > 1:
        parser.error("use stdin only once")
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FORMATS)
    results = []
    for name in arguments.files:
        error = diagnose(name, validator)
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


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
