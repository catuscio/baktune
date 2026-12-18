# Timing on pitched acoustic guitar

The [AG-PT-set recording and annotation release](https://zenodo.org/records/10159492)
by Domenico Stefani, Luca Turchet and the Creative, Intelligent, and
Multisensory Interactions Laboratory is available under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
See the [onset annotation study](https://domenicostefani.com/publications/2024AM-preciseonset.pdf).
We selected clips, resampled a comparison copy and computed statistics.
This repository contains neither the recordings nor derivative clips.

## Paired test

For each player ID and each of natural harmonics, palm mute, picking by
the bridge and picking over the soundhole, select the filename with the
lowest SHA-256 of `bak20261219-` followed by the filename. Development uses
IDs 0, 2 and 4 (12 mono files, 622 labels). Evaluation uses IDs 1, 3, 8
and 10 (16 files, 603 labels). The sets have disjoint guitar IDs as well.
These are metadata identifiers. This is a sample of four techniques.
The results cannot establish performance on full songs or other players.

Use the two CSVs `files.csv` and `note_labels.csv` from the dataset root
and individual WAVs under `stems/`. The script checks every selected file
against the metadata hash before reading it. To include the Lua algorithms,
use the pinned [ReaBeatDetective](reabeat.md) and [MK Slicer](mkslicer.md)
sources and their documented Lua environment. Both flags are optional.

```sh
old=$(mktemp -d)
git archive 2aedac1 scripts assets/player | tar -x -C "$old"
PYTHONPATH="$old/scripts:research" python research/precise_guitar.py "$AG_PT" --split test
PYTHONPATH=scripts:research python research/precise_guitar.py "$AG_PT" --split test \
  --reabeat "$REA_BEAT" --mkslicer "$MK_SLICER"
```

The product path uses streaming `_measure`, guitar picked, 100 BPM
throughout and no optional models. Native input is mono 48 kHz. The common
input uses the same 22,050 Hz PCM24 bytes for all detectors, including
the pinned ReaBeatDetective core. Its analysis rate motivates this copy.
MK Slicer also runs at the native rate. Each score pairs sorted predictions
and original sample annotations one-to-one within each recording. Report
micro F1 over the pooled counts. The primary tolerance is ±5 ms.

We fixed the split, three algorithms and tolerance before scoring the test
files. The earlier adaptive prototype used waveform refinement alone on
picked guitar. The selected version uses log-spectrum landmarks as well,
and restores a quick re-pick with a strong local rise. A subsequent fix
for a hard cut in a separate synthetic regression rejects spectral peaks
followed by silence. Re-running both splits yielded byte-identical result
JSON. Release detector SHA-256 prefix `b50d9c71ab40`.

| Method | Rate (Hz) | ±2 ms | ±5 ms | ±10 ms | ±30 ms | TP / FP / FN at ±5 ms |
|---|---:|---:|---:|---:|---:|---|
| Preview 11 | 48,000 | 61.68% | 84.69% | 84.83% | 84.97% | 600 / 214 / 3 |
| Early adaptive prototype | 48,000 | 49.37% | 66.56% | 90.69% | 94.95% | 422 / 243 / 181 |
| Preview 12 | 48,000 | 70.78% | 91.21% | 95.17% | 95.17% | 576 / 84 / 27 |
| MK Slicer level-adapted | 48,000 | 76.29% | 82.16% | 84.06% | 85.14% | 518 / 140 / 85 |
| MK Slicer fixed | 48,000 | 6.67% | 15.83% | 26.94% | 28.06% | 57 / 60 / 546 |
| Preview 11 | 22,050 | 62.94% | 85.01% | 85.01% | 85.15% | 601 / 210 / 2 |
| Preview 12 | 22,050 | 69.28% | 94.24% | 96.32% | 96.32% | 589 / 58 / 14 |
| ReaBeatDetective | 22,050 | 70.63% | 81.35% | 92.08% | 96.04% | 493 / 116 / 110 |
| MK Slicer level-adapted | 22,050 | 75.81% | 82.00% | 84.06% | 85.17% | 517 / 141 / 86 |
| MK Slicer fixed | 22,050 | 5.56% | 15.00% | 26.94% | 28.06% | 54 / 63 / 549 |

At native rate, Preview 12 increased ±5 ms precision from 73.71% to
87.27% and reduced recall from 99.50% to 95.52%. All four held-out IDs
had higher pooled F1 at that tolerance. The mean of per-take F1 values
was 92.44% and the lowest was 72.00%. MK Slicer's level-adapted gate
led at ±2 ms at both rates. These are offline detector measurements.
They exclude DAW behavior, edited audio, commercial products and
listening quality. [GuitarSet](real_model_validation.md) illustrates
how the numbers change on denser recordings and different annotations.
