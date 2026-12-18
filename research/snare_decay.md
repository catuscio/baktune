# Snare decay and retrigger experiments

Run these from the source root with the project's NumPy and SciPy environment. The survey needs local Git history for `2aedac1`. The transfer test needs no history or audio files.

```sh
PYTHONPATH=scripts python research/snare_decay.py > /tmp/snare-survey.json
PYTHONPATH=scripts python research/snare_transfer.py --split dev > /tmp/snare-dev.json
PYTHONPATH=scripts python research/snare_transfer.py --split test > /tmp/snare-test.json
PYTHONPATH=scripts python -m unittest test_drum_onsets
```

## Survey replay

The original study used seeds 101–110 and 560 annotated hits at each exponential decay coefficient. The following are chronological one-to-one micro F1 percentages at ±5 ms. The first six rows reproduce all 18 published percentages after rounding to two decimal places. The script raises an error on a missing, duplicate or mismatched survey cell. The adaptive row comes from the current normal detection policy and is allowed to change.

| Method | 42 | 20 | 14 |
|---|---:|---:|---:|
| 64 ms / 48% | 73.87 | 75.00 | 74.72 |
| 60 ms / 48% | 90.20 | 90.20 | 90.20 |
| 24 ms / 25% | 100.00 | 84.09 | 78.20 |
| 16 ms / 25% | 100.00 | 76.48 | 67.52 |
| MaxFlux | 52.19 | 57.14 | 29.04 |
| MaxFlux + DSP | 88.57 | 93.33 | 68.85 |
| Adaptive | 100.00 | 99.28 | 97.34 |

| Adaptive decay coefficient | F1 ±2 / 5 / 10 ms | TP / FP / FN ±5 ms |
|---|---|---|
| 42 | 1 / 1 / 1 | 560 / 0 / 0 |
| 20 | .99281 / .99281 / .99281 | 552 / 0 / 8 |
| 14 | .96975 / .97342 / .97342 | 531 / 0 / 29 |

At decay 14, the 16 ms / 25% variant matched 529 hits and added 478 false positives. The survey is a regression check against known conditions.

## Transfer and ablation

Four-second mono clips use 24, 44.1 and 48 kHz PCM24. They cover steady and amplitude-modulated noise controls, isolated decays, modulated ringing, white-noise pairs, low-pass pairs, tonal pairs, quieter second strokes and four-hit rolls. The decay coefficients vary from 8 to 35 per second. Pair intervals vary from 15 to 45 ms, roll intervals from 45 to 77 ms. Each clip is normalized independently. The same generator and rate variants share structure, so these counts do not establish statistical independence.

Development used seeds 700–711 (324 clips). A separate run used seeds 58001–58036 (972 clips, 13,608 annotated strokes). The off worker disables only the secondary envelope confirmation. A prior local source snapshot (flux SHA-256 prefix `4d55be4433`) yielded identical peak, policy and strong-frame lists to the off worker on every clip. The current snapshot (`628ea19529`) was replayed separately after a metadata change, with identical test results. For an optional external comparison, add `--baseline "$TRUSTED_SCRIPTS"` with a trusted checkout's scripts directory. It must provide the same detector and selection interfaces. The off worker is sufficient to reproduce the comparison below.

| Split and policy | F1 ±2 / 5 / 10 ms | TP / FP / FN ±5 ms |
|---|---|---|
| Dev normal off | .87981 / .90401 / .90593 | 3772 / 37 / 764 |
| Dev normal on | .89018 / .91416 / .91606 | 3850 / 37 / 686 |
| Test peaks off | .73536 / .75362 / .75616 | 11593 / 5565 / 2015 |
| Test peaks on | .74055 / .75887 / .76139 | 11723 / 5565 / 1885 |
| Test protect off | .75285 / .77155 / .77415 | 11591 / 4847 / 2017 |
| Test protect on | .75809 / .77684 / .77943 | 11721 / 4847 / 1887 |
| Test normal off | .88178 / .90262 / .90501 | 11308 / 140 / 2300 |
| Test normal on | .89094 / .91191 / .91429 | 11522 / 140 / 2086 |
| Test edit off | .44221 / .44746 / .44746 | 3922 / 0 / 9686 |
| Test edit on | .43056 / .43550 / .43550 | 3788 / 0 / 9820 |

Peaks are the initial detector output before candidate filtering. Protect favors recall. Edit selects only eligible anchors. All policies are scored against all synthesis starts for comparison. In particular, an edit match does not establish that moving the onset would be appropriate.

No prior peak with confidence ≥0.80 lost its exact sample coordinate among 3,203 development and 9,635 test strong peaks. No previously normal strong timestamp disappeared from the normal list. Recovery added zero editable timestamps and removed 57 development and 134 test timestamps. This explains the lower edit coverage. In test clips containing ornaments, 1,938 timestamps still passed the edit policy, down from 2,072. A missed quiet partner can leave a stroke apparently isolated. The quiet-second-stroke group still missed 826 of 1,944 at ±5 ms. Normal false positives include 38 on ringing and 71 on amplitude-modulated noise. Protection, multichannel agreement, edit planning and independent rendering checks remain separate decisions. No real drum accuracy, performed timing intent or listening quality follows from these synthetic results.
