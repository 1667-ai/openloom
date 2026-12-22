"""Read and write Python Loom trees without forwarding settings or raw responses."""

from ..validation import timestamp
from ._tree import AdapterError, add_node, identifier, record, string_list, tree

ROLES = {"AI": "model", "prompt": "human", "mixed": "mixed"}
SOURCES = {value: key for key, value in ROLES.items()}


def _outline(data):
    """Keep the editor's chapter and summary records, without private settings."""
    result = {}
    for name, fields in (
        ("chapters", ("id", "root_id", "title")),
        ("summaries", ("id", "root_id", "end_id", "text")),
    ):
        records = {}
        for key, entry in record(data.get(name, {})).items():
            item = record(entry)
            if item.get("id") != key or not all(isinstance(item.get(f), str) for f in fields):
                raise AdapterError("Invalid Python Loom chapter or summary.")
            records[key] = {field: item[field] for field in fields}
        if records:
            result[name] = records
    if "canonical" in data:
        result["canonical"] = string_list(data["canonical"])
    return result


def _references(data, outline, warnings):
    result = {}
    chapter = data.get("chapter_id")
    if isinstance(chapter, str):
        if chapter in outline.get("chapters", {}):
            result["chapter_id"] = chapter
        else:
            warnings.add("Omitted an unresolved chapter reference.")
    if "summaries" in data:
        ids = string_list(data["summaries"])
        result["summaries"] = [key for key in ids if key in outline.get("summaries", {})]
        if len(result["summaries"]) != len(ids):
            warnings.add("Omitted an unresolved summary reference.")
    return result


def _token_items(tokens, text):
    if not isinstance(tokens, list) or not tokens:
        return None
    items = []
    for token in tokens:
        value = token.get("generatedToken") if isinstance(token, dict) else None
        if not isinstance(value, dict) or not isinstance(value.get("token"), str) or not value["token"]:
            return None
        item = {"text": value["token"]}
        probability = value.get("logprob")
        if type(probability) in (float, int) and probability <= 0:
            item["logprob"] = probability
        items.append(item)
    # A provider may echo the prompt or the user may have edited the text.
    if "".join(item["text"] for item in items) == text:
        return items
    return None


def _generation(raw, responses, warnings):
    reference = record(raw["generation"])
    key, index = reference.get("id"), reference.get("index")
    if not isinstance(key, str) or type(index) is not int or index < 0:
        raise AdapterError("Invalid Python Loom generation reference.")
    generation = {"requestId": key, "completionIndex": index}
    response = record(responses.get(key, {}))
    if isinstance(response.get("model"), str):
        generation["model"] = response["model"]
    completions = response.get("completions")
    if not isinstance(completions, list) or index >= len(completions):
        warnings.add("The Python Loom response lacks a referenced completion.")
        return generation
    completion = record(completions[index])
    reason = completion.get("finishReason")
    if isinstance(reason, str) and reason:
        generation["finishReason"] = reason
    if completion.get("tokens"):
        items = _token_items(completion["tokens"], raw["text"])
        if items:
            generation["tokens"] = {"items": items}
        else:
            warnings.add("Omitted token evidence that could not align with the complete node.")
    return generation


def _timestamp(value, warnings):
    try:
        if isinstance(value, str) and timestamp(value):
            return value
    except ValueError:
        pass
    warnings.add("Omitted a timestamp without a valid date, time, and time zone.")
    return None


def read_nested(data, warnings):
    branches = tree()
    outer = data if isinstance(data, dict) and "root" in data else {}
    roots = data if isinstance(data, list) else [outer.get("root", data)]
    if "selected_node_id" in outer:
        branches["currentNodeId"] = outer["selected_node_id"]
    outline = _outline(outer)
    if outline:
        branches["extensions"] = {"socketteer-loom": outline}
    responses = record(outer.get("model_responses", {}))
    if responses:
        warnings.add("Omitted raw responses, private prompts, and unsupported probability details.")

    pending = [(root, None) for root in reversed(roots)]
    while pending:
        raw_node, parent = pending.pop()
        raw = record(raw_node)
        original = raw.get("id")
        key = original
        if not isinstance(key, str) or not key or key in branches["nodes"]:
            key = identifier()
            warnings.add("Replaced missing or duplicate IDs. Selection uses the first occurrence.")
        meta = record(raw.get("meta", {}))
        source = meta.get("source")
        if not isinstance(source, str) or source not in ROLES:
            warnings.add("Inferred missing author roles from the root and generation references.")
            role = "model" if "generation" in raw else ("mixed" if parent else "human")
        else:
            role = ROLES[source]
        node = add_node(branches, key, raw.get("text"), role, [parent] if parent else [])
        extra = _references(raw, outline, warnings)
        if key != original and isinstance(original, str):
            extra["originalId"] = original
        if extra:
            node["extensions"] = {"socketteer-loom": extra}
        tags = string_list(raw.get("tags", []))
        if tags:
            node["meta"] = {
                "bookmarked": "bookmark" in tags,
                "tags": [name for name in tags if name != "bookmark"],
            }
        if "creation_timestamp" in meta:
            created = _timestamp(meta["creation_timestamp"], warnings)
            if created:
                node["createdAt"] = created
        if "generation" in raw and role != "human":
            node["generation"] = _generation(raw, responses, warnings)
        children = raw.get("children", [])
        if not isinstance(children, list):
            raise AdapterError("Python Loom children must be an array.")
        pending.extend((child, key) for child in reversed(children))
    return branches


def write_nested(branches, parents, texts, warnings):
    nodes = {}
    outline = _outline(record(branches.get("extensions", {}).get("socketteer-loom", {})))
    for key, text in texts.items():
        node = branches["nodes"][key]
        role = node["author"]["role"]
        if role not in SOURCES:
            warnings.add("Python Loom represents unsupported author roles as prompt.")
        meta = {"source": SOURCES.get(role, "prompt")}
        if "createdAt" in node:
            meta["creation_timestamp"] = node["createdAt"]
        attributes = node.get("meta", {})
        tags = list(attributes.get("tags", []))
        if attributes.get("bookmarked") and "bookmark" not in tags:
            tags.insert(0, "bookmark")
        nodes[key] = {"id": key, "text": text, "children": [], "meta": meta, "tags": tags}
        extra = record(node.get("extensions", {}).get("socketteer-loom", {}))
        nodes[key].update(_references(extra, outline, warnings))
    for key in nodes:
        if parents[key]:
            parent = parents[key][0]
            nodes[parent]["children"].append(nodes[key])
            nodes[key]["parent_id"] = parent

    roots = branches["rootNodeIds"]
    if len(roots) == 1 and len(nodes) > 1:
        root = nodes[roots[0]]
    else:
        # The Python Loom loader reads root.children[0] even with a selection.
        root = {"id": identifier(), "text": "", "children": [nodes[key] for key in roots]}
        warnings.add("Added an empty Python Loom root to contain the original roots.")
    root["mutable"] = False
    return {"root": root, "selected_node_id": branches.get("currentNodeId", roots[0]), **outline}
