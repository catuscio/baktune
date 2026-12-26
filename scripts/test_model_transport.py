"""Worker transport boundaries with synthetic data, no runtime or network."""

import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

import model_inference as worker
from models import beat_this, registry, runtime
from studio import audio_io


class Transport(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(registry, "supported", return_value=True))
        self.active = self.enterContext(
            patch.object(registry, "active", return_value={"guitar": "test"})
        )

    def test_mono_and_stereo_keep_the_original_channel_view(self):
        mono = np.linspace(-1, 1, 131073, dtype="f")[:, None]
        with patch.object(runtime, "_channel_power", side_effect=AssertionError):
            selected = runtime._mono(mono)
        self.assertTrue(np.shares_memory(mono, selected))
        np.testing.assert_array_equal(selected, mono[:, 0])
        pair = np.column_stack((mono, -mono))
        pair.flags.writeable = False
        np.testing.assert_array_equal(runtime._mono(pair), mono[:, 0])
        self.assertTrue(np.shares_memory(pair, runtime._mono(pair)))

    def test_small_terms_cannot_regroup_and_reverse_the_winner(self):
        # Each tiny square disappears when added directly to 1 in float32.
        # A separately summed second block would make the left channel win.
        audio = np.zeros((2 * 65536, 2), dtype="f")
        audio[0] = [1, -1.0001]
        audio[65536:, 0] = 0.0001
        self.assertEqual(np.argmax((audio**2).sum(axis=0)), 1)
        np.testing.assert_array_equal(runtime._mono(audio), audio[:, 1])

    def test_channel_power_matches_numpy_across_layouts_and_chunk_edges(self):
        rng = np.random.default_rng(302)
        for dtype in (np.float32, np.float64):
            x = rng.standard_normal((131073, 2), dtype=dtype)
            for audio in (
                x[:0],
                x[:65535],
                x[:65536],
                x[:65537],
                x[:-1],
                x,
                x[::2],
                x[::-1],
                x[:, ::-1],
                np.asfortranarray(x),
            ):
                with self.subTest(
                    dtype=dtype, shape=audio.shape, strides=audio.strides
                ):
                    expected = (audio**2).sum(axis=0)
                    got = runtime._channel_power(audio)
                    self.assertEqual(got.dtype, expected.dtype)
                    self.assertEqual(got.tobytes(), expected.tobytes())
                    np.testing.assert_array_equal(
                        runtime._mono(audio), audio[:, expected.argmax()]
                    )

    def test_modes_and_sizes_are_not_interchangeable(self):
        for key, protocol in (
            ("guitar", "mel-v1"),
            ("small", "strings-v1"),
            ("drums", "unknown"),
        ):
            with self.assertRaisesRegex(ValueError, "Invalid|Unknown"):
                worker.run(key, 8000, None, protocol)
        one = (1).to_bytes(4, "little")
        for data in (
            b"\x00",
            bytes(4),
            one + b"bad",
            (480001).to_bytes(4, "little"),
            one + np.float32(np.nan).tobytes(),
        ):
            predict = Mock()
            with self.assertRaises(ValueError):
                worker._serve_strings(io.BytesIO(data), io.StringIO(), 8000, predict)
            predict.assert_not_called()
        for data in (bytes(7), np.full(2, np.inf, dtype="f").tobytes(), bytes(16)):
            with self.assertRaises(ValueError):
                beat_this.decode(data, 1, 0.02, False)
        with self.assertRaises(ValueError):
            beat_this.decode(bytes(8), 1, 0.02, True)

    def test_no_second_window_after_disable(self):
        channel = Mock()
        channel.recv.side_effect = [b'{"onsets":[0],', b'"sustained":[]}\n']
        x = np.zeros(10, dtype="f")
        self.assertEqual(
            runtime.infer("guitar", x, 8000, channel=channel)["onsets"], [0]
        )
        self.active.return_value = {}
        with self.assertRaises(ValueError):
            runtime.infer("guitar", x, 8000, channel=channel)
        self.assertEqual(channel.sendall.call_count, 2)

    def test_malformed_or_oversized_string_response_fails_closed(self):
        for response in (
            [b"[", b""],
            [b"x" * 65536] * 16,
            [b'{"onsets":[],"sustained":[0]}\n'],
            [b"[]\n[]\n"],
        ):
            channel = Mock()
            channel.recv.side_effect = response
            with self.assertRaises(ValueError):
                runtime.infer("guitar", np.zeros(2), 8000, channel=channel)

    def test_one_track_one_worker_and_discard_partial_results(self):
        rate = 8000
        size = 57 * rate
        path = self.root / "private.wav"
        audio_io.write(path, np.zeros(size), rate)
        helper = self.root / "fixture.py"
        helper.write_text("""
import json,sys
assert sys.argv[1:]==["guitar","8000","strings-v1"]
for n in (57,2):
    size=int.from_bytes(sys.stdin.buffer.read(4),"little")
    assert size==8000*n
    assert len(sys.stdin.buffer.read(4*size))==4*size
    print(json.dumps({"onsets":[0,8000],"sustained":[8000]}),flush=True)
assert not sys.stdin.buffer.read(1)
""")
        with patch.object(runtime, "_WORKER", helper):
            self.assertEqual(
                runtime._strings("guitar", path, rate, 0, size),
                ([0, rate, 56 * rate], {rate, 56 * rate}),
            )
            helper.write_text(helper.read_text() + "\nsys.exit(3)\n")
            self.assertEqual(
                runtime.guitar(path, rate, 0, size, [0]),
                ({"pack": "guitar", "status": "dsp_fallback"}, set()),
            )

    def test_timeout_reaps_worker_and_cleans_scratch(self):
        process = Mock()
        process.poll.return_value = None
        with patch.object(subprocess, "Popen") as launch:
            launch.return_value.__enter__.return_value = process
            with (
                self.assertRaises(TimeoutError),
                runtime._string_worker("guitar", 8000, 57 * 8000),
            ):
                scratch = Path(launch.call_args.kwargs["env"]["TMPDIR"])
                self.assertTrue(scratch.exists())
                raise TimeoutError
            process.kill.assert_called_once()
            self.assertFalse(Path(launch.call_args.kwargs["env"]["TMPDIR"]).exists())

    def test_stream_rechecks_pins_before_reuse(self):
        import os
        import sys

        registry_pack = registry.PACKS
        ort = Mock()
        adapter = Mock()
        adapter.evidence.return_value = {"onsets": [], "sustained": []}

        def module(name):
            if name == "onnxruntime":
                ort.__file__ = str(Path(sys.path[0]) / "__init__.py")
                return ort
            self.assertEqual(name, "models.basic_pitch")
            return adapter

        def serve(reader, writer, rate, predict):
            block = np.zeros(8)
            predict(block)
            predict(block)

        with (
            patch.dict(os.environ),
            patch.object(sys, "path", sys.path.copy()),
            patch.object(worker, "import_module", side_effect=module),
            patch.object(worker, "_serve_strings", side_effect=serve),
            patch.object(worker, "unpack"),
            patch.object(registry, "location", return_value=self.root),
            patch.object(
                registry,
                "verified",
                side_effect=[b"pack"] * 5 + [ValueError("corrupt")],
            ) as checked,
            self.assertRaisesRegex(ValueError, "corrupt"),
        ):
            worker.run("guitar", 8000, None, "strings-v1")
        self.assertEqual(
            [call.args[1] for call in checked.call_args_list],
            [registry_pack[k] for k in ("runtime", "guitar")] * 3,
        )
        ort.InferenceSession.assert_called_once()
        adapter.evidence.assert_called_once()

    def test_ensemble_refinement_never_crosses_user_or_dsp_tolerance(self):
        from tempo_estimate import beat_advice

        self.active.return_value = {"ensemble": "test"}
        path = self.root / "test.wav"
        audio_io.write(path, np.zeros(8000 * 16), 8000)
        times = np.arange(32) * 0.5
        for raw in (119.8, 120.2):
            result = {
                "bpm": raw,
                "beats": times.tolist(),
                "downbeats": times[::4].tolist(),
            }
            with patch.object(runtime, "infer", return_value=result):
                for tempos in [(), (120,), (120, 60), (90,)]:
                    reply = beat_advice(path, 8000, 0, 8000 * 16, tempos)
                    self.assertEqual(reply["bpm"], 120)
                    self.assertEqual(reply["beats"], (8000 * times).tolist())
                    self.assertEqual(reply["downbeats"], (8000 * times[::4]).tolist())
                for factor in (0.5, 1, 2):
                    for edge in (0.97, 1.03):
                        ref = (raw + 120) / 2 / edge / factor
                        reply = beat_advice(path, 8000, 0, 8000 * 16, (ref,))
                        self.assertEqual(reply["bpm"], raw)
                        near = abs(raw / (factor * ref) - 1) <= 0.03
                        self.assertEqual(
                            reply["status"],
                            ("agree" if factor == 1 else "half_double")
                            if near
                            else "different",
                        )
                self.active.return_value = {"small": "test"}
                self.assertEqual(
                    beat_advice(path, 8000, 0, 8000 * 16, (120,))["bpm"], raw
                )
                self.active.return_value = {"ensemble": "test"}
