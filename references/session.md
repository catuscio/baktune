# BakTune session

## Where to start

For help alone, check whether `connection_status` supports `guide`. Request one of `start`, `project`, `analysis`, `packs` (when listed), `compare`, `player`, `mixer`, `export`, `sharing` or `shortcuts`, with `language="ko"` or `"en"`. Reserve `all` for a complete walkthrough. This works before folder selection. Follow the [controls](controls.md) or [한국어 안내](controls.ko.md) only for a matching build. A guide describes the controls. It cannot tell you what is visible, playing or drafted.

For pack instructions use `connection_status(guide="packs", language="ko")` or English. Older builds may only offer `analysis`. If the musician asks which packs are installed or enabled, use `include_packs=true` only if listed. `available` checks the prerequisites. Look for `model_evidence` on a particular analysis before reporting model use. Only the musician may change files or settings.

- Check this conversation’s actual BakTune tools. If missing, show the [Mac setup guide](https://github.com/catuscio/baktune/blob/main/docs/free-preview.md) or [한국어 안내](https://github.com/catuscio/baktune/blob/main/docs/free-preview.ko.md). On the recording Mac, choose the local app in BakTune. Send its draft in a new conversation with local tool access. Standard web chats can guide setup. A browser controlling an existing local agent can use that agent’s available tools.
- With the folder picker, `connection_status` returns `unselected`, `example` or `folder`. Use `choose_recordings()` for the Mac picker. Never supply a path. Cancellation leaves the old selection intact. Stop and wait. Use `source="disconnect"` to release this connection on request. A client may reuse its connection across chats. Check the active song before continuing.
- For the example, call `choose_recordings(source="example")`, then `open_player`. After listening, `demo_decisions` reports the example choices. No export.
- The picker returns compact rows with IDs, relative filenames and format indices, plus suggested roles in row order. Continue with `inventory(compact=true, offset=next)`. Recheck IDs with `inventory(check=[...])` if sources change. Never include backups, project packages or another song.
- Older installations without `choose_recordings` may already expose a fixed recording folder. Start with `inventory(compact=true)` there. If only example tools appear, guide the musician to update and reconnect.

## One performance

Honor the requested instrument. If missing, ask which part to check first. Identify the timing reference by listening role. Confirm that linked recordings capture one take and all tracks share an origin and rate. Linked WAVs must also end together. Use mono or stereo PCM24 or float32 for edits. Preserve double tracks as separate performances.

Use the musician’s BPM when provided. If the picker returns `tempo.status="suggested"` and `suggest_setup` accepts an optional BPM, omit `bpm` to load the suggestion. For `ambiguous`, ask once between the candidates. For `conflicted`, explain the conflicting tempos and ask which BPM to use. For `unknown` or a picker without `tempo`, ask for the missing BPM. A tempo estimate cannot locate the first downbeat.

In development builds, `model_evidence.beats.matching_candidate` identifies the one candidate within 3% of the model pulse when there are two readings. A double-time relationship can still be `conflicted`. Preserve both options and ask the musician.

After confirmation use `suggest_setup(instrument, recordings, bpm, reference, roles, style)`. Put the analysis track first. Use the compact IDs, including for any role corrections. Omit the reference for a grid comparison. The hint makes no edits. Open the player for the musician to check the group and tempo map. Before saving, explain that saving or opening a ready project for this connected folder links its local summary and track names automatically. **Proposals → Stop sharing** lasts until reopening. Disconnect recordings on request to end folder access.

Read `current_project` after the musician saves or opens the project. Recheck the token and version after saved decisions or version changes. If unlinked, respect the stop and offer folder-only measurements. Do not poll. Start with a few high-priority passages from `analysis` or `where_to_listen`. The ranking helps choose where to listen. It cannot establish whether a note is wrong. Only confirmed song notes express intent. Ask before suggesting a note.

## Evidence and proposals

Use existing measurements first. In the connected player call `inspect_passage(token, first, last)` to show a passage and measure the shared performance. Use `measure_window` for an explicit setup without a project link or in a legacy session. For several passages, use `screen_performance` once and read `performance_events(id, first, last)`. Use `window_events(id, offset=next)` to continue a passage only if needed.

The explicit measurement tools take `instrument`, quarter-note `bpm` and ordered `recordings` @IDs. Put the main capture first. Set `confirmed=true` for multiple files only after confirming one take. Keep `reference` separate. Match `roles` to the file order. Preserve `tempo_changes` and `downbeat_frame` when present. Read the returned columns. Both offsets are target minus baseline in milliseconds. Positive is late. Missing matches stay unknown. See [listening checks](listening.md).

If the next step is undecided, offer deeper inspection or comparison with a BakTune version of the identified passages. Carry out a choice the musician has already made. If there are no clear starts, check the track, range and reference first.

The player prepares the latest valid proposal automatically when idle. It preserves drafts and waits through active edits and playback. Pause or finish playback to let a pending comparison open. The musician starts playback. Some clients need another message to continue.

For requested changes, send `propose_sections` with the current token and language. Each section needs first and last bars, bar, beat and signed ms. Beats count denominator units from one. A negative move advances the audio. Use the zero-based WAV frame in `sample` only when a measured attack identifies the intended note. This keeps the requested displacement and lets the player place shared fades around nearby attacks. Omit `sample` for a grid position. Keep the same reference for each comparison. Use at most 20 seconds per window, including any lead-in.

Use `preview_performance` only for a requested temporary listening link. Its choices stay separate from the saved project. On older versions, use only the operations the client lists. Older names include `screen_drums`, `drum_hits`, `review_drums`, `strings` and `string_notes`.

## Handoff

Describe A and each candidate. Listen in context through both joins. Explain which checks ran, which need listening and which could not be measured. A failed integrity check stops the operation. Missing approvals and musician-set revisit flags block output. A listening warning leaves the decision to the musician. Ask the musician to select and approve each passage in the player and export from the same project. Keep the originals and prior deliveries.
