---
name: baktune-bass
description: Review bass guitar timing, kick relationships, note duration, ghost notes, mutes and low-frequency joins in aligned WAVs. Excludes pitch correction.
---

# BakTune Bass

Start with `inventory(compact=true)` if supported. Confirm grouping, origin and reference with the musician. Recheck track IDs with `inventory(check=[...])` before rendering. Use `strings(compact=true)` without variants for analysis. Pass the next offset to `string_notes(id, offset=next)` for more. On older servers omit compact. These windows require fixed 4/4 and bar 1 at sample zero. Compare expected and detected count, signed reference deltas, gaps and pitch motion before proposing variants. Relative attack dB is a listening cue only. Leave uncertain releases and unmatched references unknown. Open the native player through `open_player` when requested. Playback never grants approval.

For a shared song, read `current_project` and write new explanations and proposal layouts in its `language`. Pass that tag to `propose_sections`. Use `<move 1>` for the first measured offset. Preserve the musician's words, names, filenames and numbers. Omit the player locale unless the musician asks to override it. For standalone reviews, use the musician's chosen language for your notes.

Use `scripts/bass.py`. Match only intended unisons with the approved kick. Preserve anticipations, ties, ghost notes and held notes across double kicks. Compare finger contact, pitch arrival, the initial peak, release, space and the next attack. Treat a missing release as unknown. A player may be describing the mute rather than the attack.

Protect slap and pop pairs, legato and moving pitch. Compare both joins across several low cycles, including mono and the complete backing. Check any warning in the audit. Keep note-length experiments and changes to tone separate from a timing choice.

## Workflow

Run commands from the installed skill root with `uv run --locked --no-dev`. In a source checkout use the repository root for commands and links. Follow the [manifest guide](../../references/strings.md) and [listening guide](../../references/guitar-bass-research.md). Work only to the requested stage. Keep sources and decisions private and separate.

Link only channels of a confirmed shared performance. Preserve independent doubles, the common origin, existing channel delay, gain and polarity. Record expected notes and accents separately. Keep estimates distinguishable from reviewed landmarks. Listen in context, solo and mono. A warning or preferred startup version is never an approval. Export listener decisions before changing origin or project. MCP listening copies are separate from the native approved WAV export. Leave dry files and DAW projects alone.
