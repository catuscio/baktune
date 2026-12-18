# IDMT streaming transfer and style sensitivity

These are development recordings previously used for analysis. They support
paired regression checks. They do not establish generalization to other
players, a preferred edit, or independent ±5 ms acoustic ground truth.

## Reproduce

Set `IDMT_ROOT` to the existing local research cache. The audit expects
`bass.zip`, the guitar central directory in `tail`, ZIP ranges in
`guitar.part` and `validation/holdout.part`, extracted TXT files at the root,
WAVs 1–3 at the root and 4–8 in `validation`. This checks that particular
cache layout. No recordings ship with the script.

```sh
old=$(mktemp -d)
git archive 2aedac1 scripts assets/player | tar -x -C "$old"
PYTHONPATH="$old/scripts" python -B research/strings_styles.py "$IDMT_ROOT"
PYTHONPATH=scripts python -B research/strings_styles.py "$IDMT_ROOT"
```

The script uses the app's streaming `performance_analysis._measure` with
no tempo map. It runs every listed preset before grouping results by
technique. No note timing, beat file, pitch, or technique annotation goes
into the detector. Bass uses 100 BPM throughout for comparability with
`strings_transfer.py`, which also reports a separate whole-file path.
Rock uses the BPM in the WAV name. Metrics pool one-to-one onset matches
across takes. The output lists takes, labels, predictions and micro-F1.

## Source checks

The eight Ibanez 2820 slow rock/blues WAVs and TXT files matched the ZIP
members byte for byte. The audit checks member paths, CRCs and sizes. Every
Sonic Visualiser project references the corresponding WAV by name, rate
and length. All 996 TXT times round to the same ordered 44.1 kHz frames
as both the project and SVL XML. Track 5's project names
`rock_5_100BPM.wav` (28.8 s), and its 44 points match
`rock_5_110BPM.txt` through 25.789 s. Keep the original timestamps and
100 BPM. The filename discrepancy does not require time scaling.

All 17 bass XML files name the expected WAV. All onset lists are ordered
and in bounds. SHA-256 over consecutive WAV and label byte pairs in
numeric order gives the following local fingerprints.

- Guitar `871364eaeea97e0707952a024b815a6f74909e4e3c80d09613465f95b0b33b6f`
- Bass `edb2fa59e3d72512f4af4801aaf2afd8571a429b47d1793787f4546dada14b32`

These hashes establish local reproducibility. They do not authenticate
the original download or validate each annotation by ear.

## Streaming results

Each cell reports F1 at ±5 / 10 / 30 ms. Candidate file SHA-256 prefixes
were `42d9f237` for events, `b50d9c71` for guitar_attack,
`d247934d` for bass_overlap and `608744a2` for performance_analysis.

| Material and preset | Takes / labels | Preview 11 | Candidate |
| --- | ---: | --- | --- |
| Bass, uniform finger | 17 / 948 | .196 / .368 / .774 | .198 / .396 / .790 |
| Bass, technique with muted fallback | 17 / 948 | .167 / .305 / .643 | .184 / .367 / .744 |
| Bass, technique excluding muted | 13 / 734 | .147 / .277 / .613 | .162 / .344 / .735 |
| FS, finger | 7 / 408 | .174 / .329 / .715 | .168 / .367 / .758 |
| MU, finger | 4 / 214 | .253 / .426 / .772 | .265 / .453 / .780 |
| PK, finger | 3 / 162 | .235 / .457 / .914 | .234 / .468 / .886 |
| PK, picked | 3 / 162 | .121 / .214 / .447 | .159 / .352 / .704 |
| SP + ST, finger | 3 / 164 | .138 / .308 / .805 | .149 / .322 / .793 |
| SP + ST, slap | 3 / 164 | .128 / .260 / .648 | .151 / .279 / .715 |
| Rock, strum | 8 / 996 | .647 / .692 / .734 | .665 / .745 / .781 |
| Rock, picked | 8 / 996 | .606 / .649 / .689 | .671 / .751 / .786 |

The archive's description defines FS as finger, PK as picked, SP as
slap-pluck (50 notes) and ST as slap-thumb (114). Both slap types map
to one preset per take. Muted thumb/index playing (MU) has no dedicated
preset, so the full comparison retains finger for those four takes.
This conditional comparison assumes a known style and never picks the
highest scoring preset per recording.

The technique mapping improves over the older implementation but still
trails uniform finger. The candidate's picked bass preset returned 253
markers for 162 labels, versus 163 with finger. Even the finger-only FS
subset loses some tight matches. Rock onset labels do not establish the
correct preset. An earlier candidate with waveform refinement alone
scored .498 / .624 / .718 for picked. Adding log-spectrum landmarks and
restoring fast attacks with strong energy rises brought the ±5 ms result
to .556 on the first three takes and .689 on the other five.
Tracks 6 and 7 account for 636 of 996 points, so these pooled scores
give those performances substantial weight.
