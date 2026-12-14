# Review a shared edit

Keep a note for each candidate with its version, bars, reason, measurements, listening decision and open questions. When a player flags a spot, keep a reproducible test for that spot and its neighbors.

## Hear the landing

Match the same hits in order, from the last stable beat through the accent after the fill. For two cymbal landings, include the final two toms, both cymbals and the simultaneous kicks. Compare a one-hit variation to separate the intervals before and after. Confirm counts on close mics and overheads. Investigate flams, spill and missing detections before pairing.

```sh
uv run --locked scripts/intervals.py '[0,100,176,286,403]' '[0,100,176,286,446]'
```

The final number here is the landing in milliseconds. Changes over 20% are flagged by default. A deliberate correction can trigger a flag. Compare the intended subdivision, acceleration, swing or roll before deciding.

## Check each transition

- Inspect both source handles and every mic through each fade. Preserve the attack, relative delays and natural gaps. A sustained peak may fall well after the actual onset.
- Audition overheads left and right, room and full kit. Listen at normal speed for a repeating or pumping tail, a shifted stereo image or shortened high-frequency decay.
- Check tom body and sustain on the close mic and overheads. Listen for a duplicated note or a disappearing tail. Compare one bar on each side at the same gain.
- Follow [Logic and polarity](logic.md) for the current DAW mix. Mark unobserved tests as pending.

## Common edit map

A minimal `group.json` for `uv run --locked scripts/check_group.py group.json` looks like this.

```json
{
  "start": 48000, "frames": 96000, "rate": 48000,
  "pairs": [["raw/k.wav","edit/k.wav"],["raw/oh.wav","edit/oh.wav"]],
  "edits": [[12000,480,864,"linear_sum"],[36000,0,864,"half"]]
}
```

Paths are relative to this file. Each pair is source and rendered output. Verify the complete microphone list. `start` is the source offset. Each edit holds a local fade start, **new cumulative delay**, fade length in frames and curve. Positive delay moves later. The initial delay is zero. Outside a fade the expected source index for output sample `i` is `start + i - delay`. A closed edit returns to zero.

Both arms follow complementary half-cosine weights. `linear_sum` keeps their sum constant, `power` normalizes their squared sum and `half` uses intermediate normalization. Omitted curve means `linear_sum`. The checker requires exact PCM16 or PCM24 outside fades and allows one quantization step inside. Inspect `first_bad_frame` on failure. Silence may hide movement. This test cannot establish sound quality or evaluate Flex stretching, dither or plugin processing.

## Refine an existing fade

Use short dry mono PCM24 sections at 32 kHz or above. Add a `groups` object such as `{"tom":[0],"oh":[1,2],"close":[3]}`, assigning each microphone index once. Use real tom, overhead and other close microphones. Skip tools whose required groups are absent.

```sh
uv run --locked scripts/optimize_fades.py group.json NEW_DIRECTORY
uv run --locked scripts/check_group.py NEW_DIRECTORY/group.json
```

The optimizer expects at least 50 ms of context, valid source handles and fades no longer than 32 ms. It tests the original duration and shorter 14, 10 and 6 ms options that fit, with 2 ms placement steps and three curves. Inspect `audit.json` for changes relative to the reference in tom lows (60–240 Hz), overhead highs (5–15 kHz) and close-mic body (45–350 Hz). A weak improvement, unexpected peak or steep slope warrants keeping the earlier seam. Compare protected attacks and tails with backing, vocals and gain held constant. Preserve the previous approval until listening is complete.
