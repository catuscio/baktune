# Simultaneous drum strokes and microphone spill

These controlled tests ask how often a detector suppresses a genuine second
stroke when it tries to remove leakage. All sources are synthetic. Use the
same NumPy and SciPy versions for both revisions and set `PYTHONPATH` to
each revision's scripts directory. Preview 11 (`2aedac1`) supports the kit
tests. The other two require the onset and fusion APIs.

```sh
export PYTHONPATH=scripts
python research/kit_transfer.py --split dev
python research/kit_transfer.py --split dev --soft
python research/spill_ensemble.py --split dev
python research/spill_stress.py --split dev
```

Use `--split test` for confirmation after choosing a detector. Compare the
JSON input digests across revisions. Multiple conditions reuse the same
underlying notes, so slot counts describe paired stress cases and should
not be used as independent observations for confidence intervals.

| Test | Dev / test seed start | Dev input SHA-256 prefix |
| --- | --- | --- |
| Six mics | 45310 / 95310 | 77155927 |
| Six mics, soft | 403051 / 903051 | 8539b364 |
| Three or four mics | 680531 / 830921 | 1b06e234 |
| Two mics | 7400 / 8400 | aa1a1f70 |

## Six microphones

The production analysis writes markers for five voices including two
independent toms and two microphones on one kick. Each take varies gain,
polarity, delay, filtering, reflection and sympathetic tom resonance.
The standard set uses six takes at 24, 44.1 and 48 kHz. The soft variant
uses one take per rate with a seed stride of 938, oversamples simultaneous
patterns and sets secondary gains to 0.04, 0.12 or 0.24 against a primary
gain of 0.55–1.0. Compare revisions within each variant.

Sum `tom` and `non_tom` at each tolerance (±5 or ±10 ms). Each voice gets
at most one correct marker per slot. Extras count as false positives.
An out-of-window marker also leaves a miss. The separate `gain-5.01`
breakdown preserves the pilot's strict distance under 5.01 ms. The first
voice listed in each pattern is primary even if a secondary starts earlier.

## Three or four microphones

A kick or snare has a second witness microphone. Check `both_observed`
and `paired` before interpreting fusion. A tom or hat receives delayed
spill and plays on every probe or a random half. A fourth mic optionally
adds another player. Two rates, three gain mixes and fixed +3 ms or
jittered ±7.5 ms offsets yield 3,456 present and 1,152 absent probes.
Compare normal, protection and automatic edit eligibility before and
after fusion, especially the 0.04 stroke against 0.16 spill.

## Two microphones

A kick or tom leads a snare or second tom. Compare supplied candidates
(`known`) and waveform detections (`detected`) separately. Each arm has
2,880 quiet strokes without spill, 2,880 with spill and 288 spill-only
controls across three rates and four pairs. Gains range from 0.03 to
0.30. Both microphone studies exclude the 12 calibration accents per
take. A present probe scores any target marker within ±5 ms. An absent
probe scores any target marker in the slot. A coincident spill marker can
satisfy the timing test, so marker retention cannot establish correct
source identification or audible edit quality.

## Held-out comparison

The test runs used Preview 11 (`2aedac1`), an intermediate development
snapshot (v4, fusion SHA-256 prefix `81491657`) and the fixed v21 candidate
(fusion `b39f4990`, scripts manifest SHA-256
`70224d3b0eb98a7ce71e571b2e31c9d08f24719cd889635f8b1bf67679ec219b`).
Snapshot labels identify local development builds. To repeat with a checkout,
run from the root with Python 3.12, NumPy 2.5.5 and SciPy 1.18.1.

```sh
export PYTHONPATH="$build/scripts:$PWD/research"
python research/kit_transfer.py --split test
python research/kit_transfer.py --split test --soft
# Only on builds with the fusion API
python research/spill_ensemble.py --split test
python research/spill_stress.py --split test
```

Test input digest prefixes agreed across builds in the order above
(`d336aca3`, `63e93136`, `bbff5369`, `6e9566824d`). A subsequent
optimization check (fusion `5d805d7a`, spill `137f3a9c`) reproduced the
four v21 JSON reports byte for byte. Independent local instrumentation
also compared the ordered fused event records and the two kit runs'
complete CSV bytes. Both matched. These repeats checked implementation
parity on the same examples. They add no independent evidence of accuracy.

