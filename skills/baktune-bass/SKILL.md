---
name: baktune-bass
description: Review bass guitar timing, kick relationships, note duration, ghost notes, mutes and low-frequency joins in aligned WAVs. Excludes pitch correction.
---

# BakTune Bass

When connected to BakTune MCP, start with `inventory`. Confirm the intended reference and grouping, then use `screen_drums` or `strings` without variants for analysis. Offer a short `review_drums` or `strings` preview only when requested. Share the local URL and explain each option. For aligned previews bar 1 begins at sample zero. If this differs from the session, resolve the origin before previewing. Keep decisions separate from playback.

For a shared song, read `current_project` and write new explanations and proposal layouts in its `language`. Pass that tag to `propose_sections`. Use `<move 1>` for the first measured offset. Preserve the musician's words, names, filenames and numbers. Omit the player locale unless the musician asks to override it. For standalone reviews, use the musician's chosen language for your notes.

Use `scripts/bass.py`. Match only intended unisons with the approved kick. Preserve anticipations, ties, ghost notes and held notes across double kicks. Compare finger contact, pitch arrival, the initial peak, release, space and the next attack. Treat a missing release as unknown. A player may be describing the mute rather than the attack.

Protect slap and pop pairs, legato and moving pitch. Compare both joins across several low cycles, including mono and the complete backing. Check any warning in the audit. Keep note-length experiments and changes to tone separate from a timing choice.

## Workflow

Run commands from the installed skill root with `uv run --locked --no-dev`. In a source checkout use the repository root for commands and links. Follow the [manifest guide](../../references/strings.md) and [listening guide](../../references/guitar-bass-research.md). Work only to the requested stage. Keep sources and decisions private and separate.

Link only channels of a confirmed shared performance. Preserve independent doubles, the common origin, existing channel delay, gain and polarity. Record expected notes and accents separately. Keep estimates distinguishable from reviewed landmarks. Listen in context, solo and mono. A warning or preferred startup version is never an approval. Export listener decisions before changing origin or project. Guitar and bass outputs are listening copies. Leave dry files and DAW projects alone.
