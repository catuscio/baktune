# Onset survey comparison

Run `python research/survey_comparison.py "$(mktemp -d)/comparison"` from
the repository with commit `2aedac1` available locally. The generated folder
contains the identical [holdout](onset_holdout.md) for all methods and two
JSON reports. No live audio or models are involved. This reuses a measured
test set and does not constitute fresh independent validation.

Primary scoring uses chronological one-to-one micro F1. Misses, extra
predictions, mean absolute error (MAE) and P95 are at ±10 ms. Both error
statistics are in ms and include only matched pairs.

| Input | Method | ±2 | ±5 | ±10 | Miss / extra | MAE | P95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Snare | Baseline | .6953 | .7344 | .7344 | 68 / 0 | .917 | 2.026 |
| Snare | 16 ms / 48% | .7266 | .7865 | .7865 | 57 / 0 | .983 | 2.146 |
| Snare | 16 ms / 25% | .7774 | .9154 | .9154 | 16 / 11 | 1.119 | 2.618 |
| Snare | MaxFlux + baseline | .6923 | .8182 | .8671 | 38 / 0 | 1.515 | 5.459 |
| Snare | Adaptive | .9251 | .9446 | .9446 | 17 / 0 | .353 | 1.121 |
| Bass | Baseline | .1242 | .1863 | .3851 | 50 / 49 | 4.662 | 9.521 |
| Bass | MaxFlux + baseline | .0800 | .1500 | .3200 | 49 / 87 | 4.884 | 9.510 |
| Bass | Adaptive | .8148 | .9630 | 1 | 0 / 0 | 1.064 | 4.667 |
| Guitar | Baseline | .5370 | 1 | 1 | 0 / 0 | 1.936 | 2.996 |
| Guitar | MaxFlux + baseline | .5370 | 1 | 1 | 0 / 0 | 1.936 | 2.996 |
| Guitar | Adaptive | 1 | 1 | 1 | 0 / 0 | .049 | .160 |

The two 16 ms variants use eight hops of the pinned snare detector with a
fraction of its 97th-percentile peak. MaxFlux uses the existing isolated
refinement rule. The secondary assignment maximizes match count, then
minimizes total absolute error. It gave identical MAEs at ±2/5/10 ms. At
±30 ms the 16 ms / 25% snare MAE changed from 1.376 to 1.119 ms.
Reports also contain take macro F1, worst take, signed bias and P95.

## Independent bass duration and attack sweep

Seven 48 kHz notes with 250 ms spacing, abrupt release, vibrato and a fixed
pitch pattern. Each cell is adaptive F1 at ±5 ms. Baseline scored zero in
every cell. The same phrase is reused across cells.

| Duration | 2 ms ramp | 25 ms ramp | 45 ms ramp |
| --- | ---: | ---: | ---: |
| 175 ms | 1 | 1 | 1 |
| 250 ms | 1 | .714 | .714 |
| 325 ms | 1 | .500 | .143 |
| 375 ms | 1 | .714 | .143 |
| 425 ms | 1 | .714 | .000 |

With the 25 ms ramp the nearest baseline candidate for notes two to seven
moved from +58 to +108 ms when duration increased from 325 to 375 ms.
This is consistent with a response to the previous note ending. Nearest
times can reuse detections and are diagnostic only. A global offset would
not generalize. Long overlapping slow attacks still require manual review.
