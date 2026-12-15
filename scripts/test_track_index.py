import tempfile
import unittest
import wave
from pathlib import Path

from track_index import TrackIndex


class TestTracks(unittest.TestCase):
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
