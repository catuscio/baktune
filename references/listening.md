# Listening checks

Use the musician’s words to pick one event, its neighbors and a reference. Check the same phrase elsewhere if the arrangement repeats. Separate a measured offset from the decision to move anything. A and each alternative must use identical reference audio and monitor settings.

## Drums

- Check the last strokes of the fill together with the next downbeat and the first returning subdivision. Count a roll or flam by ear. A pair of nearby attacks can be one gesture.
- Compare close tracks with overheads and room mics. A cymbal can mask a quieter attack. Keep all simultaneous recordings on one sample map. Preserve any recorded polarity and arrival-time differences.
- Check both joins for a duplicated hit, lost ghost note or chopped tom or cymbal decay. Compare the kit in mono and with the band.

## Guitar

- Distinguish the start of a pick or strum from its loudest point. A rake, bend, slide, hammer-on, release or change in distortion can produce several markers without a new pick. Pitch alone cannot confirm a note count.
- Keep the attack and sustain of a chord together. Check that a moved note still leads into the next. Compare muted and ringing strings, including an unchanged independent double.
- Link DI, amp and microphone recordings only if they captured one performance. Keep separately played takes independent even when their names, riff or timing match.

## Bass

- Compare the pluck and the body of the note separately. Confirm which notes should lock to the kick or another reference. Check pickups, rests and intentional lead or lag.
- Protect slides, muted notes and note endings. Listen for lost low end, a new thump or shortened sustain at either join. A soft attack may be detected late.
- Link simultaneous DI and amp recordings together. If the bass and kick overlap, compare solo and band playback before proposing any movement.

## Reading the result

Report which bars were measured and which you inspected. Compare like events on the same track and timing reference. For a recurring pattern, give the number checked and a couple of examples. Identify fills by the music or the musician’s description. A cluster of attacks alone cannot establish a fill, flam, bleed or intent.

Prefer a matched reference when available. BPM sets the spacing of the grid. The first downbeat sets its origin and may precede the first drum hit. Mention an uncertain origin once if relevant. A missing click file tells you nothing about whether the musician heard a click. A uniform grid shift preserves differences only while the same subdivisions remain assigned to the same hits. Recheck assignments when changing BPM. A gap between two small samples cannot establish a change in tempo.

Where available, `local_ms` subtracts the median offset of up to 16 earlier events on the same source, looking back at most four bars. It needs at least three observations. Matched and grid-only events have separate histories. Use it to choose passages for listening.

Read the returned column names. Older reports and web summaries may omit the following fields.

- `sample` is the target’s zero-based file position. `matched_sample` is a separate, order-preserving reference match. A missing match stays unknown. `groove_ms` estimates a local tendency for the same source and subdivision against the match or grid. Zero can also mean too little consistent evidence.
- Use `confidence` only as a heuristic listening cue. Even a high score can come from another instrument bleeding into the mic. Never express it as a probability or percentage or use it to approve an edit. `uncertainty_ms` gives no guaranteed error bound.
  - `confidence`는 청취할 곳을 찾는 참고 점수입니다. 다른 악기의 소리가 마이크에 섞여도 높은 점수가 나올 수 있습니다. 확률이나 백분율로 표현하거나 편집 승인에 쓰지 마세요. `uncertainty_ms`는 오차 범위를 보장하지 않습니다.
- Use `articulation` and `evidence` to guide listening. `model_supported` indicates agreement with a guitar note candidate. A model cannot approve a move or override the musician’s settings.
- `editable=0` excludes an automatic anchor. An eligible attack may still have `suggested_samples=0`, meaning keep. A nonzero value is a proposed shift for all linked captures. At 48 kHz, −480 samples means 10 ms earlier. Never negate a measured offset mechanically.
- A requested temporary automatic preview uses the whole-song target sample with no `ms`. Respect `status=keep`. A manual comparison requires a separately requested move. For a saved request, `propose_sections` takes signed milliseconds, the current shared token and song-relative bars and beats. Use the song’s current timing map.

A verified sample map proves the exported audio follows the chosen edits. It cannot establish musical feel. A weak signal, missing reference or short window can leave a check unresolved. Say what the evidence covers. Keep the original available and let the musician choose.
