"""Verify isolated onset research on generated audio."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evaluate_onsets import evaluate, metrics, refine, synthetic, times, validate


class OnsetTests(unittest.TestCase):
    def test_chronology_precision_and_bias(self):
        row = metrics([([0.2, 0.21], [0.205, 0.3])], 5)
        self.assertEqual(row["misses"], 1)
        self.assertEqual(row["false_positives"], 1)
        self.assertAlmostEqual(row["bias_ms"], 5)
        self.assertEqual(row["f1"], 0.5)
        self.assertIsNone(metrics([([], [])], 10)["f1"])
        self.assertIsNone(metrics([([1], [])], 30)["p95_abs_ms"])
        with self.assertRaises(ValueError):
            times([float("nan")], 2)
        self.assertEqual(refine([0.2, 0.3, 0.31], [0.199, 0.299]), [0.199, 0.3, 0.31])
        self.assertEqual(refine([0.2], [0.199, 0.202]), [0.2])

    def test_split_leakage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = json.loads(synthetic(root).read_text())["tracks"]
            duplicate = {**rows[0], "id": "other", "split": "test"}
            for key in ("song", "performer", "source", "digest"):
                with self.assertRaisesRegex(ValueError, key):
                    validate(root, [rows[0], duplicate])
                duplicate[key] = "other"

    def test_roll_and_weak_take_do_not_disappear_in_aggregate(self):
        roll = [0.1 + i * 0.06 for i in range(6)]
        row = metrics([(roll, roll[:-1]), ([1.0], []), ([], [])], 30)
        self.assertEqual(row["matches"], 5)
        self.assertEqual(row["misses"], 2)
        self.assertAlmostEqual(row["take_macro_f1"], 5 / 11)
        self.assertEqual(row["worst_take_f1"], 0)
        self.assertIsNone(metrics([([], [])], 30)["take_macro_f1"])

    def test_separate_development_manifest_and_metadata_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = synthetic(root)
            rows = json.loads(source.read_text())["tracks"]
            development = root / "dev.json"
            development.write_text(json.dumps({"tracks": [rows[0]]}))
            row = {**rows[1], "performer": "second", "split": "test"}
            case = root / "test.json"
            case.write_text(json.dumps({"tracks": [row]}))
            result = evaluate(case, "test", "dsp", development=development)
            self.assertTrue(result["checked_development_manifest"])
            self.assertEqual(result["results"][0]["kind"], "bass")
            (root / row["wav"]).write_bytes(
                (root / rows[0]["wav"]).read_bytes() + b"extra data"
            )
            with self.assertRaisesRegex(ValueError, "digest"):
                evaluate(case, "test", "dsp", development=development)
            with self.assertRaisesRegex(ValueError, "separate"):
                evaluate(case, "test", "dsp", development=case)

    def test_methods_and_uncertain_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            manifest = synthetic(folder)
            data = json.loads(manifest.read_text())
            data["tracks"][0].pop("precision_ms")
            manifest.write_text(json.dumps(data))
            predictions = folder / "model.json"
            predictions.write_text(
                json.dumps(
                    {
                        "model_bytes": 1024,
                        "onsets": {r["id"]: r["onsets"] for r in data["tracks"]},
                    }
                )
            )
            for method in ("dsp", "maxflux", "maxflux-dsp", "model", "hybrid"):
                report = evaluate(manifest, "dev", method, predictions)
                self.assertEqual(report["audio_seconds"], 18)
                for row in report["results"]:
                    self.assertEqual(
                        "2" in row["tolerance_ms"], row["kind"] != "guitar"
                    )
                    if method == "model":
                        self.assertEqual(row["tolerance_ms"]["5"]["f1"], 1)
            with self.assertRaises(ValueError):
                evaluate(manifest, "test", "dsp")

    def test_idmt_dev_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "development"):
                evaluate(root, "test", "dsp", idmt=True)
            prediction = root / "predictions.json"
            prediction.write_text(
                json.dumps({"onsets": {"bass-01": [0.01], "guitar-01": []}})
            )
            examples = [
                (k, ([0] * 4800, 48000), [(0.01, None)]) for k in ("bass", "guitar")
            ]
            with patch("evaluate_strings.examples", return_value=examples):
                result = evaluate(root, "dev", "model", prediction, idmt=True)
                self.assertEqual(
                    [row["tolerance_ms"]["5"]["matches"] for row in result["results"]],
                    [1, 0],
                )
