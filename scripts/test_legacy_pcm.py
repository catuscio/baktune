"""A legacy group can pass the shared map check and still have a different dry hash."""

import json
import tempfile
import unittest
from pathlib import Path

from legacy_pcm import compare
from test_audio_compat import write_wav


class LegacyPCM(unittest.TestCase):
    def test_strict_fades_and_unchanged_audio(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        group = root / "group.json"
        group.write_text(
            json.dumps(
                {
                    "start": 5,
                    "frames": 240,
                    "rate": 48000,
                    "pairs": [["a.wav", "x.wav"], ["b.wav", "y.wav"]],
                    "edits": [[30, 1, 20, "linear_sum"], [160, 0, 20]],
                }
            )
        )
        for name in ["a", "b", "x", "y"]:
            write_wav(
                root / f"{name}.wav", 48000, bytes(3 * (245 if name in "ab" else 240))
            )
        self.assertTrue(compare(group)["pcm_identical"])
        data = bytearray(3 * 240)
        data[3 * 33] = 1
        write_wav(root / "x.wav", 48000, data)
        result = compare(group)
        self.assertTrue(result["map_match"])
        self.assertFalse(result["pcm_identical"])
        self.assertEqual(result["changed_fade_samples"], 1)
        self.assertEqual(result["peak_difference_lsb"], 1)
        data[0] = 1
        write_wav(root / "x.wav", 48000, data)
        with self.assertRaisesRegex(ValueError, "sample map"):
            compare(group)
