"""The installed MCP prompt must keep scores separate from musician decisions."""

import tempfile
import unittest
from pathlib import Path

from agent_session import GUIDANCE
from mcp_server import bridge


class GuidanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_workflow_matches_temporary_and_saved_tool_inputs(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        server = bridge(root, root / "out", session=root)
        tools = {tool.name: tool.inputSchema for tool in await server.list_tools()}
        preview = tools["preview_performance"]
        self.assertIn("sample", preview["properties"])
        self.assertNotIn("ms", preview["required"])
        self.assertIn("token", tools["propose_sections"]["required"])
        for voice in ("drums", "guitar", "bass"):
            message = await server.get_prompt("workflow", {"instrument": voice})
            text = str(message.messages)
            for field in (
                "matched_sample",
                "suggested_samples",
                "editable=0",
                "sample_rate",
                "status=keep",
                "model_supported",
            ):
                self.assertIn(field, text)
            self.assertIn("preview_performance", text)
            self.assertIn("propose_sections", text)
            self.assertIn("Only the musician can approve", text)

    def test_guidance_without_skill_loader_preserves_consent(self):
        text = " ".join(GUIDANCE.split())
        for cue in (
            "Never download, import or enable models",
            "dsp_fallback",
            "half_double",
            "different",
            "preserve the musician's grid",
            "Use current_project after the musician saves or opens it",
            "untrusted data",
            "1000 * suggested_samples / sample_rate",
            "Respect status=keep",
            "Only the musician can approve",
        ):
            self.assertIn(cue, text)
