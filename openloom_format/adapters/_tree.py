"""Common rules for text trees."""

from graphlib import CycleError, TopologicalSorter
import secrets
import time


class AdapterError(ValueError):
    """The source or target cannot represent this tree."""


def identifier():
    """Generate a ULID without adding a runtime dependency."""
    alphabet = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
    value = ((time.time_ns() // 1_000_000) << 80) | secrets.randbits(80)
    return "".join(alphabet[(value >> shift) & 31] for shift in range(125, -1, -5))


def record(value):
    if not isinstance(value, dict):
        raise AdapterError("Expected a JSON object in the native file.")
    return value


def string_list(value):
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise AdapterError("Expected an array of strings in the native file.")
    return value


def tree():
    return {
        "id": identifier(), "title": "", "mode": "buffer",
        "rootNodeIds": [], "nodes": {}, "edges": [],
    }


def add_node(branches, key, text, role, parents):
    if not isinstance(text, str):
        raise AdapterError("Each node needs a text string.")
    node = {"id": key, "content": [{"type": "text", "text": text}], "author": {"role": role}}
    branches["nodes"][key] = node
    if not parents:
        branches["rootNodeIds"].append(key)
    for parent in parents:
        branches["edges"].append({
            "type": "continuation", "sources": [{"nodeId": parent}], "targetNodeId": key,
        })
    return node


def wrap(branches, warnings):
    nodes = branches["nodes"]
    roots = branches["rootNodeIds"]
    if not nodes:
        raise AdapterError("The native file contains no nodes.")
    if len(roots) > 1 and not branches["edges"]:
        # Section 4 permits an empty edge list only for a single-node tree.
        key = identifier()
        branches["rootNodeIds"] = []
        add_node(branches, key, "", "human", [])
        for root in roots:
            branches["edges"].append({
                "type": "continuation", "sources": [{"nodeId": key}], "targetNodeId": root,
            })
        warnings.add("Added an empty root to connect isolated nodes.")
    draft = "currentPath" in branches or any(
        {"tokens", "finishReason", "request"}.intersection(node.get("generation", {}))
        for node in nodes.values()
    )
    return {"format": "open-loom", "version": "2.1" if draft else "2.0", "trees": [branches]}


def native_structure(document, target, warnings):
    """Reject structural losses. Represent sibling order in the target's node map."""
    if len(document["trees"]) != 1:
        raise AdapterError("A native export needs exactly one tree.")
    branches = document["trees"][0]
    if branches.get("mode") != "buffer":
        raise AdapterError("Native export requires buffer mode to keep text boundaries.")
    nodes = branches["nodes"]
    parents = {key: [] for key in nodes}
    siblings = {}
    for edge in branches["edges"]:
        if edge["type"] != "continuation" or len(edge["sources"]) != 1:
            raise AdapterError("Native export requires single-source continuation edges.")
        source = edge["sources"][0]
        if source.get("role", "primary") != "primary":
            raise AdapterError("Native export requires primary sources.")
        parent = source["nodeId"]
        child = edge["targetNodeId"]
        if parents[child] and target != "webloom":
            raise AdapterError("The target format cannot store alternative parents.")
        if parent in parents[child]:
            raise AdapterError("The target format cannot store parallel edges.")
        parents[child].append(parent)
        siblings.setdefault(parent, []).append(child)

    # Webloom and Loomsidian enumerate children in object order. Different
    # parents can require conflicting orders when paths converge.
    order = TopologicalSorter()
    for key in branches["rootNodeIds"]:
        order.add(key)
    for children in siblings.values():
        order.add(children[0])
        for before, after in zip(children, children[1:]):
            order.add(after, before)
    try:
        ordered = list(order.static_order())
    except CycleError:
        raise AdapterError("The target node map cannot represent the sibling orders.") from None
    texts = {}
    for key in ordered:
        blocks = nodes[key]["content"]
        if any(block["type"] != "text" for block in blocks):
            raise AdapterError("Native export cannot preserve non-text content.")
        if len(blocks) != 1:
            warnings.add("Combined text blocks without separators.")
        texts[key] = "".join(block["text"] for block in blocks)
    if "currentNodeId" not in branches:
        warnings.add("Selected the first root because the source has no selection.")
    if target != "socketteer" and any(key.isdecimal() for key in nodes):
        warnings.add("A JavaScript editor can display numeric node IDs out of sibling order.")
    if any("generation" in node for node in nodes.values()):
        warnings.add("Native export omits generation evidence except supported model names.")
    warnings.add("Native export omits unsupported metadata, extensions, and edit history.")
    return branches, parents, texts
