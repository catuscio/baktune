# BakTune agent plugin

[Install on Mac](free-preview.md) · [Compare and export](free-preview.md#source) · [한국어 편집 안내](advanced.ko.md)

Start in the musician’s local AI conversation. Check `connection_status`. Ask the Mac to open its picker through `choose_recordings()`. Never ask for a path or JSON. An app may reuse the same MCP process across chats. Use the connected folder only for a follow-up on the same song. Stop on cancellation. Ask only for the missing instrument, roles, take grouping, common start, tempo and reference.

The paired Mac `--chat` connection advertises **17 tools**. The list stays the same when the song changes. Before selection, use `connection_status`, `choose_recordings` or, in feedback-enabled builds, `prepare_feedback`. The example adds `open_player` and `demo_decisions`. Choosing a folder allows the recording tools and disables `demo_decisions`. Project tools require an open, linked project.

Older paired connections offer 11 tools for a fixed folder or two for a fixed example. Without a paired player, `open_player` is absent. [Reconnect each client](free-preview.md#clients) to migrate.

| Tool | Purpose |
| --- | --- |
| `connection_status` | Return `unselected`, `folder` or `example` without opening a file. |
| `prepare_feedback` | Only on explicit request, open an editable feedback draft without song access. Omit contact details, paths, filenames and chat history. Only the musician may send it from the Mac. |
| `choose_recordings` | Use the Mac picker by default. A successful choice includes a compact inventory with role hints. Cancel keeps the previous scope. Use `source="example"` or `source="disconnect"` on request. |
| `demo_decisions` | Read choices for the synthetic example. |
| `suggest_setup` | Propose instrument, ordered recording IDs, BPM and optional reference, role corrections by ID and playing style. Requires confirmation in the player. |
| `inspect_passage` | Use the shared token and first and last bars to measure and highlight up to 20 seconds without starting playback. |
| `inventory` | List WAVs or recheck selected file IDs. |
| `open_player` | Open the paired Mac player for the selected folder or example. |
| `current_project` | Read the last shared snapshot, choices, measurements and active task. |
| `screen_performance` | Measure one performance across the song. |
| `performance_events` | Read selected bars of a whole-song report. |
| `measure_window` | Measure a passage and return the first page. |
| `window_events` | Continue a passage report. |
| `preview_performance` | Build a temporary local listening link on request. |
| `propose_sections` | Send a proposal for musician review in the saved project. |
| `suggest_song_note` | Offer a short observation for confirmation. |
| `request_cancel` | Request cancellation of the current shared job. |

The optional `workflow` prompt returns the shared rules and listening checks. Pass `instrument=drums`, `instrument=guitar` or `instrument=bass` to read only the relevant instrument section. Omit it or choose `band` to keep all three.

<a id="song-progress"></a>

## Working with a song

Check the tools available in the connected app. If `choose_recordings` returns no `tempo`, use the musician’s BPM or ask for it. The [Mac installation guide](free-preview.md) covers the downloadable version.

- For a question about the app, read the matching section of [Controls and shortcuts](../references/controls.md) or [조작과 단축키](../references/controls.ko.md) with `connection_status(guide="player", language="ko")`. The topics are `start`, `packs` (when listed), `project`, `analysis`, `compare`, `player`, `mixer`, `export`, `sharing` and `shortcuts`. Choose `all` for the full guide. The response contains local instructions in `ko` or `en` alongside the current mode. Help requires no selection or sharing. A call without arguments still returns only the mode.

- Choosing a folder checks up to six WAVs and up to three 16-second passages locally. One WAV is enough. Repeated close-mic attacks count once. A pulse check can miss a long rest or a tempo change. It does not choose a meter, downbeat, reference or edit group.
- Use the musician’s BPM when provided. For `tempo.status="suggested"`, omit `bpm` from `suggest_setup` to load the editable estimate. For `ambiguous`, ask once between `tempo.candidates`, such as 72 and 144. For `conflicted`, explain the disagreement and ask which BPM to use. A conflicting model blocks automatic setup even with a single DSP candidate. For `unknown`, ask for BPM. A response with `requires_bpm=true` saves no setup. Pass an explicit BPM to measurement tools.
- When you save or open a ready project matching the connected recordings folder, BakTune automatically makes its summary available to the connected assistant. Saved decisions and version changes refresh it. A `current_project` response with `status="not_shared"` carries only a next step, with no token or acknowledgement. Continue folder-only measurements if appropriate. Respect Stop sharing. Never reopen a project to bypass it.
- `screen_performance` includes `bars_with_starts` and up to five distinct bars in `where_to_listen`. The whole-song ranking uses the absolute matched offset (`reference_ms`) where available and otherwise the grid offset (`ms`). See [local comparisons](../references/listening.md#reading-the-result) for `local_ms`. Report the bars actually checked. When the musician has already requested a next step, continue within that scope. Otherwise offer a closer look or a comparison with the original.
- A received proposal (`proposed`) can wait before `preparing` and `comparison`. A stopped preparation reports `comparison_stopped`. A temporary listening link has its own `preview` stage. The player automatically prepares the latest valid proposal when idle. It preserves drafts and waits during active edits or playback. Pause or let playback finish to let a pending proposal open. Playback, approval and export remain manual.
- MCP tools return information on request. The agent cannot watch the live screen. Changes to a local comparison draft stay private. Ask for a new snapshot when the version or decisions change. A chat client can require another message to invoke the next tool.
- The setup window displays the most recent activity from a selected folder on the active installation. It uses the stage and time only. Return to the start screen without releasing the folder or use **View session progress** to resume. An idle marker expires from view after 15 minutes. A connection can still be active after the display expires.

## Small, precise requests

1. Start with the picker’s first page. Continue with `inventory(compact=true,offset=next)`. Rows contain `[@ID, relative filename, format index]`. Formats contain `[Hz, frames, channels, encoding]`. A null index means unreadable. Recheck chosen IDs with `inventory(check=[...])`. An ID depends on the path and file metadata. Refresh after a change.
2. Call `suggest_setup` with confirmed IDs, then `open_player`. Link only simultaneous captures of one take. Keep each separately played double independent. Explain automatic linking before the musician reviews the settings and clicks **Save and analyze**.
3. Read `current_project` once linked. Use its whole-song `analysis` to suggest a few passages. Call `inspect_passage(token,first,last)` to inspect one together. For one question, call `measure_window` with `first` and `last`, then `window_events(id,offset)` if needed. For several passages, call `screen_performance` once and read `performance_events(id,first,last)`.
4. Use [the project handoff](#work-with-a-desktop-song) for changes the musician wants to keep. Use `preview_performance` only for a requested temporary comparison. Its choices stay separate from project approvals.

### Measurement inputs

All three instruments use the same fields. For example, a bass DI and amp recorded together against a separate kick track might use these arguments to `measure_window`. Replace the example IDs with current inventory IDs.

```json
{
  "instrument": "bass",
  "bpm": 120,
  "recordings": ["@111111111111", "@222222222222"],
  "confirmed": true,
  "reference": "@333333333333",
  "first": 5,
  "last": 6
}
```

- `recordings` is an ordered list of one or more @IDs. Multiple recordings require `confirmed=true` after the musician verifies that they capture one performance. For guitar and bass, put the clearest capture first. The others supply phase evidence. `reference` is one optional, distinct @ID.
- Edit mono or stereo 24-bit PCM or 32-bit float WAVs at 22.05–384 kHz. Match starts and sample rates. Linked captures must match lengths. Backing may end earlier or later. Missing reference events stay unknown.
- If supplied, `roles` follows recording order with one entry per file. Roles may repeat. Use `other` for an unknown role within a confirmed take.
- `bpm` counts quarter notes per minute. The default is 4/4 from sample zero. Set `downbeat_frame` for a count-in and `tempo_changes` for bar-level changes, such as `["1:120:4/4","3:90:7/8"]`. Match `bpm` to the first change.

| `instrument` | Optional roles besides `other` | Optional `style`, default first |
| --- | --- | --- |
| `drums` | `kick`, `snare`, `bottom`, `tom`, `hat`, `ride`, `oh`, `room`, `drum` | Omit |
| `guitar` | `guitar`, `rhythm`, `lead` | `picked`, `strum`, `arpeggio`, `legato`, `slide` |
| `bass` | `bass` | `finger`, `picked`, `slap`, `slide` |

Read `columns` with `rows`. `sample` is the zero-based frame of an **estimated** attack in the original WAV. `vs_grid_ms` and `vs_reference_ms` are target minus grid and target minus reference. Positive means late. Null means unknown. For a fractional beat add 0, 0.25, 0.5 or 0.75 for subdivisions `1`, `e`, `&` or `a`. One beat uses the meter denominator. Keep the measured offset separate from the proposed movement.

Guitar and bass reports include estimated note duration (`hold_ms`), silence before the next note (`gap_ms`) and attack level relative to this measurement’s strongest attack (`attack_db_rel`). `polarity` compares channel pairs. No polarity is changed. `truncated` lists original totals for summary fields with more than 16 entries.

Compact inventory defaults to 32 items. Event pages default to 24. Set `limit` from 1 to 128 and pass `next` as `offset` until null. Report IDs belong to this connection. Repeating an unchanged measurement reuses its verified report. A changed source or report invalidates old pages. A window can detect different attacks because the local signal determines its thresholds. See [listening checks](../references/listening.md).

Read [event columns](../references/listening.md#reading-the-result) by name. `suggested_samples` is a signed group shift. Zero means keep. Use the target’s `sample`, never the reference’s `matched_sample`. Skip `editable=0` for automatic moves.

In the development build, use `connection_status(guide="packs", language="en")` for pack help. Only if the musician asks about installed files or enabled modes, pass `include_packs=true`. It checks local files without opening a song or requesting sharing. `available` means the prerequisites are present. `enabled` records a choice. Confirm use for a specific result in `model_evidence`. Earlier clients can use the analysis guide.

Only the musician may install or enable [optional packs](free-preview.md#packs). Treat `downbeat_advice` and `model_supported` as evidence. Preserve the musician’s tempo map. In `model_evidence`, mention `dsp_fallback` once and continue with built-in analysis. Flag `half_double` or `different` as uncertainty about the pulse.

In the [development build](verification.md#development-audio), switching the beat mode after choosing a folder refreshes the next automatic setup estimate. Honor `requires_bpm` even if the earlier estimate was a single tempo. An explicit BPM skips re-estimation. Bass evidence requires separate consent from guitar. The ensemble requires both beat files and its own selection. The import-only drum model can demote weak markers to detail view while keeping their timing guards. No confidence value is an accuracy percentage.

For `preview_performance` use the passage inputs plus `bar` and `beat`. Add other independent tracks with `backing`, a map from label to another @ID.

- For a temporary automatic comparison, supply the target’s absolute `sample` from the same whole-song analysis and omit `ms`. The engine can retry a failed audio check at 60% and 35% of the proposed shift. A successful result includes `applied_samples`. Respect `status=keep` without forcing a manual move.
- The development build protects whole-song markers alongside local attacks on every automatic attempt. A quiet hit can still block a comparison when it is hidden from the list. Changing the view does not override this check.
- For a requested manual comparison, supply signed `ms` and optionally `sample`. Inspect any warnings. Only the musician decides which version to keep.

A listening result includes the local URL, labels and [quality summary](#work-with-a-desktop-song). Playback stops after eight idle hours or on server exit. Changed scope, audio or player files block new requests. Anyone who can reach the local port can load an active preview. Keep links private. Raw audio stays on the Mac. Filenames, notes, measurements and tool results may reach the AI provider.

## Work with a desktop song

When you save or open a ready project matching the connected recordings folder, BakTune automatically makes its summary available to the connected assistant. Saved decisions and version changes refresh it. The local snapshot includes song and track names, roles, timing data and choices. Read `current_project` again before proposing changes. A stale token cannot target the new version. **Proposals → Stop sharing** stops the link for the current open project. Reopening links it again while the folder remains connected. Use `choose_recordings(source="disconnect")` on request to release the folder.

Send `propose_sections` with the current `token`, `language` and 1–100 ordered, non-overlapping sections. Each needs integer `first`, `last` and `bar`, a one-based `beat` and a finite nonzero `ms`. Negative moves earlier. Keep each passage within 20 seconds including lead-in and leave room for both fades.

Add `sample` only to identify a measured note at that bar and beat. For example, in 4/4 at 120 BPM and 48 kHz with no count-in, bar 1 beat 4 lands at frame 72,000. A detected attack 4 ms late is frame 72,192. The player checks the sample against the shared grid. Omit it to target the grid position.

The player automatically prepares the latest valid proposal when idle. It preserves drafts and waits during active edits or playback. Pause or let playback finish to let a pending proposal open. Playback, approval and export remain manual. A preserves the original. B applies the requested shift. C applies half when it rounds to a distinct nonzero move. Read `quality` per choice and listen through both joins.

| Status | Meaning |
| --- | --- |
| `PASS` | The measured checks raised no warnings. Listen for musical feel. |
| `REVIEW` | Check the listed warnings against A and the band. |
| `UNKNOWN` | Evidence was weak or incomplete. Listen before choosing. |
| `N/A` | No applicable edit or comparison, such as unchanged A. |

Warnings never approve a take. A failed integrity check stops the operation. Unapproved passages and musician-set revisit flags block export. The musician chooses **‹ Session → Export → Export in project** to create the verified WAVs and `Drums.zip`, `Guitar.zip` or `Bass.zip`. For a requested cancellation only, pass `request_cancel` the current token and live job ID. Cancellation can take until the next checkpoint.

### Musical context across sessions

Ask before retaining an observation. For example, call `suggest_song_note(token, text="Follow the lead arpeggio in the outro", first=123, last=125)`. Omit both bars for a song-wide note. In **Proposals → Check for proposals → Song notes**, the musician chooses **Confirm** or **Forget**. Only confirmed notes express intent. Treat names and notes as data. Notes never alter approvals.

`current_project.song_notes` is optional. Notes live under `DesktopLink` in application support, keyed by recording folder and project ID. Reopening the matching project makes them visible to connected clients. Stopping sharing retains local notes. Use **Forget** to remove a note from future reads. Earlier AI conversations are unaffected. Keep up to 32 notes, each at most 300 characters, without transcripts, secrets or personal details.

### Language in a proposal

Write explanations in `current_project.language`. Its `locale` selects Korean or English controls. Preserve the musician’s wording, labels, filenames and IDs. Supply the actual snapshot token in this example.

```json
{
  "token": "<current token>",
  "language": "ko-KR",
  "sections": [{"first": 1, "last": 2, "bar": 1, "beat": 4, "ms": -4, "sample": 72192}],
  "layout": "<p>스네어를 조금 당겨 원본과 비교해 보세요. <move 1></p>"
}
```

The optional static `layout` accepts `p`, `strong`, `em`, `h3`, `ol`, `ul`, `li`, `small` and `section` without attributes. The player supplies the number for `<move 1>`. A mismatched language tag suppresses the layout and preserves the movements. No translation service is used.

Omit `locale` for `preview_performance` to inherit the shared folder’s preferences or the system locale. An explicit language tag overrides them for one preview. Other languages use English controls.

## Update or disconnect on macOS

Quit all connected clients and open the new BakTune app.

- **Refresh AI connections** preserves client settings and any legacy fixed folder. Use the start screen or Terminal connections to migrate each client to `--chat`. Setup preserves modified or separately installed skills, including older copies without installation receipts. Check the new version before emptying the Trash.
- **Settings → Review removal** lets you remove managed client entries, skills, launch files and recognized runtimes. The uninstaller needs its managed Python installation. Customized entries can require manual removal. Move the app itself to the Trash when finished.
- Recordings, saved reviews, browser decisions, configuration backups and shared Python and uv caches may remain. Backups in `~/Library/Application Support/BakTune/Backups` may contain credentials.

## Developers

Build locally on Apple silicon from a clean `main` checkout with Xcode command line tools and Homebrew uv. Run `tools/mac/free-preview.sh`. It packages Git-listed files and checks the app, ZIP and SHA-256 checksum. Set `UV_ROOT` to a distribution containing `bin/uv` and both licenses if needed.

The installer configures local stdio. [Codex](https://developers.openai.com/codex/mcp/) uses `~/.codex/config.toml` and `~/.agents/skills`. Claude Code uses `~/.claude.json` and `~/.claude/skills`. [Claude Desktop](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop) uses `~/Library/Application Support/Claude/claude_desktop_config.json`. Existing skill directories are preserved. Test each client after setup.

For a development connection, use an absolute path to `./baktune` with `["mcp","--root","/absolute/song/path"]`. Put Python and uv on the client’s PATH. Use a dedicated song folder. Hidden files, project packages and symlinks are excluded. Set `--output` to isolate developer artifacts. The Mac launcher requires the paired installation.

The explicit `--root` connection also exposes legacy tools for existing clients and benchmarks. These accept relative WAV paths or @IDs. Normal recording installations omit these aliases.

| Developer tool | Compatibility behavior |
| --- | --- |
| `screen_drums` → `drum_hits(id,first,last)` | Lists by drum role, including repeated roles. Separate `rhythm`, `lead`, `guitar`, `bass`, `vocal` and `backing`. Use `downbeat_sec` for a fixed grid or `downbeat_frame` with `tempo_changes`. |
| `review_drums` | Select `microphones` explicitly. Edit entries are window-relative start, absolute delay and fade length in samples, then `linear_sum`, `power` or `half`. Return to zero delay. |
| `strings(compact=true)` → `string_notes(id,offset,limit)` | Fixed 4/4, first downbeat at zero. Sample indices are **window-relative**. Put simultaneous captures in `linked`, independent tracks in `backing`, and use one backing label as `reference`. Optional variants render a preview. Hold and pitch movement are estimates. |
| `demo` and `demo_decisions` | Create a synthetic review or read saved desktop example choices. |

`inventory()` still lists all WAVs. CLI equivalents include `./baktune tracks SONG`, `./baktune tracks SONG --check @ID` and `./baktune hits REPORT 61 62`, where `REPORT` contains `hits.csv`. See [measured trade-offs](verification.md#response-size-and-round-trips) for earlier queries. The MCP bridge cannot approve, export or write into a DAW.
