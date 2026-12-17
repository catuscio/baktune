# BakTune session

## Where to start

- Check this conversation’s actual BakTune tools. If missing, show the [Mac setup guide](https://github.com/catuscio/baktune/blob/main/docs/free-preview.md) or [한국어 안내](https://github.com/catuscio/baktune/blob/main/docs/free-preview.ko.md). On the recording Mac, choose the local app in BakTune. Send its draft in a new conversation with local tool access. Standard web chats can guide setup. A browser controlling an existing local agent can use that agent’s available tools.
- In Preview 6, `connection_status` returns `unselected`, `example` or `folder`. Use `choose_recordings()` for the Mac picker. Never supply a path. Cancellation leaves the old selection intact. Stop and wait. Use `source="disconnect"` to release this connection on request. A client may reuse its connection across chats. Check the active song before continuing.
- For the example, call `choose_recordings(source="example")`, then `open_player`. After listening, `demo_decisions` reports the example choices. No export.
- The picker returns compact rows with IDs, relative filenames and format indices, plus suggested roles in row order. Continue with `inventory(compact=true, offset=next)`. Recheck IDs with `inventory(check=[...])` if sources change. Never include backups, project packages or another song.
- Older installations without `choose_recordings` may already expose a fixed recording folder. Start with `inventory(compact=true)` there. If only example tools appear, guide the musician to update and reconnect.

## One performance

Honor the requested instrument. If missing, ask which part to check first. Identify the timing reference by listening role. Confirm that linked recordings capture one take and all tracks share an origin and rate. Linked WAVs must also end together. Use mono or stereo PCM24 or float32 for edits. Preserve double tracks as separate performances.

After confirmation use `suggest_setup(instrument, recordings, bpm, reference, roles, style)`. Put the analysis track first. Use the compact IDs, including for any role corrections. Omit the reference for a grid comparison. The hint makes no edits. Open the player for the musician to check the group and tempo map. The musician chooses whether to share the analysis, saves and listens.

Read `current_project` for the shared version, language, choices and token. Start with a few high-priority passages from `analysis`. The ranking helps choose where to listen. It cannot establish whether a note is wrong. Only confirmed song notes express intent. Ask before suggesting a note.

## Evidence and proposals

Use existing measurements first. In the connected player call `inspect_passage(token, first, last)` to show a passage and measure the shared performance. Use `measure_window` for an explicit setup before sharing or in a legacy session. For several passages, use `screen_performance` once and read `performance_events(id, first, last)`. Use `window_events(id, offset=next)` to continue a passage only if needed.

The explicit measurement tools take `instrument`, quarter-note `bpm` and ordered `recordings` @IDs. Put the main capture first. Set `confirmed=true` for multiple files only after confirming one take. Keep `reference` separate. Match `roles` to the file order. Preserve `tempo_changes` and `downbeat_frame` when present. Read the returned columns. Both offsets are target minus baseline in milliseconds. Positive is late. Missing matches stay unknown. See [listening checks](listening.md).

Send `propose_sections` with the current token and language. Each section needs first and last bars, bar, beat and signed ms. Beats count denominator units from one. A negative move advances the audio. Use the zero-based WAV frame in `sample` only when a measured attack identifies the intended note. This keeps the requested displacement and lets the player place shared fades around nearby attacks. Omit `sample` for a grid position. Keep the same reference for each comparison. Use at most 20 seconds per window, including any lead-in.

Use `preview_performance` only for a requested temporary listening link. Its choices stay separate from the saved project. On older versions, use only the operations the client lists. Older names include `screen_drums`, `drum_hits`, `review_drums`, `strings` and `string_notes`.

## Handoff

Describe A and each candidate. Listen in context through both joins. Explain which checks ran, which need listening and which could not be measured. A failed integrity check stops the operation. Missing approvals and musician-set revisit flags block output. A listening warning leaves the decision to the musician. Ask the musician to select and approve each passage in the player and export from the same project. Keep the originals and prior deliveries.
