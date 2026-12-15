---
name: baktune
description: Plan and compare timing across drums, guitar and bass from aligned exports. Use for choosing a reference per passage or coordinating independent instrument reviews.
---

# BakTune

BakTune is an agent plugin. The player is for listening and human decisions. Start with `inventory(compact=true)` on a connected folder. Reuse @IDs in WAV arguments, page only when needed, and resolve the selected IDs with `inventory(check=[...])` before rendering. Refresh stale IDs and confirm changed roles. With older servers use `inventory()`. Confirm the intended reference and grouping, then use `screen_drums` or `strings` without variants for analysis. For drums request only the relevant bars with `drum_hits(id,first,last)` after screening. For guitar or bass use `strings(compact=true)` with the selected tracks and bars. Continue with `string_notes(id, offset=next)` only when needed. Older servers accept `strings` without compact. After a source change refresh IDs and repeat measurements. Never fill missing reference or release fields with zero. Use `open_player` when the musician asks for a native session. Offer a short `review_drums` or `strings` preview only when requested. Share the local URL and explain each option. For aligned previews bar 1 begins at sample zero. If this differs from the session, resolve the origin before previewing. Keep decisions separate from playback.

For a shared song, read `current_project` and write new explanations and proposal layouts in its `language`. Pass that tag to `propose_sections`. Use `<move 1>` for the first measured offset. Preserve the musician's words, names, filenames and numbers. Omit the player locale unless the musician asks to override it. For standalone reviews, use the musician's chosen language for your notes.

Map every performance, group, origin, rate and role. Establish tempo, meter, intended coincidences and a natural repeat. Select one frozen reference per passage. A lead arpeggio can lead the outro while rhythm guitar leads a chorus. Preserve a shared push. Avoid repeatedly targeting parts that were themselves just moved.

Use `scripts/guitar.py` or `scripts/bass.py` with a named backing reference and `--analyze`. For drums follow [drum analysis](references/analysis.md) and [preflight](references/preflight.md). Use `scripts/band.py rank` on compatible analysis reports with a shared song origin. Rank repeated departures and shared landings using the actual reference deltas. Never sum multiple competing candidates in a backing. Rebuild each dependent listening session with a fresh storage key when its reference changes. Recheck the whole band after choices.

## Workflow

Run commands from the installed skill root with `uv run --locked --no-dev`. In a source checkout use the repository root for commands and links. Follow the [manifest guide](references/strings.md) and [listening guide](references/guitar-bass-research.md). Work only to the requested stage. Keep sources and decisions private and separate.

Link only channels of a confirmed shared performance. Preserve independent doubles, the common origin, existing channel delay, gain and polarity. Record expected notes and accents separately. Keep estimates distinguishable from reviewed landmarks. Listen in context, solo and mono. A warning or preferred startup version is never an approval. Export listener decisions before changing origin or project. MCP strings previews are listening copies. For individual WAVs use the player’s approved guitar/bass export workflow. Leave dry files and DAW projects alone.
