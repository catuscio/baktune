# MK Slicer 3.22 gate comparison

This offline study exercises a detector inside Maxim Kokarev's
[MK Slicer 3.22](https://github.com/ReaTeam/ReaScripts/blob/33a9171284894bfb91f925407c31ecad9b76e7f4/Items%20Editing/cool_MK%20Slicer.lua).
Supply a local copy of Git blob `6ffd39c8aa3999808b6bcfd77eb8466fb1413b1b`.
The adapter rejects any other SHA-256 than
`c17b1e67d0c8ec271acf1966886ac16b460fa4800bf579480b5a66a463fb4f55`.
No upstream Lua file or real audio is bundled.

```sh
PYTHONPATH=scripts python research/mkslicer.py "$LUA_SOURCE" --idmt "$IDMT_ROOT"
```

Use stock Lua on PATH (tested 5.5.1). Omit `--idmt` for synthetic audio only.
The [IDMT recordings](strings_transfer.md) have been used for development.
The same mono PCM24 conversion as [ReaBeatDetective](reabeat.md) gives all
methods identical 22,050 Hz samples. This deliberately bypasses the host's
44.1–48 kHz analysis-rate clamp. Native-rate runs (44.1 kHz IDMT, 48 kHz synthetic) check sensitivity to
that choice. Neither condition tests the DAW, SWS, filters, marker editing,
quantization, or the musical quality of the output.

## Scope

The adapter loads the reviewed gate, velocity normalization and point reduction
functions directly from upstream lines 7291–7446. The restricted Lua environment
receives a mono selection starting at zero, unity gain, a zero-padded sample
accessor and mathematical utilities. There is no file, shell, network, plugin,
debug or project API in that environment. The primary level-adapted setting runs the
original RMS routine and threshold expressions (lines 2113–2236, nominal
first five seconds). The fixed control uses the script's fallback values
(lines 2240–2241). Both use the original slider conversions, sensitivity
0.63, retrigger 0.1703 (about 30 ms), full point retention, RMS velocity,
and centered offset with the upstream −0.5 ms correction. Times come from
`Res_Points` without tuning a delay against labels.

The host FFT and bandpass are excluded. The test supplies unfiltered samples
multiplied by twice the upstream block size to match the gate threshold's
scale factor. These results therefore characterize the gate at this input
boundary. They cannot rank the complete application.

## Results

Chronological one-to-one micro F1 (%) at ±5 ms. BakTune uses normal snare,
finger bass and strum guitar with the tempo inputs in
`reabeat_compare.takes`. Snares use the four original synthetic cases
and [the decay sweep](snare_decay.md) with seeds 101–110. The 30 seed/decay
combinations share ten underlying seeds. They provide repeated stress tests.

| Material | Takes | Labels | Level-adapted | Fixed | BakTune | Native level-adapted | Native fixed | Native BakTune |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| IDMT bass | 17 | 948 | 9.74 | 6.28 | 19.88 | 9.69 | 6.07 | 19.81 |
| IDMT guitar | 8 | 996 | 45.41 | 62.62 | 68.51 | 45.43 | 62.76 | 66.48 |
| Snare, seed 7 | 4 | 56 | 87.50 | 90.20 | 100.00 | 87.50 | 90.20 | 100.00 |
| Snare, decay 42 | 40 | 560 | 87.50 | 90.20 | 100.00 | 87.50 | 90.20 | 100.00 |
| Snare, decay 20 | 40 | 560 | 87.50 | 89.49 | 98.55 | 88.29 | 88.55 | 99.28 |
| Snare, decay 14 | 40 | 560 | 86.64 | 83.20 | 96.77 | 87.66 | 84.23 | 97.34 |

At ±2 ms the fixed gate scored 58.34% on matched guitar and BakTune strum
55.85%. At ±5 ms BakTune picked scored 68.88% there. The conclusion changes
with tolerance and style. Bass timing remains weak across all methods at ±5 ms.
At ±30 ms, matched bass reached 38.96%, 29.75% and 78.79% respectively.
The script also prints ±10 ms, prediction counts and ±5 ms precision/recall.
