"""Drive the CI runner against an editor that loses a branch and accepts bad exports."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ConformanceReport(unittest.TestCase):
    def check_crash(self, program, bridge, files):
        # Install a failing SDK beside the real bridge. A crash on a negative
        # case must fail CI even when the process emits no document.
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            shutil.copyfile(ROOT / bridge, path / bridge.name)
            for name, content in files.items():
                target = path / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            result = subprocess.run(
                [program, bridge.name], input=b"{}", cwd=path, capture_output=True, timeout=10,
            )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(b"private story", result.stderr)

    def test_python_sdk_crash_is_not_a_rejection(self):
        self.check_crash(sys.executable, Path("conformance/python_sdk.py"), {
            "openloom_format.py": """
class InvalidExport(Exception): pass
def parse_openloom(data): raise RuntimeError("private story")
def serialize_openloom(document): return "{}"
""",
        })

    @unittest.skipUnless(shutil.which("node"), "requires Node.js")
    def test_typescript_sdk_crash_is_not_a_rejection(self):
        package = "node_modules/@1667-ai/openloom/"
        self.check_crash("node", Path("typescript/conformance.mjs"), {
            package + "package.json": '{"type":"module","exports":"./index.js"}',
            package + "index.js": """
export class OpenLoomError extends Error {}
export function parseOpenLoom(data) { throw new Error("private story"); }
export function serializeOpenLoom(document) { return "{}"; }
""",
        })

    def test_loss_invalid_acceptance_and_crash_fail_ci(self):
        careless_editor = """
import json, sys
try:
    document = json.load(sys.stdin)
except ValueError:
    sys.exit(1)
if document.get('version') == '2.12':
    sys.exit(9)
for tree in document.get('trees', []):
    tree.pop('currentPath', None)
print(json.dumps(document))
"""
        result = subprocess.run(
            [sys.executable, "conformance/run.py", "--json", "--", sys.executable, "-c", careless_editor],
            cwd=ROOT, capture_output=True, text=True, timeout=60, check=False,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        failures = {case["name"]: case["failure"] for case in report["results"] if "failure" in case}
        self.assertEqual(failures["selected-route"], "changed_document")
        self.assertEqual(failures["continuation-cycle"], "accepted_invalid")
        self.assertEqual(failures["future-reader"], "command_failed")
        self.assertNotIn("We followed", result.stdout + result.stderr)
