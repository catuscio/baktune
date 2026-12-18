# BakTune architecture

[Development](developer.md) · [Local tools](local-mcp.md) · [Privacy](privacy.md) · [Verification](verification.md)

The musician works in an AI conversation. BakTune has two user-facing jobs, connecting that assistant and letting the musician hear and approve changes. Keep the connection view and the companion player on Astryx. Use its controls, theme tokens, keyboard behavior and layout primitives. Custom drawing belongs to audio visualization. Keep the current passage and playing take visible. Reveal routing, analysis and history on demand.

## From a conversation to a take

1. [One Tauri 2 executable](../desktop/src-tauri/src/main.rs) embeds both React and Astryx views. A direct launch opens [setup](../desktop/src-tauri/src/setup.rs) with only the setup commands. It registers [a local stdio server](../scripts/agent_session.py) with the selected client and asks the Mac app to open an unsent draft. A new `--chat` process has no recording scope. Its native picker grants that process one local folder. The agent cannot provide a path. The client may reuse the process across conversations. Cancel keeps the previous selection. A change of song or disconnect revokes the previous scope. Older fixed-folder configurations retain their behavior until individually reconnected.
2. A local agent opens the same executable in player mode. The [launcher](../scripts/agent_player.py) checks its digest and passes the active runtime and song scope. The Tauri host checks both before registering the player commands. The launcher rechecks both under the setup lock before signaling readiness. The player cannot invoke setup commands. Packaging and launch routing are separate from filesystem authorization. A local preview link and a native project keep separate decisions.
3. The agent requests measurements, gets role confirmation and proposes ranges, moves and explanations in the musician’s language. The renderer validates proposal data and supplies the controls. No agent-generated script runs in the player. See the [proposal protocol](local-mcp.md#work-with-a-desktop-song).
4. The musician listens with the band, may keep the original and explicitly approves each passage. The engine checks source identity, approvals and edit boundaries before publishing output. Monitoring changes stay in the player.

BakTune processing, playback and approval stay on the recording Mac. A supported AI client may expose its own local session in a browser. No BakTune account, public gateway or custom OAuth provider is required. Never expose the loopback player to the network.

### Following a passage

A setup suggestion uses inventory IDs. The musician confirms the take and chooses whether to share the results. Analysis prioritizes listening candidates across the song. An offset is evidence for a question, never an edit instruction. The paired player watches local file metadata and reads updated ranges and proposals from this connection only. It checks the shared token before focusing a range. Playback, unfinished changes and disabled follow mode defer incoming proposals. A proposal cannot start playback, approve or export.

## One performance per project

[Preview 6](free-preview.md) uses the same folder picker, role confirmation, tempo map, proposal schema, preview, decision history and delivery for drums, guitar and bass. An existing project without an instrument keeps its original drum interpretation. Legacy guitar and bass studios retain their own saved choices.

The paired Mac chat exposes [one operating skill](../SKILL.md) and [17 conversation tools](local-mcp.md). The assistant can open a feedback draft on request in supported builds. Only the musician can submit it. The player receives data, validates the proposed bars and optional source frame against the project and prepares A plus the requested movement and a half movement when distinct. Use the main guitar or bass capture for note evidence. Measure all linked channels for edit integrity. The [listening guide](../references/listening.md) describes instrument-specific checks.

The desktop shares a snapshot only on request. The local binding tracks the folder connection, selected project, source identities and decision file. A different project, a changed review or a changed decision ends access to the old snapshot. Delayed stops and responses apply only to the token they observed. Returning to the same directory does not reactivate a disconnected client. Folder access and saved song notes are separate from this snapshot.

## Storage and recovery

Default projects reference external WAVs. Embedded copies require space and hash checks. Back up the entire .baktune directory plus referenced recordings. Keep sources.json as the original manifest and retain relinks in project.json. Relink by content. Missing or changed sources must preserve decisions and block further approval or export.

The desktop worker stores a single optional `draft.json` in each project. It holds numeric ranges and detected samples for the next comparison. The editor sends only committed input values and coalesces pending writes. Writers hold the project lock and compare the project ID, manifest revision and previous draft token before atomic replacement. A successful manual render consumes only its matching draft. The draft stays outside the version manifest, approval history, export proof and MCP snapshot. A malformed draft leaves earlier takes available. Normal close commits the active number field and awaits outstanding writes. Force-quit recovery starts at the last successful write.

A project lock and revision checks guard writes. Store versions, history and decisions separately. Publish project.json last. A crash may leave scratch files. Export to a fresh folder, recheck sources and decisions before publication and preserve earlier outputs on cancellation or failure. A cached final playback does not replace a full delivery verification.

The Python worker accepts line-delimited requests. Use unique job IDs for cancellable work. Cache analysis by source and reference hashes, roles, timing, engine, reader and library versions. In-process identity checks can avoid repeated reads. Recheck at open and export. Keep approval data and listening WAVs out of cache eviction. The default analysis cache lives under ~/Library/Caches/BakTune/analysis-v1. Skip locked entries during cleanup. Changing cache location leaves the old location untouched.

## Audio and compatibility

The Mac app bundles the Python interpreter and audio libraries. Its [Rust supervisor](../desktop/src-tauri/src/worker.rs) runs the engine in a separate process group so a stalled worker can be stopped without closing the window. The [worker](../scripts/desktop_worker.py) watches for the host to exit and stops its own group if the user force quits during analysis. After a connection failure the host may repeat a scan, sharing status check or setup hint once. It never repeats an approval, save or export. A verified backup can be restored only at the musician’s request.

- Keep Python CLI semantics and locked Python rendering shared with the desktop worker. Rust hosts the player. A DSP port must match filter boundaries, peak prominence and distance, assignment ties, FFT scaling and signed PCM conversion. Removing two peak constraints changed 11 kick and 8 snare detections to 56 and 101 on the synthetic example.
- Compare PCM24 delivery using nearest-even rounding at 2²³. The general WAV writer has a distinct 2³¹ rounding step. In the original half-step test 4,096 of 8,192 samples differed with Rust round() and zero with round_ties_even(). See the [original dependency review and sources](https://github.com/catuscio/baktune/blob/v0.1.0-preview.2/docs/rust-dependency-review.ko.md).
- Treat names as suggestions. Store the selected files in musician-confirmed order. Each mono recording contributes one channel and each stereo recording contributes left then right. Use this order in monitor matrices, detection lanes and dry checks. Preserve the original file boundaries at export.
- Apply a common sample map and fades to simultaneous microphones. Keep separate performances independent. Leave gain, polarity and tuning unchanged. A full edit returns to zero delay. Reject overlaps, insufficient source handles and unclosed maps. Do not clamp intentional shifts to a fixed millisecond window.
- A measured attack can trigger [shared fade placement](../scripts/adaptive_joins.py). Keep exact target displacement, source order, both handles and the original ownership bounds. Compare the proposed and original joins before listening. Record the selected map in the plan and use that map for replay and export.
- [Verify](../scripts/performance_quality.py) the rendered samples and any requested movement before storing a choice. After placement, check both source arms against each detected attack from 2 ms before to 12 ms after its onset. Check uncertainty, pairwise sums and decay separately. Only the musician approves. Reopen the exported files and ZIP and verify the receipt.
- Keep analysis markers advisory. Confirm phrasing, pickup notes, doubles, rolls and decays by ear. Recheck in mono in the actual mix. [Advanced timing, export and migration](advanced.ko.md) covers the exact CLI inputs.
