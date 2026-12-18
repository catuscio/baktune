# Low drum timing and retrigger tests

The first test synthesizes every note. The second injects paired acoustic
kick excerpts and, in a separate arm, synthesizes a tom with a delayed
second view. Neither test uses human onset labels or evaluates an edited mix.

Use the same frozen builds and Python environment as the
[kit comparison](kit_transfer.md#held-out-comparison). From the repository
root set `build` to the chosen checkout. The second command takes two
locally supplied, time-aligned mono WAVs of the same kick with equal sample
rate and length. Substituting another recording changes the extracted
examples and digest. No source recordings are included.

```sh
export PYTHONPATH="$build/scripts:$PWD/research"
python research/low_drum_transfer.py --split test
python research/recorded_kick.py "$inside" "$outside" --split test
```

Use `--split dev` for development. Test harness SHA-256 prefixes were
`1d314e96` and `46907cbd` respectively. The subsequent optimized build in
the kit comparison reproduced both v21 test JSON reports byte for byte.
Local instrumentation confirmed identical per-track onset records in
the first test and identical ordered fused records in the second.

## Single microphone, synthetic

Seeds 4221–4224 for development and 95731–95734 for confirmation. Each
voice has 24 tracks across 24, 44.1 and 48 kHz, bright and 325 Hz
low-pass attacks, and four seeds. Each track has 30 shuffled slots of
650 ms, with noise and PCM24 output. Each condition has 120 slots per
voice. Single strokes and identical delayed copies at gain 0.32
(8–47 ms) have one expected hit. Doubles 35–112 ms apart use independent
hits at relative gains 1, 0.55 or 0.27, or the same waveform at 0.55.
There are 1,200 labelled hits per voice. Pooled F1 uses one-to-one matches
within each slot, with the tolerance shown. Counts are TP / FP / FN.

| Voice | Normal detector | F1 ±2 ms | ±5 ms counts | F1 ±5 ms | F1 ±10 ms |
| --- | --- | ---: | ---: | ---: | ---: |
| Kick | Preview 11 | .8193 | 897 / 0 / 303 | .8555 | .8555 |
| Kick | v4 and v21 | .8526 | 1090 / 30 / 110 | .9397 | .9457 |
| Tom | Preview 11 | .8190 | 883 / 0 / 317 | .8478 | .8478 |
| Tom | v4 and v21 | .4789 | 1034 / 17 / 166 | .9187 | .9231 |

At ±2 ms the newer tom detector produced only 539 matches, 512 extras
and 661 misses, down from 853 matches. The improved ±5 ms score does
not establish sample-accurate tom timing. At ±5 ms, missed hits in the
0.27 double condition fell from 120 per voice to 57 kick and 71 tom.
Echo slots added 9 false kick and 4 false tom hits versus zero each in
Preview 11. Low-pass attacks account for 104 of 110 kick misses and 149
of 166 tom misses. The v21 protection policy reduced total misses to 98
and 151 while increasing extras to 372 and 209. It favors conservative
boundaries. A repeated identical sound can also be a reflection, so
source intent remains ambiguous on one microphone.

## Paired injection test

The independent slicer uses the first half of the recording for
development and the second half for confirmation. It pairs isolated
1 ms RMS rises within 12 ms, requires at least 240 ms between pairs,
and retains the inter-mic delay and relative level. The test produced
252 paired atoms at 44.1 kHz. Outside minus inside delay percentiles
10 / 50 / 90 were 0 / 0.499 / 0.998 ms. The labelled kick group onset
is the earlier of the two estimated edges. Both slices retain 4 ms of
pre-roll. The tom control uses generated oscillators, noise and delayed
spill. Combined PCM and label digest prefix `3c5675de` matched all builds.

Development used seeds 6201–6204, test used 9201–9204. Each voice has
384 slots of 750 ms, evenly divided among single hits, one-mic echoes,
two-mic echoes and doubles. Reflections lag 8–45 ms at gain 0.17–0.45.
Doubles are 32–95 ms apart. The 480 reference times per voice reflect
the injected schedule, with channel-specific offsets for individual
mics. The score greedily removes the nearest marker within tolerance for
each reference in temporal order. Every unused marker counts as an extra.

| Voice | Build | Mic 1 ±5 ms | Mic 2 ±5 ms | Combined ±5 ms | Combined F1 ±5 / ±10 ms |
| --- | --- | ---: | ---: | ---: | ---: |
| Sampled kick | Preview 11 | 422 / 9 / 58 | 423 / 8 / 57 | 425 / 437 / 55 | .6334 / .6393 |
| Sampled kick | v4 and v21 | 466 / 27 / 14 | 477 / 51 / 3 | 475 / 71 / 5 | .9259 / .9357 |
| Synthetic tom | Preview 11 | 436 / 0 / 44 | 428 / 0 / 52 | 440 / 424 / 40 | .6548 / .6562 |
| Synthetic tom | v4 | 480 / 5 / 0 | 477 / 2 / 3 | 480 / 28 / 0 | .9717 / .9717 |
| Synthetic tom | v21 | 480 / 5 / 0 | 477 / 2 / 3 | 480 / 43 / 0 | .9571 / .9571 |

Combined means the sorted union with duplicates preserved in Preview 11
and the normal fusion stream in v4 and v21. Much of the gain comes from
removing duplicate markers. At ±5 ms 419 of the legacy kick extras and
all 424 tom extras were within 8 ms of a reference. Individual microphones
show the recall cost of the legacy threshold and the extra detections
from the new one. The v21 fused kick stream still has 71 extras versus
27 on the inside mic alone and 51 on the outside. It also misses two
more than the outside mic. Tom fusion gained 15 extras over v4, including
13 in double slots. This arm represents two views of one tom. The kit
test scores two independent tom voices separately.

Detail mode retains many review candidates. At ±5 ms v21 combined
kick detail yielded 475 / 656 / 5 and tom detail 480 / 220 / 0.
Repeated draws from a single recording, isolated edge selection and
artificial echoes limit generalization to live performances.