### Six-mic production markers

Counts are pooled TP / FP / FN for the correct voice within ±5 ms.
“Absent” counts voice-slots containing any marker when that voice did
not play. “Eligible” counts individual markers on those absent voices
flagged editable, before any subsequent planning or review.

| Test | Build | TP / FP / FN | F1 ±5 ms | F1 ±10 ms | Absent | Eligible |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Standard | Preview 11 | 720 / 447 / 0 | .7631 | .7631 | 211/1200 | unavailable |
| Standard | v4 | 720 / 575 / 0 | .7146 | .7146 | 559/1200 | 250 |
| Standard | v21 | 720 / 435 / 0 | .7680 | .7680 | 429/1200 | 4 |
| Soft | Preview 11 | 609 / 537 / 201 | .6227 | .6278 | 280/1140 | unavailable |
| Soft | v4 | 757 / 443 / 53 | .7532 | .7562 | 414/1140 | 265 |
| Soft | v21 | 754 / 167 / 56 | .8712 | .8769 | 151/1140 | 1 |

The standard total hides a source attribution problem. Kick extras fell
from 388 in Preview 11 to 96 in v21, while tom extras rose from 59 to
209 and both snare and hat rose from zero to 65 each. Even against v4,
hat extras rose from 33 to 65. In v21, 207 of 456 absent tom voice-slots
and 65 of 264 absent hat voice-slots produced markers. Only 39 of 144
slots with neither tom playing were free of tom markers, down from 108
in Preview 11. Spill and sympathetic resonance can still act as decoys.
The four standard and one soft absent-voice markers remaining editable
in v21 were all kick markers. Eligibility does not imply a rendered edit.

In the soft test all builds kept 390/390 primary hits under the separate
5.01 ms rule. Secondary hits went from 219/420 to 367/420 to 364/420.
At ±5 ms v21 missed 34 snares and 13 kicks, versus 15 and 2 in v4. It
also missed 7 toms and 2 hats, versus 17 and 19 in v4.

### Three- and four-mic target probes

Each pair had both lead and witness observed and paired in all 4,608
probes. The following counts give target slots with a marker. A high
count is desirable for present normal probes and undesirable for absent
normal probes. Protection intentionally keeps ambiguous evidence.

| Build | Target | Slots | Normal before → after | Protected after | Eligible before → after |
| --- | --- | ---: | ---: | ---: | ---: |
| v4 | Present | 3456 | 3396 → 3261 | 3400 | 1369 → 1369 |
| v21 | Present | 3456 | 3396 → 3395 | 3400 | 0 → 0 |
| v4 | Absent | 1152 | 1090 → 570 | 1150 | 42 → 42 |
| v21 | Absent | 1152 | 1090 → 82 | 1150 | 0 → 0 |

The 82 remaining absent probes comprise 54 tom and 28 hat probes.
Of the 61 missed present probes, 60 lacked a normal target detection
before fusion. Automatic coverage on these secondary voices fell to zero
even before fusion. Normal retention alone overstates automation.

### Two-mic target probes

Each mixed or isolated group pools fixed and jittered offsets. The null
control has fixed offsets only. Numbers count normal target slots.

| Input | Condition | Slots | v4 before → after | v21 before → after | v21 protected after |
| --- | --- | ---: | ---: | ---: | ---: |
| Supplied | Isolated | 2880 | 2880 → 2880 | 2880 → 2880 | 2880 |
| Supplied | Mixed | 2880 | 2880 → 2764 | 2880 → 2880 | 2880 |
| Supplied | Null | 288 | 288 → 4 | 288 → 0 | 288 |
| Detected | Isolated | 2880 | 2880 → 2880 | 2880 → 2880 | 2880 |
| Detected | Mixed | 2880 | 2851 → 2717 | 2851 → 2850 | 2853 |
| Detected | Null | 288 | 288 → 4 | 288 → 0 | 288 |

On detected mixed probes, post-fusion edit eligibility fell from
1,504 slots in v4 to 4 in v21. On isolated probes it fell from 1,889
to zero. All v21 null probes remained protected. This is a conservative
tradeoff for these repeated quiet strokes, with many retained markers
still requiring manual judgment.
