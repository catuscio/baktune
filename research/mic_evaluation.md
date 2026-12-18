# Mic attribution probe

This isolates association after onset detection. Synthetic PCM24 files contain
one scene apiece. Each capture has an explicit, known candidate time, confidence
and relative strength. A scene passes only when every tag is assigned to the
expected primary with the expected articulation, each retained event keeps its
input frame and protection, bleed stays ineligible for automatic movement,
and all input WAV digests remain identical.

Run from the repository root with the normal DSP dependencies.

```sh
PYTHONPATH=scripts python research/mic_evaluation.py
PYTHONPATH=scripts python research/mic_evaluation.py --test
PYTHONPATH=scripts python research/mic_evaluation.py --stress
```

The baseline was frozen before changing association. Its fusion.py SHA-256 was
`4dcdf70776da4eef17c2916bfa6befcee993c800bc1b41fb523a9e1beb1da132`.
Each column uses ten seeds at 24, 44.1 and 48 kHz. Both the development
(100–109) and repeat (900–909) seeds gave these counts. Both were inspected
during development, so neither represents a blind study.

| Scene | Baseline | Revised |
|---|---:|---:|
| Delayed, inverted snare underside | 30 | 30 |
| Overhead and inverted room at 5 and 8 ms | 30 | 30 |
| Snare spill in tom mic | 30 | 30 |
| Ghost snare under kick | 0 | 30 |
| Concurrent kick, snare and snare underside | 0 | 30 |
| Two toms | 30 | 30 |
| Independent cymbal near kick | 0 | 30 |
| Snare and noisy room | 30 | 30 |
| Tom mic picking up snare during kick | 0 | 30 |
| Total per seed set | 150/270 | 270/270 |

The first revision deferred unmatched captures to other close mics and checked
correlation and role-band energy. It passed the scene set but suppressed all
30 ghosts at snare gain 0.05 in an additional stress probe. The final revision
checks the independent energy left in the secondary instrument band after
fitting one delayed, signed copy of the primary to overlapping samples.
Only the evidence calculation uses this residual.

For seeds 1000–1009 and the same three rates, the kick spill gain was fixed
at 0.18. The baseline retained no ghosts at any tested gain. The revised
classifier retained all 30 at each gain from 0.05, 0.08, 0.12, 0.16 and 0.24,
and correctly flagged all 30 pure copies at zero. **All 30 genuine ghosts at
0.02 were still tagged as bleed.** These remain protected review candidates.
The gain values are synthesis parameters, not calibrated mic levels.

These simplified scenes cannot assess detector recall, accuracy under real
room responses, listener preferences or false-positive rates in dense mixes.
Different frequency responses and reflections can defeat the single-copy fit.
A close arrival alone cannot establish a common source.
