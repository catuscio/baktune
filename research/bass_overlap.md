# Bass overlap ablation

**Initial research variant.** The gated predictor recovered all seven attacks in the
425 ms / 45 ms development case at ±2 ms. It also pulled one correct onset
too early on an unseen abrupt-release take. The subsequent hybrid validation below covers the revised detector.

## Protocol

From the repository root, using the default NumPy and SciPy environment:

```sh
d="$(mktemp -d)"
python research/bass_overlap.py dev "$d/dev.json"
python research/bass_overlap.py test "$d/test.json"
```

The baseline is the adaptive finger-style detector in this working tree.
Primary outcome is micro F1 at ±5 ms on synthetic starts. The reports
include ±2 and ±10 ms and counts of takes with lower F1 than baseline.
Development seeds 33701–33709 and the known [survey phrase](survey_comparison.md)
were used before evaluating seeds 80211–80234 once. The original script SHA-256
before test was `6628abd749c4de43c462b4df3af04f29e4ce37dacf283213bd78dfedc463f9b5`.
Treat these seeds as observed for future work.

Each test condition uses 24 nine-note mono takes at 24, 44.1 and 48 kHz
with random initial phases, pitches, gains, harmonic counts and attack
ramps of 1–50 ms. Variants share note schedules. These are 24 seed
families, not 144 independent performers. The release condition ends
notes abruptly after 220–280 ms, close to the next attack. Overlapping
notes last 310–460 ms and fade over their last 12 ms. Effects combine
saturation, low-pass and a 57 ms reflection. Noise spans 25–44 dB SNR.

## Methods

The [derivative](string_candidates.md) variant backtracks to a sharp change
in third differences. The new predictor averages short blocks to roughly
3 kHz and uses ridge regression on the preceding tail. A six-millisecond
history predicts samples approximately two milliseconds ahead. A persistent
rise in prediction error proposes an earlier attack. The gated variant also
checks body gain, persistence and local level to suppress responses to the
previous release. Each variant only refines existing markers and cannot
recover a missing candidate.

| Held-out condition | DSP | Derivative | Prediction | Gated | Worse takes, gated vs DSP |
| --- | ---: | ---: | ---: | ---: | ---: |
| Isolated | .958 | .958 | 1.000 | 1.000 | 0 |
| Abrupt release | .631 | .802 | .719 | .778 | 1 |
| Overlap | .642 | .847 | .837 | .833 | 0 |
| Overlap + noise | .603 | .598 | .758 | .753 | 0 |
| Overlap + effects | .657 | .861 | .856 | .833 | 0 |
| Overlap + noise + effects | .650 | .646 | .820 | .796 | 0 |

Gating reduced abrupt-release regressions from four takes to one, at a
cost in the overlap conditions. On release seed 80212 at 44.1 kHz the
seventh note moved from +3.1 to −10.5 ms. The per-take ±5 ms F1 fell
from .667 to .556. Gated performance was worse than DSP for one release
take at ±10 ms and none at ±2 ms. The derivative variant regressed on
one noisy take in each noise condition. Revisit release rejection using
new seed families and independent recordings before product integration.
No customer recordings or learned weights were used.

## Follow-up validation of the guarded predictor

The first experiment above refers to the original research variant.
Inspection of seed 80212 showed a brief forecast error before the actual
attack while the local waveform level was falling. The revised probe
demands sustained prediction error or rising energy, and rejects large
level drops. This fixed the observed early shift. A separate run on
48 new seed families (420011–420058) improved aggregate ±5 ms F1 from
.6982 to .8181. Two release takes declined. The paired 95% bootstrap
interval for the improvement was +.0998 to +.1407.

The predictor alone still underperformed the Preview 11 detector at
±5/10/30 ms on the previously annotated bass development set. Keeping
the spectral center of each accepted attack recovered much of this gap.
With the waveform adjustment enabled, matched ±30 ms events were late
by 4.07 ms on average. Using their spectral centers reduced this bias
to 1.52 ms. Neither timing convention works equally well on all attacks.

## Hybrid timing selection

The hybrid checks the preceding 30 ms of signal, ending 10 ms before
each spectral peak. If at least one third of accepted peaks have
substantial preceding upper partials in 1.5–5 kHz above estimated noise,
the passage retains its accepted spectral centers. Otherwise the local
predictor refines the waveform markers. The choice is passage-wide,
so a different listening window may produce different markers. This
measurement does not authorize edits.

An initial test on seeds 520031–520078 found a serious failure. A cut
in the preceding waveform could mimic bright harmonic content, reducing
the worst release take from .375 to .222. The final candidate excludes
impulsive tails with peak second differences above 12 standard deviations.
It was then evaluated on fresh seeds 660031–660078. Reproduce from the
repository root with a new output path:

```sh
d="$(mktemp -d)"
python research/bass_overlap_validation.py "$d/guard.json"
python research/bass_overlap_validation.py "$d/hybrid.json" --hybrid
```

Each synthetic condition uses 48 paired takes with nine starts each.
Baseline is the adaptive waveform detector before the hybrid. Each
interval is a 95% percentile interval on the micro F1 difference at
±5 ms, using 4,000 paired resamples of whole seed families. These
intervals reflect synthetic variation only.

| Condition | Baseline F1 | Hybrid F1 | Precision before / after | Worst F1 before / after | Difference interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Isolated | .955 | .999 | .956 / 1 | .778 / .941 | +.028 to +.061 |
| Abrupt release | .666 | .759 | .709 / .809 | .250 / .471 | +.061 to +.128 |
| Overlap | .632 | .839 | .634 / .842 | .222 / .556 | +.168 to +.246 |
| Overlap + noise | .610 | .746 | .705 / .863 | .286 / .364 | +.102 to +.172 |
| Overlap + effects | .616 | .803 | .616 / .803 | .333 / .444 | +.148 to +.229 |
| Overlap + noise + effects | .577 | .746 | .611 / .790 | .286 / .429 | +.134 to +.207 |

Overall F1 increased from .6782 to .8179 (difference +.1148 to +.1657).
Of 288 comparisons, 191 improved, 96 tied and one abrupt-release take
lost .118 F1. Before product integration, local CPU time for 864 seconds
of synthetic audio was 1.316 seconds to detect candidates and a further
.227 seconds for the hybrid. The original seven 425 ms / 45 ms synthetic
starts are development cases, not part of these results.

### Existing annotated bass development data

The 17 local IDMT bass files contain 948 annotations. They were used for
diagnosis and policy development, so treat these figures as exploratory.
Only aggregate results are reported. F1 uses one-to-one chronological
matching and finger style. The spectral-only row retains the waveform
acceptance check.

| Detector | ±2 ms | ±5 ms | ±10 ms | ±30 ms |
| --- | ---: | ---: | ---: | ---: |
| Preview 11, 2aedac1 | .0684 | .1981 | .3720 | .7803 |
| Adaptive waveform | .0793 | .1863 | .3407 | .7597 |
| Predictor alone | .0772 | .1904 | .3438 | .7586 |
| Accepted spectral centers | .0741 | .2007 | .3963 | .8029 |
| Hybrid | .0721 | .1997 | .3973 | .7957 |

The hybrid's ±5 ms gain over Preview 11 is only .0016. The adaptive
waveform variant still has higher ±2 ms F1, and accepted spectral centers
score higher at ±5 and ±30 ms. Performance at tight tolerances remains
poor on this real development data. Independent recorded takes and
listening evaluation are still needed.
