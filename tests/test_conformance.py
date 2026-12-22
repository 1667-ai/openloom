"""Drive the CI runner against an editor that loses a branch and accepts bad exports."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ConformanceReport(unittest.TestCase):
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
