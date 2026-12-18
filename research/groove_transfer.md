# Human MIDI schedules with reassembled acoustic hits

This is a synthetic onset test using human performance timing. The labels are
injected attack locations. They are not manual annotations of a live recording.

## Reproduction

Use [Google LLC's Groove MIDI Dataset v1.0.0](https://magenta.withgoogle.com/datasets/groove)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit to
Gillick, Roberts, Engel, Eck and Bamman, *Learning to Groove with Inverse Sequence
Transformations*, ICML 2019. Download the official 3.11 MB **MIDI-only** archive
and leave it compressed. The script verifies its SHA-256 digest. No dataset,
MIDI, audio or labels are redistributed.

Use an isolated Python 3.12 environment with BakTune's dependencies and
`mido==1.3.3`. From the current repository root run the same harness for each
frozen scripts directory using the same four local mono WAVs at the same rate.
Use a fresh temporary home to exclude installed analysis packs.

```sh
HOME="$(mktemp -d)" PYTHONPATH="$snapshot/scripts" python research/groove_transfer.py \
  "$midi_zip" "$kick_in" "$kick_out" "$snare_top" "$snare_bottom"
```

## Frozen protocol

- Take every official test `eval_session` performance sorted by ID (four
  drummers × ten grooves). Preserve the first 20 seconds of note starts,
  tempo-aware MIDI timing and linear velocity/127 gain. Use kick 36 and
  snare 37/38/40. Keep overlaps. Ignore other notes.
- Draw atoms with replacement using NumPy seed 26741, from the second halves
  of a local acoustic recording. The paired selection rules in
  [recorded_kick.py](recorded_kick.py) and [recorded_pairs.py](recorded_pairs.py)
  independently yielded 252 kick and 170 snare atoms at 44.1 kHz. Both microphone
  pairs inform selection. Only kick in and snare top enter detection.
- Place the estimated first rise on its note time, with 0.5 seconds of padding
  before the schedule and after the 20-second window. The native case uses the
  recorded slices as selected. The spill case additionally mixes in the opposite
  channel at 0.18 amplitude delayed by 3 ms. Apply a shared gain across both
  channels per case and write transient 16-bit WAVs inside a temporary directory.
- Score normal whole-song `hits.csv` samples against injected times within
  each instrument independently, earliest feasible one-to-one matching without
  latency fitting. Pool counts before computing F1. Primary tolerance ±5 ms.
  Low velocity means ≤45. Pair recovery requires both hits of a one-to-one
  kick/snare pair separated by ≤10 ms. Two cases share each underlying schedule.

## Results

The candidate scripts manifest SHA-256 was
`70224d3b0eb98a7ce71e571b2e31c9d08f24719cd889635f8b1bf67679ec219b`.
Each condition has 1,277 kicks and 1,360 snare events.

| Case | F1 ±2 / 5 / 10 / 30 ms (%) | TP / FP / FN at ±5 ms | Both at ±5 ms | Low velocity at ±5 ms |
|---|---|---|---|---|
| 2aedac1 native | 86.79 / 89.26 / 89.76 / 89.80 | 2136 / 13 / 501 | 21/38 | 680/1160 |
| Candidate native | 94.76 / 97.83 / 98.29 / 98.33 | 2550 / 26 / 87 | 35/38 | 1075/1160 |
| 2aedac1 spill | 68.31 / 70.83 / 71.20 / 71.31 | 1939 / 899 / 698 | 19/38 | 487/1160 |
| Candidate spill | 87.45 / 90.42 / 91.27 / 91.34 | 2533 / 433 / 104 | 30/38 | 1061/1160 |

At ±5 ms, F1 increased for each of the four drummers in both cases. Native
precision fell from 99.40% to 98.99% while recall rose from 81.00% to 96.70%.
Native kick F1 at ±2 ms fell from 95.86% to 95.70%. In the spill condition,
kick false positives at ±5 ms fell from 899 to 384, while snare false positives
rose from zero to 49. Unmatched detections need not correspond to silence
because the acoustic slices retain some original background.

Three additional interleaved runs per build produced identical result JSON
within each build. Median wall time for all 80 cases rose from 2.88 s (range
2.87–2.97) to 3.55 s (3.39–6.46). These times include startup, atom selection,
assembly and file I/O on a shared Mac. They are not real-time audio latency.

These private atoms were used in earlier stress probes. New MIDI schedules
test combinations, not new recording rooms. Results depend on the user's
atom bank. The snare sound is reused across articulations and gain does not
recreate velocity-dependent timbre. Cropped decays, residual spill in the
slices, approximate first rises and fixed simulated leakage limit transfer
to acoustic sessions. No editing or listening decisions are evaluated here.
