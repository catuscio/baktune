# BakTune

[한국어](README.ko.md) · [Install on Mac](docs/free-preview.md) · [MIT](LICENSE)

BakTune is a local AI plugin for drum, guitar and bass timing. Tell your assistant what sounds off. Compare the original and suggested edits with the band, then export the WAVs you approve.

![BakTune playing two versions of the same passage](screenshots/hero-en.jpg)

## Quick start

[Mac download · Preview 6](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.6/BakTune-preview-arm64.zip) · Apple silicon · macOS 13+ · [First launch and supported apps](docs/free-preview.md#clients)

1. Unzip the download on your recording Mac. Open **BakTune.app**. [This preview has no Apple notarization.](docs/free-preview.md#security)
2. Click **Start with ChatGPT** or **Start with Claude**. Review and send the draft. If the chat is empty, copy the prompt from BakTune.
3. Pick one song’s WAV folder when prompted. Tell the assistant which part to check, for example, “Check the bass against the kick. Show me where to listen first.”

You need a local tool connection in your AI app. For an example without recordings, send “Open the BakTune example” instead.

[Connect your own WAV folder](docs/free-preview.md#ai) · [Compare and export](docs/free-preview.md#source) · [Update from an older preview](docs/free-preview.md#manage)

## How it works

1. Choose the performance and a timing reference. Link only tracks recorded together on the same take. Keep independently played doubles separate.
2. Ask about a passage. For example, “Does the bass come in before the kick after the break? Just measure it.”
3. Ask for an edit. Loop the passage with the band. Compare A (original) with the alternatives, approve a take or mark it to revisit.
4. Export after deciding on every passage. Listen to the result in your mix.

## Your music stays yours

BakTune processes audio locally and preserves the original WAVs. Your AI provider may receive filenames, timing measurements, choices and notes. [Privacy](docs/privacy.md)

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
