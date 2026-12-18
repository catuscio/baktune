# ReaBeatDetective onset comparison

[ReaBeatDetective MVP 0.9.1](https://github.com/DirtyBurger/ReaBeatDetective/blob/e3bea9a93dc7638c5712bf85c48e5c24acb0220f/README.md)
is an editing tool for REAPER. Its
[MIT license](https://github.com/DirtyBurger/ReaBeatDetective/blob/e3bea9a93dc7638c5712bf85c48e5c24acb0220f/LICENSE)
covers the upstream project. This repository includes an offline adapter,
with no upstream source bundled. Supply the
[original Lua file](https://github.com/DirtyBurger/ReaBeatDetective/blob/e3bea9a93dc7638c5712bf85c48e5c24acb0220f/ReaBeatDetective_MVP.lua)
separately. Its Git blob is `cf4ecb3a75024f7119754266975728150e9023b2`.

## Reproduce

Use stock Lua (tested 5.5.1) on PATH. Omit the optional IDMT flag for
the four synthetic snare recordings only. See [IDMT archive checks](strings_transfer.md)
for the local research cache layout.

```sh
PYTHONPATH=scripts python research/reabeat_compare.py "$LUA_SOURCE" --idmt "$IDMT_ROOT"
```

The adapter checks SHA-256 before loading a fixed set of source ranges
into a restricted Lua environment. Each process receives one mono guide
with unit weight, no guide filter and a zero time origin. The original
FFT, flux, onset envelope, guide aggregation, detection, rejection,
refinement and zero-crossing functions run with factory balanced settings
(sensitivity 0.65, spacing 55 ms, flam grouping 180 ms, high recall off).
A memory accessor supplies samples. No REAPER session, UI, persisted
settings, conform preview or editing API is loaded. This measures the Lua
algorithm offline. Host resampling and full application behavior remain
unverified.

Both detectors receive identical 22,050 Hz PCM24, the Lua analysis rate.
SciPy polyphase conversion precedes quantization and readback. Timestamps
stay in seconds from sample zero without estimated bias corrections.
Native-rate BakTune results check sensitivity to this conversion.
BakTune uses normal snare events and instrument-specific streaming string
presets, with tempo metadata for strings. The Lua detector is a general
transient detector with no instrument or tempo hints. The primary Lua
score uses enabled refined attack times. The adapter separately reports
cut positions and all candidates. Chronological one-to-one matching pools
counts within each material. String annotations concern musical notes,
so extra transients may count as false positives.

## Development results

The snare set is the original survey fixture (seed 7, decay 42, roll,
flam, ghost and leakage). The IDMT subset contains 17 bass and eight rock
guitar recordings. Values are at the common analysis rate.

| Material | Method | Markers / labels | F1 ±2 / 5 / 10 / 30 ms | Precision / recall ±5 ms |
| --- | --- | ---: | --- | --- |
| Snare | Lua | 31 / 56 | .529 / .529 / .529 / .552 | .742 / .411 |
| Snare | BakTune | 56 / 56 | 1 / 1 / 1 / 1 | 1 / 1 |
| Bass | Lua | 225 / 948 | .015 / .056 / .116 / .288 | .147 / .035 |
| Bass | BakTune finger | 1004 / 948 | .072 / .199 / .394 / .788 | .193 / .205 |
| Guitar | Lua | 333 / 996 | .345 / .379 / .476 / .495 | .757 / .253 |
| Guitar | BakTune picked | 784 / 996 | .564 / .689 / .769 / .803 | .782 / .615 |
| Guitar | BakTune strum | 773 / 996 | .559 / .685 / .765 / .800 | .784 / .608 |

The Lua default emitted fewer markers. Using cut positions raised Lua guitar F1 at ±5 ms to
.390. Disabled review candidates contributed no additional onsets.
At native rates, BakTune's ±5 ms F1 was 1.000 for snare, .198 for bass,
.671 for picked and .665 for strum. See also the [held-out acoustic subset](precise_guitar.md).

The low absolute bass scores warrant manual scrutiny. The synthetic
snare fixture and these IDMT recordings are familiar development
material. These scores cannot establish a ranking on unseen multitracks,
commercial tools, other presets or listening quality.
