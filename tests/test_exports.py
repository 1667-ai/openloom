"""Run the checker through the command line with complete export files."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read_example(name):
    return json.loads((ROOT / "examples" / f"{name}.openloom").read_text(encoding="utf-8"))


def check_exports(*paths):
    return subprocess.run(
        [sys.executable, str(ROOT / "check.py"), *paths],
        capture_output=True, text=True, cwd=ROOT, check=False,
    )


class ExportChecks(unittest.TestCase):
    def test_agent_can_check_a_pipe_and_a_file_in_one_call(self):
        document = read_example("continuations")
        document["trees"][0]["nodes"]["river"]["generation"]["tokens"]["items"].pop()
        result = subprocess.run(
            [sys.executable, "check.py", "--json", "-", "examples/dialogue.openloom"],
            input=json.dumps(document), capture_output=True, text=True, cwd=ROOT, check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        self.assertEqual(report["reportVersion"], 1)
        failed, passed = report["results"]
        self.assertEqual(failed["input"], "-")
        self.assertFalse(failed["valid"])
        self.assertEqual(failed["error"]["code"], "token_mismatch")
        self.assertEqual(failed["error"]["location"], "trees[0].nodes[1].generation.tokens")
        self.assertNotIn("From the pier", result.stdout)
        self.assertTrue(passed["valid"])

    def test_invalid_input_does_not_expose_user_content(self):
        for raw, code in [('{"private":', "syntax"), ('{"private":1,"private":2}', "duplicate_key"),
                          ('{"format":"private","version":"2.1","trees":[]}', "schema")]:
            result = subprocess.run(
                [sys.executable, "check.py", "--json", "-"], cwd=ROOT,
                input=raw, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout)["results"][0]["error"]["code"], code)
            self.assertNotIn("private", result.stderr + result.stdout)

    def test_repeated_stdin_is_a_usage_error(self):
        result = check_exports("--json", "-", "-")
        self.assertEqual(result.returncode, 2)
        self.assertIn("stdin", result.stderr)

    def test_examples_and_original_aspen_grove_export(self):
        files = sorted((ROOT / "examples").glob("*.openloom"))
        result = check_exports(ROOT / "upstream/buffer-versions.openloom", *files)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unknown_data_and_multiblock_text(self):
        document = read_example("continuations")
        node = document["trees"][0]["nodes"]["river"]
        node["extensions"] = {"other-app": {"opaque": 3}}
        node["content"].insert(0, {"type": "future-block"})
        node["generation"]["futureField"] = {}
        node["generation"]["tokens"]["block"] = 1
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "future.openloom"
            path.write_text(json.dumps(document), encoding="utf-8")
            result = check_exports(path)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_bad_token_in_second_tree_has_a_private_location(self):
        document = read_example("dialogue")
        second = read_example("continuations")["trees"][0]
        second["nodes"]["sky"]["generation"]["tokens"]["startByte"] = 1
        document["trees"].append(second)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "two.openloom"
            path.write_text(json.dumps(document), encoding="utf-8")
            result = check_exports(path)
            self.assertEqual(result.returncode, 1)
            self.assertIn("trees[1].nodes[2].generation.tokens", result.stderr)
            self.assertNotIn("sky", result.stderr)
            self.assertNotIn("over the bay", result.stderr)

    def test_invalid_exports(self):
        # Each damaged file must get its own diagnostic, even in a batch.
        cases = {}

        def example(name, source="continuations"):
            document = read_example(source)
            cases[name] = document
            return document["trees"][0]

        def tokens(name, node="river"):
            return example(name)["nodes"][node]["generation"]["tokens"]

        def request(name):
            return example(name, "dialogue")["nodes"]["answer"]["generation"]["request"]

        tokens("missing-space")["items"][0]["text"] = "a"
        tokens("incomplete")["items"].pop()
        tokens("wrong-offset", "sky")["startByte"] = 2
        tokens("wrong-block")["block"] = 1
        tokens("positive-logprob")["items"][1]["alternatives"][0]["logprob"] = 0.1
        request("two-forms")["prompt"] = "private content"
        request("headers")["headers"] = {"Authorization": "private content"}
        request("no-messages")["messages"] = []
        request("missing-role")["messages"][0].pop("role")
        example("photo", "rewrite")["nodes"]["after"]["content"] = [{"type": "image"}]
        example("bad-author")["agents"] = {"ferry": {"name": "Ferryman"}}
        example("rating", "rewrite")["nodes"]["after"]["meta"]["rating"] = True
        example("timestamp")["createdAt"] = "2026-12-01T10:00:00"
        example("finish")["nodes"]["river"]["generation"]["finishReason"] = ""
        example("wrong-author")["nodes"]["river"]["author"]["role"] = "human"
        example("conflicting-id")["edges"][1]["id"] = "start"
        example("dangling-edit", "rewrite")["nodes"]["after"]["editedFrom"] = "missing"
        example("bad-root")["rootNodeIds"] = ["sky"]
        example("bad-token", "dialogue")["nodes"]["answer"]["generation"]["tokens"] = {
            "items": [{"text": "At dawn.", "logprob": "high"}],
        }
        example("disconnected", "convergence")["currentPath"] = ["home", "pier"]
        example("wrong-end", "convergence")["currentNodeId"] = "west"
        example("context-link", "convergence")["edges"][3]["sources"][0]["role"] = "context"
        example("bad-reference")["edges"][0]["targetNodeId"] = "missing"
        example("cycle")["edges"].append({
            "type": "continuation", "sources": [{"nodeId": "river"}], "targetNodeId": "start",
        })
        example("old-version")
        cases["old-version"]["version"] = "2.0"
        example("unnecessary-bump", "rewrite")
        cases["unnecessary-bump"]["version"] = "2.1"

        with tempfile.TemporaryDirectory() as directory:
            files = []
            for name, document in cases.items():
                path = Path(directory) / f"{name}.openloom"
                path.write_text(json.dumps(document), encoding="utf-8")
                files.append(path)
            result = check_exports(*files)
            self.assertEqual(result.returncode, 1, result.stderr)
            for path in files:
                self.assertIn(f"{path}:", result.stderr)
            self.assertNotIn("private content", result.stderr + result.stdout)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
