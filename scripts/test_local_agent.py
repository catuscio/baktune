import tempfile
import unittest
from pathlib import Path

from local_agent import PairedMCP


class Scope(unittest.IsolatedAsyncioTestCase):
    async def test_changed_folder_and_uninstall_expire_old_clients(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            runtime = home / "runtime"
            active = home / "active"
            active.write_text(str(runtime))
            folder = home / "folder.txt"
            folder.write_text(str(home / "song"))
            server = PairedMCP(
                "test",
                home=home,
                folder=home / "song",
                runtime=runtime,
                instructions="test",
            )
            calls = []

            @server.tool()
            def read(change: bool = False) -> str:
                calls.append(1)
                if change:
                    folder.write_text("")
                return "ok"

            await server.call_tool("read", {})
            with self.assertRaisesRegex(ValueError, "changed"):
                await server.call_tool("read", {"change": True})
            with self.assertRaisesRegex(ValueError, "changed"):
                await server.call_tool("read", {})
            # Reconnecting the same folder must not resurrect the old process.
            other = home / "new"
            other.write_text(str(home / "song"))
            other.replace(folder)
            with self.assertRaisesRegex(ValueError, "changed"):
                await server.call_tool("read", {})
            active.unlink()
            with self.assertRaisesRegex(ValueError, "changed"):
                await server.call_tool("read", {})
            self.assertEqual(len(calls), 2)
