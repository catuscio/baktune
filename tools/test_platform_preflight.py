import tempfile
import unittest
from pathlib import Path

from platform_preflight import webview2


class PlatformProbe(unittest.TestCase):
    def test_custom_and_empty_roots(self):
        with tempfile.TemporaryDirectory() as root:
            fake = (
                Path(root)
                / "Microsoft/EdgeWebView/Application/1.2.3/msedgewebview2.exe"
            )
            fake.parent.mkdir(parents=True)
            self.assertFalse(webview2([None, "", root]))
            fake.touch()
            self.assertTrue(webview2([None, root]))
