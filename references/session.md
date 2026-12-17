# BakTune session

## Where to start

- In a hosted browser conversation without local BakTune tools, explain how to open BakTune.app on the recording Mac, choose the local AI app, select the song folder and restart that AI app. Ordinary web chat cannot read the Mac through this plugin. If the browser controls an existing local agent session, check that session’s tools first.
- In a local desktop or terminal client, use the existing connection. If only `open_player` and `demo_decisions` are available, the client is connected to the example. To work on a recording, have the musician select their folder in BakTune.app and restart the client. The example never exports.
- In folder mode, list the song with `inventory(compact=true)`. An @ID represents one revision. Recheck chosen IDs using `inventory(check=[...])`. Refresh if the source changed. Never include backups, project packages or recordings from a different song.

## One performance

Open the player. Ask which part to work on. The musician confirms the tracks for that performance, the timing reference, origin and tempo. Use one project per performance. Backing and independent takes stay out of the exported group. All tracks start together at the same sample rate. Linked WAVs must also end together. Use mono or stereo 24-bit PCM or 32-bit float WAVs for edits.

Ask the musician to analyze and share in the player. Use `current_project` and the returned language, version and token. Only confirmed song notes express intent. Ask before suggesting a note. The musician can confirm or forget it.

## Evidence and proposals

Use existing measurements first. Use `screen_performance` and `performance_events` for a whole performance, or `measure_window` and `window_events` for a passage. Page only when needed. Separate target minus reference from target minus grid in milliseconds. Positive is late. Missing matches remain unknown. See [listening checks](listening.md).

Send `propose_sections` with the current token and language. Each section needs first and last bars, bar, beat and signed ms. Beats count denominator units from one. A negative move advances the audio. Use an absolute sample from a measured event only when it identifies the requested note. Keep the same reference for each comparison. Use at most 20 seconds per window, including any lead-in.

Use `preview_performance` only for a requested temporary listening link. Its choices stay separate from the saved project. On older versions, use only the operations the client lists. Older names include `screen_drums`, `drum_hits`, `review_drums`, `strings` and `string_notes`.

## Handoff

Describe A and each candidate. Listen in context through both joins. Explain which checks ran, which need listening and which could not be measured. A flagged or unresolved passage blocks output. Ask the musician to select and approve each passage in the player and export from the same project. Keep the originals and prior deliveries.
