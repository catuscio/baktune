<h1 align="center">BakTune</h1>

<p align="center">
  <a href="desktop/src-tauri/Cargo.toml"><img src="https://img.shields.io/badge/Rust-292D32?logo=rust&amp;logoColor=white" alt="Rust"></a>
  <a href="desktop/src-tauri/Cargo.toml"><img src="https://img.shields.io/badge/Tauri-2-096B7B?logo=tauri&amp;logoColor=white" alt="Tauri 2"></a>
  <a href="desktop/package.json"><img src="https://img.shields.io/badge/TypeScript-2864A8?logo=typescript&amp;logoColor=white" alt="TypeScript"></a>
  <a href="desktop/package.json"><img src="https://img.shields.io/badge/React-19-116580?logo=react&amp;logoColor=white" alt="React 19"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.12%2B-306998?logo=python&amp;logoColor=white" alt="Python 3.12+"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/NumPy-193A64?logo=numpy&amp;logoColor=white" alt="NumPy"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/SciPy-365BAB?logo=scipy&amp;logoColor=white" alt="SciPy"></a>
</p>

<p align="center">
  <a href="README.ko.md"><img src="https://img.shields.io/badge/%ED%95%9C%EA%B5%AD%EC%96%B4-315C87" alt="한국어"></a>
  <a href="docs/free-preview.md"><img src="https://img.shields.io/badge/Install%20on%20Mac-AE4512?logo=apple&amp;logoColor=white" alt="Install on Mac"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-366553" alt="MIT License"></a>
</p>

BakTune is an AI plugin for tightening drum, guitar and bass timing on your Mac. Tell your assistant what sounds off. Listen to the original and the edit with the band, then export the takes you approve as WAVs.

Unsure where to start? Ask your assistant **“How do I check my first recording with BakTune?”**

![BakTune comparing the original drums with a take shifted 26 ms earlier](screenshots/hero-en.jpg)

<details>
<summary>Watch the demo · 45 seconds</summary>

https://github.com/user-attachments/assets/bdbf6409-8caf-459c-b688-bf981f193e29

The AI conversations and app transitions are staged for this demo.

</details>

## For Agents

Paste this request into your AI chat to try BakTune with an example song. You won’t need your own recordings.

```text
https://github.com/catuscio/baktune
Read this repo and install BakTune
on my Mac. Connect it to my AI app.
Use the example song to show me how
to compare an edit to the original.
Guide me when you need my input.
```

