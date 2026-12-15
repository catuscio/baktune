# Capture the drummer's intent

Write down a small score before interpreting the detector. Keep slot, performed order, accent, simultaneous notes, rests, reference phrase and return to the groove separate. A player can skip the first two sixteenths after a crash. Their first hat then falls on slot three alongside a second kick. Moving the group changes their joint position relative to the band and preserves the gap between them.

## Score and compare

Add these fields to [the rules file](fill-review.md). Times are milliseconds from the beginning of the clip. Give each pattern a unique name and increasing, measured slot times. This accommodates triplets, swing and variable-tempo positions. Use `x` for an intended strike, `-` for a rest and `.` to ignore a slot.

```json
{
  "performance": [
    {"name":"return","times_ms":[1000,1200,1400,1600],"lanes":{"kick":"x-x-","ohL":"--xx"},"estimated":["ohL"],"reference":"steady","return_slot":3},
    {"name":"steady","times_ms":[2600,2800,3000,3200],"lanes":{"kick":"x-x-","ohL":"xxxx"}},
    {"name":"fill","times_ms":[4000,4200,4400,4600,4800,5000,5200],"tolerance_ms":55,"lanes":{"floor":"xxxxxx-","kick":"x-x-x--","ohL":"xxxxxx-","snare":"------x"}}
  ],
  "clarity_ms":{"snare":[5200,5800,6000]}
}
```

`fill_audit.py` pairs edited detections to slots one to one. An unobserved lane and an unresolved hit have different meanings. A signal on a rest might be bleed. Lanes with `sequence: false` carry estimated evidence. Check individual times because spread may include estimates. `return_slot` starts at one. Compare deviations to the same slot in a natural reference of equal length. Allow for arrangement and mic distance.

Report focal attacks separately from the reference repeat and the landing. For a clock cue, check the requested second before expanding the loop. If a detector misses a stroke, inspect the waveform and compare the close mics separately. A matching peak adds evidence, while bleed can affect both mics. Never fill a missing slot just to match the expected count.

For a quiet attack set a positive `candidate_floor` below the lane's `floor`. Weak candidates inform listening without changing the main matches. `clarity_ms` compares 18 ms strength, rise above the preceding 30 ms, strength relative to the strongest hit and nearby peaks. Relative levels below −9 dB and rises below 3 dB are prompts to listen. Check the first and last notes against the next accent and the band. Preserve gain on timing-only work.

## Distinguish decay from a new note

The seam report compares each tom's 45–180 Hz moving energy against a time-weighted blend of both source arms. Inspect 12 and 60 ms windows, `min_db`, `max_db`, `offset_ms`, `reference_dbfs` and `decay_delta_db`. A short window can span less than one cycle. Report the absolute song time and both window lengths together. A long average can hide a brief dip. Without dry audio and reliable alignment, leave its cause unresolved. Listen around quiet tails, attacks and nearby edits.

## Audition one change

Use a verified short [group](review.md) with clean handles. With editing authorized, create a new directory for each proposal.

```sh
uv run --locked scripts/audition.py group.json plan.json rules.json NEW_DIR
```

```json
{"operations":[{"index":1,"window_ms":[1800,1890],"lengths_ms":[12,20,32],"step_ms":4}]}
```

The zero-based index addresses the current edit list. Choose a window clear of attacks on both arms. The optimizer ranks curves, positions and lengths using tom, overhead and close-mic energy. Use `remove: true` to remove a boundary or `delay_ms` to change cumulative delay. Removal changes later indices. Hits can move until the next boundary. Require zero final delay.

Check `review.json` and the rendered files for missing or extra attacks, clicks, short drops, repeats and cancellation changes. For fade-only revisions compare the protected attack samples against the baseline on every mic. Resolve new warnings and listen before replacing any approval. Use [preflight](preflight.md) to reconcile choices.
