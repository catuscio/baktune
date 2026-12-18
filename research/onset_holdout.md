# Synthetic onset holdout

Run from a checkout with commit `2aedac1` available locally and the project's
NumPy and SciPy environment active.

```sh
python research/onset_holdout.py "$(mktemp -d)/data" --compare
```

The script generates separate development and test manifests, checks for shared
recordings and identifiers, then runs the pinned baseline and working tree in
separate processes. The baseline uses a temporary Git archive. No checkout,
network access, recordings or model downloads are required. The output directory
contains both sets of WAVs and the two reports `base.json` and `current.json`.

## Local result

Preview 11 repository baseline vs the subsequent adaptive DSP working tree,
macOS arm64, Python 3.12.13. Each split has 24 mono 24-bit WAVs at 24, 44.1 and
48 kHz. The splits use different random seeds and share the same synthesis
method. The primary metric is one-to-one F1 within 5 ms of synthesis start on
the test split. Bass uses finger style, guitar uses strum, and snare uses
normal screening. Rows marked as subsets overlap their instrument totals.

| Instrument | Starts | Baseline F1 | Adaptive F1 | Adaptive misses / extra |
| --- | ---: | ---: | ---: | ---: |
| Bass | 81 | 0.1863 | 0.9630 | 3 / 3 |
| Bass subset, 14–41 ms ramp | 27 | 0.5556 | 0.8889 | 3 / 3 |
| Guitar | 54 | 1.0000 | 1.0000 | 0 / 0 |
| Snare | 162 | 0.7344 | 0.9446 | 17 / 0 |
| Snare subset, decay coefficient 14 | 54 | 0.7143 | 0.8750 | 12 / 0 |
| Snare subset, decay coefficient 20 | 54 | 0.7442 | 0.9811 | 2 / 0 |
| Snare subset, decay coefficient 42 | 54 | 0.7442 | 0.9714 | 3 / 0 |

Across 89.684 seconds of test audio, median CPU time over three runs fell
from 0.159 to 0.091 seconds. Median elapsed time fell from 0.156 to 0.088
seconds. Timings cover WAV reads and detection only. They exclude startup,
manifest validation, scoring, microphone fusion, planning and rendering.

The snare tracks mix short pairs, rolls, quiet hits and ringing tails.
String tracks include repeated notes, slides, pick noise and slow attacks.
These tests cannot establish performance on real bands, perceptual timing,
edit quality or listener preference. Use new seeds or new recordings for
future independent validation if tuning against these test results.