A browser chat can guide you through installation. To open a song, use an [AI app with local tool access](docs/free-preview.md#clients).

## Quick start

[Download for Mac](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.7/BakTune-preview-arm64.zip) · Apple silicon · macOS 13+

1. Unzip the download on your recording Mac, move the **BakTune** folder to **Applications** and open **BakTune.app**. [This preview has no Apple notarization.](docs/free-preview.md#security)
2. Click **Start with ChatGPT** or **Start with Claude**. Review and send the draft. If the chat is empty, copy the prompt from BakTune.
3. Pick one song’s WAV folder when prompted. Tell the assistant which part to check, for example, “Check the bass against the kick. Show me where to listen first.”

[Connect your own WAV folder](docs/free-preview.md#ai) · [Compare and export](docs/free-preview.md#source) · [Update from an older version](docs/free-preview.md#manage)

## How it works

1. Choose the performance and a timing reference. Link only tracks recorded together on the same take. Keep independently played doubles separate.
2. Give your assistant the BPM or pick a [tempo suggestion](docs/local-mcp.md#song-progress) if one appears. Ask about a passage, for example, “Does the bass come in before the kick after the break? Just measure it.”
3. Ask for an edit. Loop the passage with the band. Compare A (original) with the alternatives, approve a take or mark it to revisit.
4. Export after deciding on every passage. Listen to the result in your mix.

If you see an orb at the top right of the player, choose **Orb → Shortcuts** to see the keys. Editable comparisons autosave as drafts in the `.baktune` project. Press **⌘S** to save immediately. Sharing and approval are separate choices. [Orb settings and waveforms](references/controls.md#player) · [Mixer and metronome](references/controls.md#mixer) · [All shortcuts](references/controls.md#shortcuts)

## Recordings and privacy

BakTune processes audio on your Mac and preserves the original WAVs. By default, it does not send audio files to your AI service.

### What your AI service receives

Your AI provider may process your conversation and the results your assistant requests from BakTune.

- **When you choose a recording folder**, your assistant can receive filenames, relative paths, track IDs, audio formats, durations, suggested instrument roles and tempo candidates. This includes WAVs in subfolders. It can request timing measurements for that song even before you share a project.
- **When you share a project**, your assistant can read a snapshot with the song name and version, track setup, analysis summary, approvals and passages marked for review. It can also read notes saved for that song.
- **For the example song**, your assistant can check saved choices and passages marked for review.

Playback position, A/B switches, mixer levels and comparison drafts stay on your Mac. If you request a temporary comparison, your assistant receives a link that plays audio on this Mac. Keep that link private.

**Stop sharing** revokes the project snapshot. To end folder access too, ask your assistant to “Disconnect my BakTune recording folder.” [Sharing and disconnection](references/controls.md#sharing) · [Privacy details](docs/privacy.md)

## Inside BakTune

**Drums, guitar and bass** share the same player, approval steps and export checks.

```mermaid
flowchart TD
    A["Choose the take and reference"] --> B["Ask your AI to measure and propose"]
    B --> C["BakTune checks each channel and join"]
    C -->|Invalid edit| B
    C -->|Checked| D["Compare A and the edits"]
    D -->|Revisit| B
    D -->|You approve all| E["Verify the files against your choices"]
    E -->|Match| F["New WAVs, ZIP and receipt"]
    E -->|Mismatch| G["Stop export"]
```

<details>
<summary><strong>One skill and 16 conversation tools</strong></summary>

[The skill](SKILL.md) guides the conversation. [Session steps](references/session.md) and [listening checks](references/listening.md) load when needed. The musician decides the feel. BakTune measures differences and verifies the edit.

| Task | Installed MCP tools |
| --- | --- |
| Check access and select or disconnect a song | `connection_status`, `choose_recordings` |
| Suggest settings and focus a shared passage | `suggest_setup`, `inspect_passage` |
| Read example choices | `demo_decisions` |
| List recordings and open the player | `inventory`, `open_player` |
| Screen a performance and read events | `screen_performance`, `performance_events` |
| Inspect a passage and page through its events | `measure_window`, `window_events` |
| Hear a temporary comparison | `preview_performance` |
| Read a shared project and propose changes | `current_project`, `propose_sections`, `suggest_song_note` |
| Cancel a running job | `request_cancel` |

A new connection cannot read recordings until you pick a folder. In example mode you can open the player and check your choices. Temporary comparisons do not change project decisions. The assistant cannot approve or export. [Tool guide](docs/local-mcp.md)

</details>

<details>
<summary><strong>Player, engine, quality checks and hooks</strong></summary>

| Component | Responsibility |
| --- | --- |
| [Tauri setup](desktop/src-tauri/src/setup.rs) · [Connection](tools/connect.py) | Register the selected AI client. Choose one song on your Mac during the conversation. |
| [MCP server](scripts/mcp_server.py) · [Shared project](scripts/project_link.py) | Check the active folder, original files, track order and proposal token. |
| [Tauri player](desktop/src-tauri/src/main.rs) · [Waveforms](assets/player) | Loop, switch versions, adjust the monitoring mix and metronome, approve or revisit a take. |
| [Projects](scripts/projects.py) · [Timing](scripts/timing_map.py) | Keep references, tempo changes, analysis cache and versions. |
| [Audio engine](scripts/prepare.py) · [Fades](scripts/adaptive_joins.py) · [Integrity](scripts/performance_quality.py) | Check every linked channel against the same moves and fades. A changed source, missing handle or wrong movement stops the edit. |
| [Listening checks](scripts/core/join_review.py) · [Phase](scripts/phase_windows.py) · [Decay](scripts/decay_context.py) | Flag possible repeats, lost attacks, mono sum changes and drops in sustain. Weak signals or incomplete measurements need a listen. Check mono in your DAW. |
| [Approval](scripts/song_review.py) · [Delivery](scripts/delivery.py) · [WAV checks](scripts/check_group.py) | Block unresolved choices. Verify approved samples, file formats, channel order and archive contents before publishing. |

BakTune installs no agent or Git hooks. Checks run inside the operations they protect. The [CLI](baktune) keeps existing workflows. [Architecture](docs/architecture.md) · [Development](docs/developer.md) · [TLA+ models](formal/README.md) · [Verification](docs/verification.md) · [Benchmark gate](tools/agent_gate.py)

</details>

## License

[MIT](LICENSE)
