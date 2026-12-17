# BakTune session

## Where to start

- In a hosted browser conversation without local BakTune tools, explain how to open BakTune.app on the recording Mac, choose the local AI app, select the song folder and restart that AI app. Ordinary web chat cannot read the Mac through this plugin. If the browser controls an existing local agent session, check that session’s tools first.
- In a local desktop or terminal client, use the existing connection. If only `open_player` and `demo_decisions` are available, the client is connected to the example. To work on a recording, have the musician select their folder in BakTune.app and restart the client. The example never exports.
- In folder mode, list the song with `inventory(compact=true)`. An @ID represents one revision. Recheck chosen IDs using `inventory(check=[...])`. Refresh if the source changed. Never include backups, project packages or recordings from a different song.

## One performance

Open the player. Ask which part to work on. The musician confirms the tracks for that performance, the timing reference, origin and tempo. Use one project per performance. Backing and independent takes stay out of the exported group. All tracks start together at the same sample rate. Linked WAVs must also end together. Use mono or stereo 24-bit PCM or 32-bit float WAVs for edits.

Ask the musician to analyze and share in the player. Use `current_project` and the returned language, version and token. Only confirmed song notes express intent. Ask before suggesting a note. The musician can confirm or forget it.

## Evidence and proposals

Use existing measurements first. For a passage, call `measure_window` with first and last bars. For several passages, use `screen_performance` once and read `performance_events(id, first, last)`. Use `window_events(id, offset=next)` to continue a passage only if needed.

Both measurements take `instrument`, quarter-note `bpm` and ordered `recordings` @IDs. Put the main capture first. Set `confirmed=true` for multiple files only after confirming one take. Keep `reference` separate. Match `roles` to the file order. Preserve `tempo_changes` and `downbeat_frame` when present. Read the returned columns. Both offsets are target minus baseline in milliseconds. Positive is late. Missing matches stay unknown. See [listening checks](listening.md).

Send `propose_sections` with the current token and language. Each section needs first and last bars, bar, beat and signed ms. Beats count denominator units from one. A negative move advances the audio. Use the zero-based WAV frame in `sample` only when a measured attack identifies the intended note. This keeps the requested displacement and lets the player place shared fades around nearby attacks. Omit `sample` for a grid position. Keep the same reference for each comparison. Use at most 20 seconds per window, including any lead-in.

Use `preview_performance` only for a requested temporary listening link. Its choices stay separate from the saved project. On older versions, use only the operations the client lists. Older names include `screen_drums`, `drum_hits`, `review_drums`, `strings` and `string_notes`.

## Handoff

Describe A and each candidate. Listen in context through both joins. Explain which checks ran, which need listening and which could not be measured. A failed integrity check stops the operation. Missing approvals and musician-set revisit flags block output. A listening warning leaves the decision to the musician. Ask the musician to select and approve each passage in the player and export from the same project. Keep the originals and prior deliveries.
