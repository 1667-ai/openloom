"""Convert native exports through the same command that editors can call."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

from openloom_format import parse_openloom
from openloom_format.adapters import AdapterError, convert

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "tests/native"


def native(name):
    return json.loads((NATIVE / f"{name}.json").read_bytes())


def command(source, target, document):
    return subprocess.run(
        [sys.executable, "-m", "openloom_format.convert", "--from", source, "--to", target, "-"],
        input=json.dumps(document), capture_output=True, text=True, check=False,
    )


class AdapterChecks(unittest.TestCase):
    def test_loomsidian_reopens_on_original_branch(self):
        note = native("loomsidian")
        note["settings"] = {"api_key": "do not export"}
        result = command("loomsidian", "open-loom", note)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("author", result.stderr)
        self.assertNotIn("do not export", result.stdout + result.stderr)
        document = parse_openloom(result.stdout)
        self.assertEqual(document["version"], "2.0")
        tree = document["trees"][0]
        self.assertEqual(tree["nodes"]["field"]["author"]["role"], "mixed")
        self.assertTrue(tree["nodes"]["field"]["meta"]["bookmarked"])
        tree["edges"].reverse()
        restored = command("open-loom", "loomsidian", document)
        self.assertEqual(restored.returncode, 0, restored.stderr)
        reopened = json.loads(restored.stdout)
        self.assertEqual(reopened["current"], "field")
        self.assertEqual(list(reopened["nodes"]), ["start", "hill", "field"])
        self.assertEqual(reopened["nodes"], note["nodes"])
        self.assertEqual(reopened["hoisted"], ["start"])

    def test_socketteer_selects_completion_without_private_prompts(self):
        result = command("socketteer", "open-loom", native("socketteer"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Private instructions", result.stdout + result.stderr)
        document = parse_openloom(result.stdout)
        self.assertEqual(document["version"], "2.1")
        node = document["trees"][0]["nodes"]["garden"]
        self.assertEqual(node["author"]["role"], "model")
        self.assertEqual(node["createdAt"], "2026-01-02T03:04:05Z")
        generation = node["generation"]
        self.assertEqual(generation["finishReason"], "stop")
        self.assertEqual(generation["model"], "sample/model")
        self.assertEqual(generation["tokens"]["items"][0], {"text": " onto"})
        self.assertEqual(generation["tokens"]["items"][2]["logprob"], -0.3)
        restored, warnings = convert(document, "open-loom", "socketteer")
        self.assertTrue(any("generation" in warning for warning in warnings))
        self.assertEqual(restored["selected_node_id"], "garden")
        container = restored["root"]
        self.assertEqual(container["text"], "")
        self.assertFalse(container["mutable"])
        window, = container["children"]
        self.assertEqual(window["id"], "window")
        self.assertEqual(window["text"], "A window opened")
        self.assertTrue(window.get("mutable", True))
        self.assertEqual(window["parent_id"], container["id"])
        branches = window["children"]
        self.assertEqual([branch["id"] for branch in branches], ["garden", "gate"])
        self.assertEqual(branches[0]["tags"], ["bookmark", "outdoors"])
        self.assertEqual(restored["tags"]["outdoors"]["scope"], "node")
        self.assertEqual(branches[1]["meta"]["source"], "mixed")

    def test_mismatched_probabilities_are_omitted(self):
        source = native("socketteer")
        source["root"]["children"][0]["text"] = " onto a different garden."
        document, warnings = convert(source, "socketteer", "open-loom")
        generation = document["trees"][0]["nodes"]["garden"]["generation"]
        self.assertNotIn("tokens", generation)
        self.assertTrue(any("token" in warning for warning in warnings))

    def test_python_loom_keeps_the_outline_and_omits_unknown_settings(self):
        source = native("socketteer")
        chapter = {"id": "c1", "root_id": "garden", "title": "The garden"}
        summary = {"id": "s1", "root_id": "window", "end_id": "garden", "text": "Dawn"}
        source.update(chapters={"c1": {**chapter, "api_key": "do not export"}},
                      summaries={"s1": summary}, canonical=["window", "garden"])
        source["root"]["children"][0]["chapter_id"] = "c1"
        source["root"]["summaries"] = ["s1"]
        document, _ = convert(source, "socketteer", "open-loom")
        self.assertNotIn("do not export", json.dumps(document))
        restored, _ = convert(document, "open-loom", "socketteer")
        self.assertEqual(restored["chapters"], {"c1": chapter})
        self.assertEqual(restored["summaries"], {"s1": summary})
        self.assertEqual(restored["canonical"], ["window", "garden"])
        window, = restored["root"]["children"]
        self.assertEqual(window["children"][0]["chapter_id"], "c1")
        self.assertEqual(window["summaries"], ["s1"])

    def test_python_loom_keeps_custom_tag_scope_without_copying_settings(self):
        source = native("socketteer")
        source["tags"] = {"outdoors": {"name": "outdoors", "scope": "subtree", "extra": "private"}}
        document, _ = convert(source, "socketteer", "open-loom")
        restored, _ = convert(document, "open-loom", "socketteer")
        self.assertNotIn("private", json.dumps(document))
        definition = restored["tags"]["outdoors"]
        self.assertEqual(definition["scope"], "subtree")
        self.assertEqual(definition["name"], "outdoors")
        self.assertFalse(definition["hide"])
        self.assertFalse(definition["show_only"])
        self.assertNotIn("bookmark", restored["tags"])

    def test_python_loom_compound_node_cannot_discard_hidden_branches(self):
        hidden = native("socketteer")["root"]
        mask = {"id": "mask", "text": "A window opened onto the garden.",
                "masked_head": hidden, "tail_id": "garden", "children": []}
        for root in [mask, {"text": "", "children": [mask]}]:
            with self.subTest(root=root.get("id")):
                result = command("socketteer", "open-loom", {"root": root})
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("expand", result.stderr.lower())
                self.assertNotIn("garden", result.stderr)

    def test_python_loom_warns_before_the_editor_changes_literal_markup(self):
        for text in ["A <p> tag", "Closing </p>", "Example </pre>"]:
            with self.subTest(text=text):
                result = command("loomsidian", "socketteer", {
                    "current": "a", "nodes": {"a": {"parentId": None, "text": text}},
                })
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["root"]["children"][0]["text"], text)
                self.assertIn("rewrite", result.stderr)
                self.assertNotIn(text, result.stderr)

    def test_alternative_parents_can_have_conflicting_sibling_orders(self):
        graph, _ = convert(native("webloom"), "webloom", "open-loom")
        branches = graph["trees"][0]
        branches["nodes"]["other"] = {
            "id": "other", "author": {"role": "human"}, "content": [{"type": "text", "text": "."}],
        }
        edges = branches["edges"]
        edges.insert(3, {"type": "continuation", "sources": [{"nodeId": "short"}], "targetNodeId": "other"})
        edges.append({"type": "continuation", "sources": [{"nodeId": "long"}], "targetNodeId": "other"})
        with self.assertRaises(AdapterError):
            convert(graph, "open-loom", "webloom")

    def test_webloom_convergence_preserves_the_selected_path(self):
        graph = native("webloom")
        document, _ = convert(graph, "webloom", "open-loom")
        self.assertEqual(document["trees"][0]["currentPath"], graph["selected_path"])
        restored, _ = convert(document, "open-loom", "webloom")
        self.assertEqual(restored["nodes"]["end"]["parent_ids"], ["long", "short"])
        self.assertEqual(restored["nodes"]["long"]["model"], "sample/model")
        self.assertEqual(restored["nodes"]["end"]["position"], {"x": 640, "y": 120})
        path = restored["selected_path"]
        self.assertEqual("".join(restored["nodes"][key]["text"] for key in path), "I took the short route.")
        for target in ("loomsidian", "socketteer"):
            with self.assertRaises(AdapterError):
                convert(graph, "webloom", target)

    def test_unambiguous_webloom_selection_remains_portable_to_2_0(self):
        graph = native("webloom")
        graph["nodes"]["end"]["parent_ids"] = ["short"]
        document, _ = convert(graph, "webloom", "open-loom")
        self.assertEqual(document["version"], "2.0")
        restored, _ = convert(document, "open-loom", "webloom")
        self.assertEqual(restored["selected_path"], graph["selected_path"])

    def test_single_node_and_missing_ids_remain_usable(self):
        document, _ = convert({"text": "A line"}, "socketteer", "open-loom")
        self.assertEqual(len(document["trees"][0]["rootNodeIds"][0]), 26)
        restored, warnings = convert(document, "open-loom", "socketteer")
        self.assertTrue(warnings)
        self.assertEqual(restored["root"]["children"][0]["text"], "A line")

    def test_no_partial_output_on_failed_conversion(self):
        bad_parent = native("loomsidian")
        bad_parent["nodes"]["field"]["parentId"] = "private content"
        bad_path = native("webloom")
        bad_path["selected_path"] = ["end"]
        mixed = parse_openloom((ROOT / "examples/continuations.openloom").read_bytes())
        mixed["trees"][0]["nodes"]["river"]["content"].append({"type": "unknown"})
        for source, target, document in [
            ("loomsidian", "open-loom", bad_parent),
            ("webloom", "open-loom", bad_path),
            ("socketteer", "open-loom", {"text": "private content", "children": [None]}),
            ("open-loom", "loomsidian", mixed),
        ]:
            with self.subTest(source=source):
                result = command(source, target, document)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("private content", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
