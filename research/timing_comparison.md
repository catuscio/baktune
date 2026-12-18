# Synthetic timing decisions

Run `PYTHONPATH=scripts .venv/bin/python research/timing_comparison.py` from the repository root (CPython 3.12.13, NumPy 2.5.5, working tree over 2aedac1). No recordings, model, renderer or approvals are involved.

## Original comparison

24 seeds (601–624), 48 kHz, 125 ms grid, four alternating pocket offsets with jitter and reversed sign on alternating takes. Each take contains 48 main hits plus three additional flam strokes, four missing references and five deliberately displaced main hits (±24 ms). Both strokes in each flam are marked protected in advance. The synthetic target is the exact original timing before those 120 perturbations, including all jitter. Primary metric is undesired movement >3 ms on the other 1,104 hits. Misses count perturbations moved ≤3 ms. MAE measures all 1,224 absolute deviations from target after movement.

| Method | Undesired | Misses | Protected hits moved | Gaps below 12 ms | MAE ms |
|---|---:|---:|---:|---:|---:|
| Dry | 0 | 120 | 0 | 0 | 2.353 |
| A | 1088 | 0 | 144 | 65 | 7.919 |
| B | 861 | 6 | 0 | 0 | 7.548 |
| C | 0 | 0 | 0 | 0 | 0.967 |

A applies 70% nearest-grid movement to every event, deliberately ignoring protection. B assigns eligible attacks one-to-one within 85 ms and chooses dry, grid, or reference shifts within 35 ms, with minimum 12 ms spacing. Missing matches stay dry. C uses the source planner with local pocket estimates, partial shifts, a dead zone and geometric join risk. These differences confound individual component effects. C has an advantage on this explicitly repetitive, well-annotated fixture. Zero unintended shifts does not imply perfect correction. Separate alignment diagnostic on all hits including flams counted 168 extra reference uses for conventional global DTW with absolute-time cost versus zero for sparse one-to-one matching. DTW must repeat references here since the input lengths differ.

For a separate synthetic 55 Hz bass starting 12 ms before a 120 Hz kick (2 ms rise), positive energy-rise centroid offsets relative to the kick were −8.29, −3.75, +1.08 and +3.46 ms for bass rises of 2, 15, 35 and 50 ms. These are signal landmarks, not perceptual ground truth. No physical starts or edits use these landmarks. Missing evidence includes human timing judgments, varying pocket, uncertain detections, actual splice damage and blinded listening.

## Reference drift stress test

The original results above were unchanged on rerun. In a separate synthetic ablation,
the planner rejected a nonzero referenced move unless it strictly reduced the absolute
timing difference after subtracting the local pocket. Grid-only moves were unchanged.

| BPM | Guide drift amplitude (ms) | Matched | Moves before → after | Moves worsening residual before → after |
|---|---:|---:|---:|---:|
| 120 | 5 | 3,995 | 1,335 → 1,335 | 0 → 0 |
| 120 | 30 | 3,824 | 1,196 → 1,184 | 12 → 0 |
| 72 | 55 | 3,960 | 1,290 → 1,242 | 50 → 0 |

Each condition used 50 sequences of 80 quarter notes at 48 kHz. For each NumPy
`default_rng` seed 24501–24550, the guide drift was amplitude × sin(0.33 × index)
plus 1 ms Gaussian noise, rounded to samples. The performance followed it with
a repeating [14, −14, 10, −10] ms offset plus 11 ms Gaussian noise rounded to
milliseconds. The four positions had distinct pocket keys. Hits at least 10% of
a beat from the grid were flagged as edges. Both runs used the same matches
and scoring. The control omitted only the residual guard in `core.quantize.plan`.

At 72 BPM, the guard lowered mean absolute pocket residual by 0.025 ms across
matches and raised mean absolute grid error by 0.025 ms. Requiring the raw
distance to shrink too would have penalized intentional timing offsets, raising
pocket error by 0.161 ms at 5 ms drift versus the control. These are planner
decisions on known timestamps. They do not establish listening preference.
