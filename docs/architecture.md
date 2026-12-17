# BakTune architecture

[Development](developer.md) · [Local tools](local-mcp.md) · [Privacy](privacy.md) · [Verification](verification.md)

The musician works in an AI conversation. BakTune has two user-facing jobs, connecting that assistant and letting the musician hear and approve changes. Keep the connection view and the companion player on Astryx. Use its controls, theme tokens, keyboard behavior and layout primitives. Custom drawing belongs to audio visualization. Keep the current passage and playing take visible. Reveal routing, analysis and history on demand.

## From a conversation to a take

1. In Preview 4 a single Mac app hosts setup in Swift and WKWebView. It registers a local stdio server for each selected client. An example connection has no recording-folder scope. Folder mode grants all connected clients the same song folder.
2. A local agent can open the bundled player. The launcher validates the installed executable and passes its scope. Packaging and launch routing are separate from filesystem authorization. A local preview link and a native project keep separate decisions.
3. The agent requests measurements, gets role confirmation and proposes ranges, moves and explanations in the musician’s language. The renderer validates proposal data and supplies the controls. No agent-generated script runs in the player. See the [proposal protocol](local-mcp.md#work-with-a-desktop-song).
4. The musician listens with the band, may keep the original and explicitly approves each passage. The engine checks source identity, approvals and edit boundaries before publishing output. Monitoring changes stay in the player.

BakTune processing, playback and approval stay on the recording Mac. A supported AI client may expose its own local session in a browser. No BakTune account, public gateway or custom OAuth provider is required. Never expose the loopback player to the network.

## Storage and recovery

Default projects reference external WAVs. Embedded copies require space and hash checks. Back up the entire .baktune directory plus referenced recordings. Keep sources.json as the original manifest and retain relinks in project.json. Relink by content. Missing or changed sources must preserve decisions and block further approval or export.

A project lock and revision checks guard writes. Store versions, history and decisions separately. Publish project.json last. A crash may leave scratch files. Export to a fresh folder, recheck sources and decisions before publication and preserve earlier outputs on cancellation or failure. A cached final playback does not replace a full delivery verification.

The Python worker accepts line-delimited requests. Use unique job IDs for cancellable work. Cache analysis by source and reference hashes, roles, timing, engine, reader and library versions. In-process identity checks can avoid repeated reads. Recheck at open and export. Keep approval data and listening WAVs out of cache eviction. The default analysis cache lives under ~/Library/Caches/BakTune/analysis-v1. Skip locked entries during cleanup. Changing cache location leaves the old location untouched.

## Audio and compatibility

- Keep Python CLI semantics and locked Python rendering shared with the desktop worker. Rust hosts the player. A DSP port must match filter boundaries, peak prominence and distance, assignment ties, FFT scaling and signed PCM conversion. Removing two peak constraints changed 11 kick and 8 snare detections to 56 and 101 on the synthetic example.
- Compare PCM24 delivery using nearest-even rounding at 2²³. The general WAV writer has a distinct 2³¹ rounding step. In the original half-step test 4,096 of 8,192 samples differed with Rust round() and zero with round_ties_even(). See the [original dependency review and sources](https://github.com/catuscio/baktune/blob/v0.1.0-preview.2/docs/rust-dependency-review.ko.md).
- Treat names as suggestions. Store the selected files in musician-confirmed order. Each mono recording contributes one channel and each stereo recording contributes left then right. Use this order in monitor matrices, detection lanes and dry checks. Preserve the original file boundaries at export.
- Apply a common sample map and fades to simultaneous microphones. Keep separate performances independent. Leave gain, polarity and tuning unchanged. A full edit returns to zero delay. Reject overlaps, insufficient source handles and unclosed maps. Do not clamp intentional shifts to a fixed millisecond window.
- Keep analysis markers advisory. Confirm phrasing, pickup notes, doubles, rolls and decays by ear. Recheck in mono in the actual mix. [Advanced timing, export and migration](advanced.ko.md) covers the exact CLI inputs.
