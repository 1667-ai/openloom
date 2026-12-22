"""Launch the installed MCP transport and exchange messages over standard I/O."""

import importlib.util
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("mcp"), "install the mcp extra for the stdio test")
class AgentTools(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_server(self):
        from mcp import Client, StdioServerParameters

        server = StdioServerParameters(command=sys.executable, args=["-m", "openloom_format.mcp_server"], cwd=ROOT)
        async with Client(server, read_timeout_seconds=20) as client:
            tools = (await client.list_tools()).tools
            names = {tool.name for tool in tools}
            self.assertTrue({"inspect_openloom", "validate_openloom", "convert_loom"}.issubset(names))
            schema = await client.read_resource("openloom://schema/export")
            self.assertEqual(json.loads(schema.contents[0].text)["properties"]["format"]["const"], "open-loom")

            async def invoke(name, raw, **options):
                result = await client.call_tool(name, {"document": raw, **options})
                self.assertFalse(result.is_error, result.content)
                return result.structured_content

            sample = (ROOT / "examples/continuations.openloom").read_text(encoding="utf-8")
            summary = await invoke("inspect_openloom", sample)
            self.assertEqual(summary["trees"][0]["nodes"], 3)
            self.assertEqual(summary["trees"][0]["requests"], 1)
            self.assertEqual(summary["trees"][0]["tokenRecords"], 2)
            self.assertNotIn("pier", json.dumps(summary))
            self.assertTrue((await invoke("validate_openloom", sample))["valid"])
            damaged = json.loads(sample)
            damaged["trees"][0]["nodes"]["river"]["content"][0]["text"] = "Secret text"
            error = await invoke("validate_openloom", json.dumps(damaged))
            self.assertFalse(error["valid"])
            self.assertEqual(error["error"]["code"], "token_mismatch")
            self.assertNotIn("Secret text", json.dumps(error))
            self.assertFalse((await invoke("inspect_openloom", '{"hidden":"secret"'))["ok"])

            raw = (ROOT / "tests/native/webloom.json").read_text(encoding="utf-8")
            converted = await invoke("convert_loom", raw, source="webloom", target="open-loom")
            self.assertTrue(converted["ok"])
            converted_tree = converted["document"]["trees"][0]
            self.assertEqual(converted_tree["currentPath"], ["start", "short", "end"])
            denied = await invoke("convert_loom", raw, source="webloom", target="loomsidian")
            self.assertFalse(denied["ok"])
            self.assertNotIn("document", denied)
            self.assertNotIn("I took", json.dumps(denied))
