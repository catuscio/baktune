# Bass timing transfer and annotation sensitivity

## Decision

Retain the hybrid detector. A midpoint between the two generations of
detectors gained 0.003 F1 at ±5 ms on 17 IDMT bass development recordings
but lost 0.163 on synthetic signals. Timing inferred from a repeating
pulse scored much better on this annotation set while performing much
worse at finding known acoustic starts. Keep timing intent and measured
attacks separate. No detector was changed by this experiment.

## Reproduce

Use a checkout containing commit `2aedac1` and an existing local copy of
the annotated IDMT development set. The script reads the same recordings
as [the streaming diagnostic](strings_transfer.py). It runs archived
baseline source in a temporary directory and reports aggregate values.

```sh
PYTHONPATH=scripts python research/bass_transfer.py "$IDMT_ROOT"
PYTHONPATH=scripts python research/bass_transfer.py synthetic
```

The 948 IDMT starts are development annotations. The alternative methods
were proposed after inspecting aggregate results. This is an exploratory
comparison, not independent confirmation. The synthetic set uses 48 short
takes with nine starts each and eight seed families beginning at 700031 from
the [overlap generator](bass_overlap.py). Synthetic clips use direct
detection. Real tracks use the actual streaming path. All acoustic methods
use fixed parameters across recordings, without a fitted time shift.

## Annotation regularity

A diagnostic fit uses only the first half of each recording's annotations.
It searches intervals from 95 to 350 ms in 0.01 ms steps for the greatest
count of labels within 1 ms of a multiple, then takes the median ratio of
label time to its nonzero multiple. This calculation is entirely separate
from detection.

**431 of 474 second-half annotations (90.9%)** fell within 1 ms of the
predicted lattice. Only **15 of 496 measured markers (3.0%)** from the
corresponding span did. All 17 recordings have a first annotation at zero.
Neither observation establishes how the labels were produced. They show
why a missed 5 ms match cannot by itself distinguish a detector error from
an intended rhythmic position that differs from the acoustic onset.

## Results

Each cell is chronological one-to-one micro F1.

| Method | IDMT ±2 | ±5 | ±10 | ±30 | Synthetic ±5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Preview 11 | .0677 | .1960 | .3682 | .7741 | .2244 |
| Hybrid | .0718 | .1981 | .3961 | .7901 | .7775 |
| Keep corroborated hybrid markers | .0730 | .1974 | .3916 | .7886 | .6657 |
| Midpoint with Preview 11 | .0759 | .2011 | .3961 | .8035 | .6148 |
| Body level rise, 16 ms | .0688 | .1724 | .3273 | .7604 | .2775 |
| Contact rise, 6 ms | .0708 | .1703 | .3458 | .7655 | .3876 |
| Contact rise, 24 ms | .0646 | .1806 | .3345 | .7522 | .3708 |
| Median of hybrid and three rises | .0770 | .1837 | .3520 | .7717 | .4665 |
| Include already-active file boundary | .0777 | .2036 | .4010 | .7939 | .7775 |
| Diagnostic periodic clock | .1796 | .3222 | .4813 | .8291 | .4258 |

Corroboration and midpoint use monotone one-to-one pairing within 25 ms.
The midpoint retains unmatched hybrid markers unchanged. The level probes
measure 1 ms RMS or first-difference RMS, then choose the nearest positive
rise peak within 18 ms. The boundary row adds a zero marker for sustained
activity at the file edge. A censored note may already be ringing before
the recording starts. The clock estimates period and phase from detected
markers alone via circular coherence. It adjusts markers within 50 ms of
the resulting pulse for diagnosis only. Neither diagnostic is an edit rule.

## Blocked recording selection

Split the sorted 17 recordings into contiguous blocks of 5, 4, 4 and 4.
For each held-out block, choose the highest ±5 ms F1 acoustic rule on the
other three blocks, excluding the boundary and pulse diagnostics. The
winners were midpoint, midpoint, Preview 11 and Preview 11. Pooled F1 was
.1891 versus .1981 with the fixed hybrid. This split holds out whole
recordings but does not establish performer independence. A further
precision study needs recordings with independently marked acoustic starts
and a separate intended beat annotation.

## Additional acoustic probes on disjoint time spans

We split the same 17 bass files at their sample midpoints and streamed
each half independently through `_measure` at 100 BPM, finger style. We
excluded labels and estimated markers within 250 ms of either end of each
half. This yielded 451 first-half and 446 second-half labels. We used the
first half for exploration and froze the probes before checking the second.
Both halves come from the same development recordings. They share performers
and recording conditions, and earlier work used the full files.

The table gives one-to-one pooled F1. The synthetic columns use direct
detection on known injection times. All probes use audio alone.

| Probe | First ±5 | Second ±2 | Second ±5 | Second ±10 | Synthetic ±5 | Slow ±5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hybrid | .1953 | .0824 | .2017 | .3948 | .8331 | .8800 |
| Release veto | .1957 | .0826 | .2022 | .3957 | .8331 | .8800 |
| Prior-period residual | .1953 | .0499 | .1477 | .2780 | .2089 | .2880 |
| Complex spectrum | .2144 | .0521 | .1477 | .3084 | .2017 | .0000 |
| Median of hybrid, residual and spectrum | .2102 | .0586 | .1520 | .3084 | .2881 | .2560 |
| Spectrum gated by bright contact | .2081 | .0478 | .1477 | .3149 | .8331 | .8800 |

- The release veto removed candidates whose following 19–74 ms had both
  less than 30% of the preceding 19–74 ms standard deviation and weak
  periodicity (peak autocorrelation at most .45 between 2 and 33 ms).
  It removed only two markers per half. Second-half matches at ±5 ms
  stayed at 93 and first-half ±10 ms F1 fell from .3970 to .3957.
- The residual compared the waveform with its previous cycle, using the
  prior autocorrelation peak when above .30. It located the strongest rise
  in 6 ms RMS differences within ±15 ms when that rise exceeded 1.5 times
  the earlier local maximum.
- The complex spectrum probe extrapolated phase over 2 ms in 16 ms Hann
  frames at 1 ms hops. Within ±15 ms it maximized the sum of square roots
  of complex prediction error in rising bins 1–64. The gated variant only
  replaced markers when at least a third of the passage had bright tails
  and the upper bins (25–64) exceeded twice their preceding median.
- Synthetic controls used the six overlap-generator conditions, eight
  seeds beginning at 516201 with rates cycling through 24, 44.1 and 48 kHz
  (432 starts). Slow controls reused the survey generator at 48 kHz with
  note lengths of 175–425 ms in 50 ms steps and attacks of 25, 45 and
  65 ms (126 starts).

The first-half improvement from complex prediction reversed in the second
half. Gating restored synthetic performance but did not recover the
second-half losses. The release veto made no additional correct matches
at ±5 ms. We rejected all five alternatives and retained the hybrid.
These were scratch experiments. No new detector or benchmark code shipped.
