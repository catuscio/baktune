import io
import stat
import unittest
from zipfile import ZipFile, ZipInfo

from mac.verify_preview import check_entries


class Preview(unittest.TestCase):
    def test_preview_contents(self):
        with ZipFile(io.BytesIO(), "w") as package:
            package.writestr("BakTune/BakTune.app/Contents/MacOS/BakTune", b"")
            package.writestr(
                "BakTune/BakTune.app/Contents/Resources/UI/connect.js", b""
            )
            check_entries(package)

    def test_rejects_second_app(self):
        with ZipFile(io.BytesIO(), "w") as package:
            package.writestr("BakTune/BakTune Connect.app/Contents/MacOS/Connect", b"")
            with self.assertRaises(ValueError):
                check_entries(package)

    def test_preview_rejects_private_files_and_unsafe_paths(self):
        for path in [
            "example.wav",
            "Session.logicx/song",
            "track.caf",
            "secret.p12",
            "snapshot.json",
            ".env.local",
            "._Info.plist",
            "../outside",
            "/outside",
            "link",
        ]:
            with self.subTest(path=path), ZipFile(io.BytesIO(), "w") as package:
                item = ZipInfo("BakTune/BakTune.app/Contents/" + path)
                if path == "link":
                    item.external_attr = stat.S_IFLNK << 16
                package.writestr(item, b"")
                with self.assertRaises(ValueError):
                    check_entries(package)
