"""Portable examples and negative cases for one Open Loom implementation."""

import json
from pathlib import Path
from typing import NamedTuple

BASE = Path(__file__).resolve().parents[1]


class Case(NamedTuple):
    name: str
    raw: bytes
    accept: bool = True
    read: bool = False


def example(name):
    return json.loads((BASE / "examples" / f"{name}.openloom").read_bytes())


def encode(document):
    return json.dumps(document, ensure_ascii=False).encode("utf-8")


def cases():
    yield Case("aspen-buffer", (BASE / "upstream/buffer-versions.openloom").read_bytes())
    yield Case("read-2.0", encode(example("context")), read=True)
    yield Case("read-2.1", encode(example("continuations")), read=True)
    for name, file in [
        ("selected-route", "convergence"),
        ("full-and-partial-tokens", "continuations"),
        ("branch-specific-note", "context"),
        ("message-order", "dialogue"),
        ("edit-lineage", "rewrite"),
    ]:
        yield Case(name, (BASE / "examples" / f"{file}.openloom").read_bytes())

    document = example("rewrite")
    document["trees"].extend(example("dialogue")["trees"])
    document["version"] = "2.1"
    yield Case("version-across-trees", encode(document))

    document = example("continuations")
    river = document["trees"][0]["nodes"]["river"]
    river["content"].insert(0, {"type": "future-block", "sample": "opaque"})
    river["generation"]["tokens"]["block"] = 1
    river["generation"]["custom"] = {"weights": [None, False, 2]}
    river["extensions"] = {"other-editor": {"__proto__": "opaque", "value": "a\r\nb"}}
    yield Case("unknown-data-and-block-index", encode(document))

    document = example("rewrite")
    tree = document["trees"][0]
    tree["rootNodeIds"].append("aside")
    tree["nodes"]["aside"] = {"id": "aside", "content": [{"type": "text", "text": "Sea"}],
                              "author": {"role": "human"}}
    tree["edges"][1]["sources"].append({"nodeId": "aside", "role": "context"})
    tree["edges"].append({"type": "annotation", "sources": [{"nodeId": "after"}],
                          "targetNodeId": "prefix"})
    yield Case("context-and-annotation", encode(document))

    document = example("dialogue")
    document["version"] = "2.12"
    request = document["trees"][0]["nodes"]["answer"]["generation"]["request"]
    request["messages"][0]["futureField"] = "preserve"
    yield Case("future-reader", encode(document), read=True)
    yield Case("future-export", encode(document), accept=False)
    document["trees"][0]["currentNodeId"] = "missing"
    yield Case("bad-future-reference", encode(document), accept=False, read=True)
    document["version"] = "3.0"
    document["trees"][0]["currentNodeId"] = "answer"
    del request["messages"][0]["futureField"]
    yield Case("unknown-major", encode(document), accept=False, read=True)

    def damaged(name, file, path, value):
        document = example(file)
        parent = document
        for key in path[:-1]:
            parent = parent[key]
        parent[path[-1]] = value
        return Case(name, encode(document), accept=False)

    tree = ["trees", 0]
    node = tree + ["nodes"]
    tokens = node + ["river", "generation", "tokens"]
    yield damaged("new-fields-in-old-version", "dialogue", ["version"], "2.0")
    yield damaged("unnecessary-version", "rewrite", ["version"], "2.1")
    yield damaged("node-map-key", "rewrite", node + ["before", "id"], "unknown")
    yield damaged("duplicate-id", "rewrite", tree + ["edges", 0, "id"], "after")
    yield damaged("bad-roots", "rewrite", tree + ["rootNodeIds"], ["before"])
    yield damaged("lost-edit-source", "rewrite", node + ["after", "editedFrom"], "missing")
    yield damaged("missing-endpoint", "rewrite", tree + ["edges", 0, "targetNodeId"], "missing")
    yield damaged("continuation-cycle", "rewrite", tree + ["edges", 0, "sources", 0, "nodeId"], "before")
    yield damaged("wrong-route", "convergence", tree + ["currentPath"], ["home", "pier"])
    yield damaged("context-is-not-parent", "convergence", tree + ["edges", 3, "sources", 0, "role"], "context")
    yield damaged("only-part-of-block", "continuations", tokens + ["items"], [{"text": " a"}])
    yield damaged("inside-code-point", "continuations", node + ["sky", "generation", "tokens", "startByte"], 4)
    yield damaged("positive-probability-log", "continuations", tokens + ["items", 1, "alternatives", 1, "logprob"], 1)
    yield damaged("secret-header", "dialogue", node + ["answer", "generation", "request", "headers"], {})
    yield damaged("ambiguous-input", "dialogue", node + ["answer", "generation", "request", "prompt"], "hello")
    yield damaged("invalid-calendar-day", "rewrite", ["exportedAt"], "2026-02-29T11:00:00Z")
    yield damaged("invalid-local-hour", "rewrite", ["exportedAt"], "2026-01-02T24:59:00+01:00")
    yield damaged("invalid-local-minute", "rewrite", ["exportedAt"], "2026-01-02T23:60:00+00:01")
    original = encode(example("rewrite"))
    yield Case("repeated-key", b'{"version":"2.0",' + original[1:], accept=False)
    yield Case("invalid-utf8", original.replace(b"red.", b"\xff."), accept=False)
