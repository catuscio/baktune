# BakTune

[한국어](README.ko.md) · [MIT License](LICENSE)

BakTune is an AI agent plugin for editing drum, guitar and bass timing. Compare edits in the mix and export approved takes as WAV files.

![Comparing a snare edit with the original recording](screenshots/hero-en.jpg)

## Quick start

Requires an Apple silicon Mac running macOS 13 or later and a local AI client. Standard web chats cannot connect directly.

1. Open [Codex](docs/free-preview.md#chatgpt), [Claude Desktop or Claude Code](docs/free-preview.md#claude) on your Mac.
2. [Download BakTune](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.4/BakTune-preview-arm64.zip), unzip it and open **BakTune.app**. This preview is not notarized by Apple. See the [installation guide](docs/free-preview.md#install) if macOS blocks it.
3. Select your AI client and choose **Example song → Connect example → Continue**.
4. Restart your AI client and ask “Open the BakTune example.”

## How it works

1. [Connect a folder of WAV files](docs/free-preview.md#ai) and tell your AI which passage to check.
2. Loop the passage, compare the original with suggested edits and approve a take.
3. Export the approved takes as separate WAV files.

[Drums](docs/free-preview.md#drums) · [Guitar and bass](docs/free-preview.md#strings) (fixed-tempo 4/4)

## Your music stays yours

BakTune processes audio on your Mac and leaves the original WAV files unchanged. Your AI provider may receive filenames, analysis results and song notes. [Privacy](docs/privacy.md)

## Inside BakTune

“The first hi-hat after the fill sounds late.” In a [synthetic example](docs/verification.md#the-first-hi-hat-after-a-fill), the second kick lands 12 ms after the lead guitar and the first hi-hat lands 22 ms after it. Moving the drum kit 12 ms earlier at that spot lines up the kick and leaves the hat 10 ms behind it. Listen to both versions and choose.

```mermaid
flowchart TD
    Q["Your question"] --> A["AI agent and skills"]
    A --> I["Check WAVs and choose a reference"]
    I --> D["Measure drum hits"]
    I --> S["Measure guitar or bass notes"]
    D --> L["Loop the original and the alternatives"]
    S --> L
    L -->|Try another edit| A
    L -->|You approve a take| G{"Verify files and edits"}
    G -->|Pass| W["Export new WAVs"]
    G -->|Mismatch| H["Hold export"]
```

Analysis stops at measurement unless you ask for edits. The inventory below covers the development source. [Preview 4](docs/free-preview.md#drums) accepts 2–32 mono drum WAVs. You can build from source to use a single drum WAV or a mix of mono and stereo files.

<details>
<summary><strong>Four skills and the listening guides</strong></summary>

Skills help the agent decide what to compare. For simple lookups, tool descriptions can suffice. Clients that support MCP prompts can request the relevant guidance through [`workflow`](scripts/mcp_server.py).

| Skill | Musical question |
| --- | --- |
| [`baktune`](SKILL.md) | Should the chorus follow the rhythm guitar and the outro follow the lead? |
| [`baktune-drums`](skills/baktune-drums/SKILL.md) | How does the last fill stroke lead into the downbeat? Which mics captured one performance? |
| [`baktune-guitar`](skills/baktune-guitar/SKILL.md) | Is the pick late, or are the strings spreading or ringing through the attack? |
| [`baktune-bass`](skills/baktune-bass/SKILL.md) | Which notes should land with the kick? Does the previous note mask the next one? |

[Listening guides](references) cover phrasing, microphones, fades and decays. [Agent metadata](agents) provides a display name and a starting prompt. [Setup guidance for agents](llms.txt) points to the guide for your client.

</details>

<details>
<summary><strong>13 MCP tools for the agent</strong></summary>

MCP connects your AI client to BakTune tools on your Mac. This table covers a connected recording folder. Example mode exposes only `open_player` and `demo_decisions`. Running the development server directly gives you 12 tools, omitting the player launcher.

| Task | Tools | What they do |
| --- | --- | --- |
| Inspect files | `inventory` | List WAVs, lengths, channel counts and formats. Check selected file IDs. |
| Measure drums | `screen_drums`, `drum_hits` | Detect hits once, then read selected bars in the same connection. |
| Preview drums | `review_drums` | Create a temporary A/B link using the same edits across simultaneous mics. |
| Guitar and bass | `strings`, `string_notes` | Analyze one performance, optionally create a comparison and read more measured notes. |
| Mac player | `open_player`, `current_project` | Open the paired player and read the project summary you shared. |
| Project suggestions | `propose_sections`, `suggest_song_note` | Propose passages and timing moves or leave a song note for confirmation. |
| Cancel work | `request_cancel` | Request cancellation of a linked job when you ask. |
| Example | `demo`, `demo_decisions` | Create a synthetic preview link or read saved Mac example choices. |

`compact=true` asks `inventory` and `strings` for short tables. Audio quality stays unchanged. `drum_hits` and `string_notes` return just the rows you need. [Response sizes and round trips](docs/verification.md#response-size-and-round-trips) vary with the number of files and notes.

**For edits you want to keep**, share the project in the Mac player, review the proposal, prepare the takes and approve your choice there. Temporary links and projects keep separate decisions. MCP cannot approve takes or publish final exports. [Tool guide](docs/local-mcp.md) · [Editing guide](docs/developer.md)

</details>

<details>
<summary><strong>App, audio engine, files and command line</strong></summary>

| Component | Responsibility |
| --- | --- |
| [Mac setup](tools/mac) · [Client connections](tools/connect.py) | One BakTune.app manages the local MCP connection for Codex, Claude Desktop and Claude Code. |
| [Local MCP server](scripts/mcp_server.py) · [Player launcher](scripts/agent_player.py) | Resolve files within the connected folder and verify the installed player before launch. |
| [Player](desktop) · [Waveforms and playback](assets/player) | The Rust/Tauri host and Astryx interface handle loops, take switching, the mixer, metronome and choices. |
| [Local worker](scripts/desktop_worker.py) · [Projects](scripts/projects.py) | Reference or copy source files, cache analysis, relink recordings and maintain version history for recovery. |
| [WAV I/O](assets/player/audio_io.py) · [Track index](scripts/track_index.py) | Keep the selected file and channel order. You confirm suggested roles. |
| [Python audio engine](scripts/core) · [Tempo maps](scripts/timing_map.py) | Measure timing and apply one set of moves and fades to simultaneous captures. |
| [Proposals](scripts/project_link.py) · [Song versions and approvals](scripts/song_review.py) | Validate proposed sections and match choices to their audio. |
| [Drum delivery](scripts/delivery.py) · [Guitar and bass delivery](scripts/strings_export.py) | Write approved dry WAVs and verification receipts. Drum delivery also includes a ZIP. |

The [command line](baktune) provides 15 commands for development and existing workflows. [Design and recovery](docs/architecture.md) · [Development and testing](docs/developer.md)

- Connection and examples · `mcp`, `install-skill`, `demo`, `serve`
- Files and measurements · `tracks`, `timing-map`, `drums`, `hits`, `guitar`, `bass`, `notes`, `band`
- Comparison and delivery · `prepare`, `delivery`, `final`

</details>

<details>
<summary><strong>Quality gates, hooks and development checks</strong></summary>

| Check | What happens |
| --- | --- |
| Connection and scope | The installed server checks the active installation and folder [before and after tool calls](scripts/local_agent.py). [Project sharing](scripts/project_link.py) checks the active snapshot and proposal token. |
| Editing and approval | Link one performance and keep independent takes separate. Changed sources, overlapping fades, out-of-range reads and unresolved or flagged choices block the affected edit or export. |
| Delivery | Verify the approved take against the rendered files. The [drum edit map](scripts/check_group.py) requires exact samples outside fades and allows one integer step of rounding inside. |
| Listening warnings | Inspect [attacks and source reuse](scripts/core/join_review.py). The [optional offline report](scripts/dry_report.py) measures [channel summation](scripts/phase_windows.py) and [decay loss](scripts/decay_context.py). [Listen to the passage](references/fill-review.md) and decide. |
| Earlier sessions | [Selection checks](scripts/approvals.py) and [audio checks](scripts/review_plan.py) identify missing or conflicting choices and overlapping source ranges. |
| Development | [Compatibility CI](.github/workflows/compatibility.yml) runs [tests](Makefile) and model checks on pull requests and pushes to main. [Dependabot](.github/dependabot.yml) proposes weekly updates. |

**Agent changes** have a separate [benchmark gate](tools/agent_gate.py). Developers run `make check-evidence` to verify an experiment and `make check-promotion` to test [adoption criteria](docs/developer.md#agent-evidence) before changing defaults. No score can approve a take.

BakTune installs no Git or agent hooks. Connection and export checks run inside the operations they protect.

This diagram summarizes approval and delivery conditions in the [TLA+ models](formal/README.md). The models explore bounded states during development. The audio engine checks the actual WAVs.

```mermaid
stateDiagram-v2
    state "Waiting for a choice" as Pending
    state "Approved by musician" as Approved
    state "Staged export" as Staged
    state "Verified files" as Delivered
    state "Export held" as Held
    [*] --> Pending
    Pending --> Approved : Choose and approve a take
    Approved --> Pending : Revisit
    Approved --> Staged : Request export
    Staged --> Delivered : All checks pass
    Staged --> Held : Failure, change or cancellation
    Held --> Pending : Review again
    Delivered --> [*]
```

- Projects and delivery · `Projects`, `Review`, `Authorization`, `Release`
- Channel order and repeated source spans · `Layout`, `Reuse`
- Agent experiments · `Evidence`, `Inspection`
- Earlier web connector experiment · `Relay`

The [web relay](relay/README.md), [manual exchange](scripts/web_handoff.py), [demo-only plugin](tools/chatgpt) and [onset research](research/README.ko.md) remain outside the current local workflow. [Results and limits](docs/verification.md)

</details>
