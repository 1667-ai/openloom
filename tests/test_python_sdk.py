"""Exercise the public Python reader, writer, and validator on whole trees."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

from openloom_format import InvalidExport, parse_openloom, serialize_openloom, validate_openloom

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}.openloom").read_bytes())


class PythonInterchange(unittest.TestCase):
    def test_round_trip_preserves_private_requests_unknown_fields_and_utf8(self):
        document = example("continuations")
        tree = document["trees"][0]
        tree["extensions"] = {"other-editor": {"selection": ["sky", "river"]}}
        tree["nodes"]["river"]["generation"]["custom"] = {"number": 0.125}
        tree["nodes"]["sky"]["content"].append({"type": "future", "name": "🌙"})
        exported = serialize_openloom(document)
        self.assertIn("🌙", exported)
        self.assertEqual(parse_openloom(exported.encode("utf-8")), document)
        self.assertEqual(json.loads(exported), document)

    def test_path_change_needs_a_matching_selection(self):
        document = example("convergence")
        tree = document["trees"][0]
        tree["currentNodeId"] = "east"
        with self.assertRaises(InvalidExport) as failure:
            serialize_openloom(document)
        self.assertEqual(failure.exception.code, "path")
        del tree["currentPath"]
        document["version"] = "2.0"
        validate_openloom(document)
        self.assertEqual(parse_openloom(serialize_openloom(document)), document)

    def test_future_minor_read_preserves_data_but_strict_exports_reject_it(self):
        document = example("dialogue")
        document["version"] = "2.13"
        request = document["trees"][0]["nodes"]["answer"]["generation"]["request"]
        request["futureRecord"] = True
        request["messages"][0]["futureFormat"] = "text"
        decoded = parse_openloom(json.dumps(document))
        self.assertEqual(decoded, document)
        for operation in (validate_openloom, serialize_openloom):
            with self.assertRaises(InvalidExport):
                operation(decoded)
        decoded["trees"][0]["currentNodeId"] = "absent"
        with self.assertRaises(InvalidExport) as failure:
            parse_openloom(json.dumps(decoded))
        self.assertEqual(failure.exception.code, "reference")

    def test_invalid_unicode_duplicate_keys_and_invalid_values(self):
        for raw in (b"\xff", '{"private":0,"private":1}', "NaN", "1e999", "true", "{"):
            with self.subTest(raw=raw), self.assertRaises(InvalidExport) as failure:
                parse_openloom(raw)
            self.assertNotIn("private", str(failure.exception))
        document = example("rewrite")
        for value in (float("nan"), {1: "secret"}, (1, 2), "\ud800"):
            document["extensions"] = {"private": value}
            for operation in (validate_openloom, serialize_openloom):
                with self.subTest(operation=operation, value=value), self.assertRaises(InvalidExport):
                    operation(document)

    def test_non_interoperable_timestamp_or_unsupported_version(self):
        document = example("rewrite")
        for version in ("3.0", "2.7-beta", "2.1\n"):
            document["version"] = version
            with self.assertRaises(InvalidExport):
                parse_openloom(json.dumps(document))
        document["version"] = "2.0"
        for timestamp in ("2026-02-29T10:00:00Z", "2026-12-01T10:00Z", "2026-12-01T10:00:00+00:60"):
            document["exportedAt"] = timestamp
            with self.assertRaises(InvalidExport):
                parse_openloom(json.dumps(document))

    def test_module_reports_location_without_private_key_or_value(self):
        document = example("rewrite")
        document["agents"] = {"private-id": {"type": "private-type", "name": "private-name"}}
        result = subprocess.run(
            [sys.executable, "-m", "openloom_format", "--json", "-"],
            input=json.dumps(document), capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("private", result.stderr + result.stdout)
        error = json.loads(result.stdout)["results"][0]["error"]
        self.assertEqual(error["code"], "schema")
        self.assertEqual(error["location"], "agents[0].type")
