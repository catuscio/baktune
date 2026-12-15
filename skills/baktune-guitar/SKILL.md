---
name: baktune-guitar
description: Review electric or acoustic guitar timing, independently played doubles, strumming, arpeggios and lead phrasing from exported WAVs. Excludes pitch correction.
---

# BakTune Guitar

Start with `inventory(compact=true)` if supported. Confirm grouping, origin and reference with the musician. Recheck track IDs with `inventory(check=[...])` before rendering. Use `strings(compact=true)` without variants for analysis. Pass the next offset to `string_notes(id, offset=next)` for more. On older servers omit compact. These windows require fixed 4/4 and bar 1 at sample zero. Compare expected and detected count, signed reference deltas, gaps and pitch motion before proposing variants. Relative attack dB is a listening cue only. Leave uncertain releases and unmatched references unknown. Open the native player through `open_player` when requested. Playback never grants approval.

For a shared song, read `current_project` and write new explanations and proposal layouts in its `language`. Pass that tag to `propose_sections`. Use `<move 1>` for the first measured offset. Preserve the musician's words, names, filenames and numbers. Omit the player locale unless the musician asks to override it. For standalone reviews, use the musician's chosen language for your notes.

Choose the lead voice for the passage. For chords compare like strums and keep their string spread. For arpeggios track picks and ringing strings separately. Preserve bends, slides, pull-offs, hammer-ons, vibrato, mutes and delayed repeats. A syllable is evidence of an accent. Confirm note count separately.

Use `scripts/guitar.py`. Start with a whole gesture when both handles are quiet. Try local moves only in bounded transitions clear of the pick approach and the next accent. Inspect the tail and mono width against the other independent takes. For overlapping notes on a mixed chord, request an isolated performance or hold the change.

## Workflow

Run commands from the installed skill root with `uv run --locked --no-dev`. In a source checkout use the repository root for commands and links. Follow the [manifest guide](../../references/strings.md) and [listening guide](../../references/guitar-bass-research.md). Work only to the requested stage. Keep sources and decisions private and separate.

Link only channels of a confirmed shared performance. Preserve independent doubles, the common origin, existing channel delay, gain and polarity. Record expected notes and accents separately. Keep estimates distinguishable from reviewed landmarks. Listen in context, solo and mono. A warning or preferred startup version is never an approval. Export listener decisions before changing origin or project. MCP listening copies are separate from the native approved WAV export. Leave dry files and DAW projects alone.
