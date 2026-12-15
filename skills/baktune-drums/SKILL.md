---
name: baktune-drums
description: Review and tighten live multitrack drums against a band or click. Use for drum timing edits, multi-mic alignment, kick and snare placement, hat subdivisions, fill phrasing, cymbal tails, polarity checks, Logic Pro group editing, waveform comparisons, approval records, dry stem delivery and session cleanup planning. Excludes pitch correction, drum tuning and general mixing.
---

# BakTune Drums

Start with `inventory(compact=true)` if supported. Confirm grouping, origin and reference with the musician. Recheck track IDs with `inventory(check=[...])` before rendering. Use `screen_drums` then `drum_hits(id, first, last)` for specific bars. Check the downbeat offset and meter map. Treat stereo L/R inversion results as mono listening cues only. Offer `review_drums` for a short preview on request. Open the native player through `open_player` when requested. Playback never grants approval.

For a shared song, read `current_project` and write new explanations and proposal layouts in its `language`. Pass that tag to `propose_sections`. Use `<move 1>` for the first measured offset. Preserve the musician's words, names, filenames and numbers. Omit the player locale unless the musician asks to override it. For standalone reviews, use the musician's chosen language for your notes.

Help the musician decide which hits to move and hear the result in context. Preserve the performance and the original media. Work up to the requested stage. Analysis, prioritization and research are read-only. Keep measurements, listening decisions and DAW verification separate.

Run commands from the skill root with `uv run --locked --no-dev` and absolute paths to session files. Use Python 3.12 or newer. Prefer aligned WAV exports. For trusted non-WAV input, read [optional audio formats](../../docs/developer.md#optional-audio-formats) before loading a native decoder. Keep dependency updates separate from listening and delivery.

## Establish the session

1. Inspect available files, current tracks, regions, start offsets, mutes, Flex, routing, sample rates and lengths. A track name does not establish that audio exists. Report unobserved regions if a tool sees only part of the session.
2. Separate full mixes, alternate takes, composite tracks, split performances, doubles, DI/amp pairs and simultaneously recorded drum mics. Map the reference instruments and preview layers separately. Check that the stems reflect the current edits. Use [stem inventory](../../assets/player/STUDIO.md#map-existing-exports).
3. Establish the click, downbeat, time signature, tempo changes, subdivisions and swing for each passage. If evidence is missing, ask only for decisions that change the work. Never assume a previous song's layout or permissions. Follow [analysis](../../references/analysis.md) and keep private data outside the skill directory.

## Listen to the phrase

- Record the player's intended hits, rests, simultaneous notes, accent, landing, subdivision and a natural repeat. Distinguish the first played hat from the first grid slot. Use [performance patterns](../../references/performance.md) to encode this intent independently of detections.
- Identify who leads each phrase. Compare a lead arpeggio with individual picks, a backbeat with the rhythm part, and the kick with the bass. If the band pushes together, preserve that relationship. Check the gaps before and after every proposed move. A tighter landing can create a hesitation one note earlier.
- For a missing note, distinguish attack count from perceived accents. Inspect the beginning, final hit, next accent and masking in the band. For a quiet cymbal, check dynamics and bleed before timing. Without a dedicated hat mic, mark overhead evidence as estimated.
- Give bar, song time, instrument, signed offsets, confidence and suggested action. Negative means early. Leave missing comparisons blank. Rank transitions, repeated departures and audible problems first. Include a natural reference and any unobserved passages.

## Edit a copy

- For DAW work, follow [Logic and phase](../../references/logic.md). For offline work, use [shared edits](../../references/review.md) and [the review workflow](../../references/preflight.md). Keep original media, current approval and candidates distinct.
- Apply the same sample map and fade to all simultaneous drum mics. Preserve natural arrival differences. For timing-only work keep gain, EQ and polarity unchanged. Treat any sound-design test as a separate experiment.
- Check [fills and seams](../../references/fill-review.md). When a hit moves later, follow [gap handling](../../references/gaps.md). Compare tails with unchanged attacks before changing timing again. Recheck protected hits, both joins and previously flagged spots after each change.
- If revisiting an approval, start from its exact audio and edit map. Isolate the requested change in a fresh candidate. Keep the original comparison available and check adjacent sections. Preserve the earlier decision until an explicit replacement is made.

## Review and deliver

1. Use [Studio](../../assets/player/STUDIO.md) and its [design notes](../../assets/player/DESIGN.md) for interactive review. Check the real artifact with the user's preferred browser. Verify displayed range, playback source, level, zoom, drawers, keyboard, narrow screens and approval persistence. Keep the final player read-only. For player changes, follow the [interface review](../../assets/player/DESIGN.md#repeatable-interface-review) and run the [synthetic checks](../../docs/verification.md#browser-checks) before inspecting a private session.
2. Treat the musician's choice as authoritative. A preferred startup version, a warning-free report and an approval are three different things. Export decisions and follow [preflight](../../references/preflight.md). Resolve overlapping edits with explicit evidence. Hold changed, missing, ambiguous or flagged choices for review.
3. Verify delivered files against the common edit map, section hashes and archive. Hand off dry microphones separately from preview mixes. State whether the current DAW mix was actually bounced and checked in mono. Never promise absolute phase safety from a metric.
4. Preserve the original, selected audio, decisions, edit maps, checksums and recovery dependencies. Use [retention planning](../../references/preflight.md#retention) before cleanup. Report what was verified, what needs listening and what remains untouched.
