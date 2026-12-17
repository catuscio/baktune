import tempfile
import unittest
import wave
from pathlib import Path

from projects import scan
from track_index import TrackIndex


class TestTracks(unittest.TestCase):
    def test_same_folder_in_player_and_agent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / "Song" / "01" / "Take.WAV"
            source.parent.mkdir(parents=True)
            with wave.open(str(source), "wb") as stream:
                stream.setparams((2, 3, 48000, 0, "NONE", ""))
                stream.writeframes(bytes(60))
            index = TrackIndex(root)
            for name in ("Old.baktune", "session.LogicX", "demo.APP", ".hidden"):
                folder = root / name
                folder.mkdir()
                copy = folder / "unused.wav"
                copy.write_bytes(source.read_bytes())
                with self.assertRaises(ValueError):
                    index.check([str(copy.relative_to(root))])
                if not name.startswith("."):
                    with self.assertRaises(ValueError):
                        scan(folder)
                    with self.assertRaises(ValueError):
                        TrackIndex(folder)
            link = root / "alias"
            link.symlink_to(source.parent, target_is_directory=True)
            with self.assertRaises(ValueError):
                TrackIndex(link)
            with self.assertRaises(ValueError):
                scan(link)
            expected = [str(source.relative_to(root))]
            self.assertEqual([r["name"] for r in scan(root)["tracks"]], expected)
            self.assertEqual([r[1] for r in index.compact()["tracks"]], expected)
            self.assertEqual(index.check(expected), expected)

    def test_ids_scope_and_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for name in ["A.wav", "B.wav", ".hidden.wav"]:
                with wave.open(str(root / name), "wb") as w:
                    w.setparams((1, 3, 48000, 0, "NONE", ""))
                    w.writeframes(bytes(30))
            idx = TrackIndex(root)
            page = idx.compact(limit=1)
            self.assertEqual((page["total"], page["next"]), (2, 1))
            self.assertEqual(idx.compact(1)["tracks"][0][1], "B.wav")
            self.assertEqual(len(idx.compact()["formats"]), 1)
            key = page["tracks"][0][0]
            self.assertEqual(TrackIndex(root).check([key]), ["A.wav"])
            for bad in [[key, "A.wav"], ["../A.wav"], [".hidden.wav"], ["@missing"]]:
                with self.assertRaises(ValueError):
                    idx.check(bad)
            (root / "A.wav").write_bytes(b"changed")
            for current in [idx, TrackIndex(root)]:
                with self.assertRaises(ValueError):
                    current.resolve(key)
