<div align="center">

<img src="assets/brand/app-light.png" width="128" height="128" alt="BakTune · 박튠">

**An AI-assisted timing editor for bands.**

**English** · [한국어](README.ko.md)

**Not notarized by Apple** · [Installation guide](docs/free-preview.md) · [Free download · Apple silicon Mac](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.1/BakTune-preview-arm64.zip)

![BakTune comparing snare placement with guitar and bass](docs/review.jpg)

[Try the demo](#try-the-demo) · [Connect your AI](docs/local-mcp.md) · [Bring your tracks](#bring-your-own-recordings) · [Player controls](assets/player/STUDIO.md)

[Mac screenshots](screenshots/README.md)

</div>

**Mac preview** · [Start a desktop session and review Mac results (Korean)](docs/implementation.ko.md). Compare the built-in example, open aligned WAVs, resume approvals and export verified drums. The browser demo stores separate choices.

> “Can you tighten the snare but keep it laid back?”

Ask your AI assistant to find the hit and prepare a few takes. Loop the phrase, switch versions without losing your place, and approve the one that sounds right with the band. BakTune works on local WAV exports and leaves the originals alone.

## Hear the difference

In the [interactive demo](#try-the-demo), listen for the snare on beat four of the first bar. The guitar and bass stay put. All four drum mics move together.

| Take | Snare placement | Change from A |
| --- | --- | --- |
| **A** · Original | 26 ms behind the beat | None |
| **B** · Aligned | On the beat | 26 ms earlier |
| **C** · Relaxed | 13 ms behind the beat | 13 ms earlier |

## Start with your instrument

| Skill | Ask your assistant | Output |
| --- | --- | --- |
| [Drums](skills/baktune-drums/SKILL.md) | “Does the last hit of this roll disappear into the crash?” | Grouped mic previews and verified dry delivery |
| [Guitar](skills/baktune-guitar/SKILL.md) | “Compare the doubles and keep the bend intact.” | Experimental A/B/C reviews and verified PCM24 or float32 WAVs |
| [Bass](skills/baktune-bass/SKILL.md) | “Check the kick against the bass. Keep the pickups.” | Experimental A/B/C reviews and verified PCM24 or float32 WAVs |
| [Band](SKILL.md) | “Follow the rhythm guitar until the outro, then follow the lead.” | A shared reference for each passage |

**Mac preview** · [Set up local MCP](docs/local-mcp.md) for Codex, Claude Code or Claude Desktop. Your assistant may receive filenames and analysis results.

**Mac workflows** · [Free preview and installation](docs/free-preview.md) · [Guitar and bass](docs/strings-export.ko.md) · [Drum tempo maps](docs/timing-map.ko.md) · [Import earlier edits](docs/legacy-import.ko.md) · [Web AI](docs/web-handoff.ko.md)

Choose **Guitar / bass** and open one performance. Add a timing reference and any backing tracks, then select **Analyze notes**. Pick a note or move a whole phrase with quiet ends. Compare the original with the full and half moves. Approve each passage and choose **Export WAVs**. Link DI and amp recordings only when they capture the same take.

BakTune follows your preferred language and remembers a manual selection. Controls support English and Korean. For web assistants, the drum AI panel can prepare a request with timing measurements only. You choose what to send and paste back. A proposal never approves a take.

**Using an agent that supports skills?** [Install a skill directly](#use-as-an-agent-skill). For the standalone player, follow the demo steps below.

## Try the demo

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and use a modern browser. The project targets Python 3.12 or newer. uv can download Python and creates the local environment on first use. The demo generates its own microphones, guitar and bass. All audio stays on your machine.

```sh
git clone https://github.com/catuscio/baktune.git
cd baktune
./baktune demo ../drum-demo
./baktune serve ../drum-demo/studio
```

Open [the first section](http://127.0.0.1:18775/index.html?1). Start at a comfortable monitoring level. The server binds to loopback. Press Ctrl+C in the terminal to stop it.

1. Click **Focus · Loop** and press **Play**. Listen for the snare against the guitar.
2. Press **A**, **B** or **C**. Playback continues at the same position. Open **Hits** to compare the offsets or **Mixer** to isolate the drums.
3. Approve the version you prefer. Move to the second section with **→** and listen to the kick return. You can approve the original too.
4. Choose **Details → Export decisions** after both sections have a choice. Save the file as `../drum-demo/snapshot.json`. A Revisit flag keeps a section open.

The selected button tells you what is playing. A check tells you what is approved. Browser decisions are local to the profile, host, port and project ID. Export your decisions before changing any of those.

<details>
<summary>Build and verify a dry drum delivery</summary>


Run the commands below from the repository root. Each build needs a new directory.

```sh
uv run --locked scripts/delivery.py build ../drum-demo/plan.json ../drum-demo/snapshot.json ../drum-demo/release
uv run --locked scripts/delivery.py verify ../drum-demo/release/Drums/group.json ../drum-demo/release/Drums.zip --receipt ../drum-demo/release/receipt.json
uv run --locked scripts/final_player.py ../drum-demo/plan.json ../drum-demo/release ../drum-demo/listen
uv run --locked assets/player/serve_studio.py ../drum-demo/listen --port 18776
```

Open [the final player](http://127.0.0.1:18776/index.html?1) to check the assembled performance. The example makes four microphone WAVs. A real delivery follows the confirmed channel list.

| Output | Purpose |
| --- | --- |
| `release/Drums.zip` | Dry mono PCM24 WAVs in microphone order for the mix engineer |
| `release/Drums/group.json` | Source references and shared sample edit map |
| `release/receipt.json` | Selected versions, history and verification hashes |
| `listen/` | Final-only listening copy with backing tracks |

Keep the plan, decisions, sources, working directories and receipts together. Share the dry ZIP when that is the requested handoff. The monitoring balance, vocal fader, solo and mono controls never change the delivered microphones.

</details>

## Bring your own recordings

[Player screenshot](docs/review.jpg) · [Guitar and bass guide](references/strings.md) · [Research](references/guitar-bass-research.md) · [Onset evaluation](docs/strings-evaluation.md)

Use common-origin WAV exports. The default installation reads PCM and IEEE float WAVs, including WAVEX. Drum delivery requires mono PCM24 WAVs. Guitar and bass support mono or stereo PCM24 and float32 WAVs. For trusted AIFF, FLAC and other supported inputs, see [optional formats and native decoder risks](docs/dependencies.md#optional-audio-formats).

| What you have | Where to start |
| --- | --- |
| A folder of unfamiliar stems | [Scan the folder and confirm roles](assets/player/STUDIO.md#map-existing-exports) |
| Drums, guitars and bass to assess | [Analyze signed offsets and find places to listen](references/analysis.md) |
| Raw mics and candidate timing changes | [Prepare a studio from a sample edit map](references/preflight.md#build-a-review-from-raw-microphones) |
| A roll, flam or ambiguous return | [Describe the intended hits and rests](references/performance.md) |
| A chopped tom or repeating cymbal tail | [Audit seams](references/fill-review.md) and [compare fades](references/gaps.md) |
| A session in Logic Pro | [Check grouping, polarity and the real mix](references/logic.md) |
| A finished project to archive | [Plan retention without deleting files](references/preflight.md#retention) |

### How the edits work

Every simultaneous drum microphone follows the same delay map and crossfade boundaries. An integer sample offset moves a passage. A second transition returns to the original timeline. The renderer leaves timing outside the selected ranges intact and applies no automatic gain, EQ, polarity reversal or time stretching.

Approval binds a version to the SHA-256 of its listening WAV. A prepared multitrack session also binds the dry samples. Before assembly the tool reconstructs the preview from the selected microphones, checks both fingerprints, and rejects unresolved overlaps. After assembly it reopens the dry outputs, checks sample ownership and compares the archived bytes. [The verification guide](references/preflight.md) explains the tolerances and limits.

A dry-map check can catch an unintended channel move. It cannot decide whether a fill breathes, a cymbal tail sounds repeated, or a DAW compressor exaggerates a join. Listen through the transition with the band and check the current mix in mono.

### Scope and privacy

- Drums support changes of tempo and meter at bar boundaries and a first downbeat offset. Guitar and bass use a fixed 4/4 grid. The fill auditor can use measured time slots or a stepped tempo map. The offline delivery path requires aligned mono PCM24 WAV microphones. Some high-band screens need at least 32 kHz and explicit mic groups.
- The player uses PCM16 listening copies and shared monitoring gain. Pre-mixed A/B exports support listening and decision tracking. Dry delivery requires the original microphones and their edit maps.
- The scripts never operate Logic Pro directly. Perform any DAW import, grouping and bounce checks separately.
- Generated `data.js` files contain recoverable audio. Reports and plans can contain private paths. Keep sessions outside the source tree. Only open studios built from trusted inputs.

## Use as an agent skill

Choose any of the commands below from the checkout. Each produces a self-contained directory with its own entry point and a copy of the shared runtime. No other skill is required. The repository root is the band skill. The source folders under skills hold just the entry metadata. Use the installer to include the runtime.

```sh
python3 tools/install_skill.py baktune-drums
python3 tools/install_skill.py baktune-guitar
python3 tools/install_skill.py baktune-bass
python3 tools/install_skill.py baktune
```

The default parent is `~/.agents/skills`. Override it with `--location PATH`. Existing destinations are protected. Stage updates in a fresh directory, compare local changes and restart the agent session after installation.

> Use $baktune-drums to inspect these exports. Rank the transitions where the drums disagree with both guitars. Leave the files untouched and show me one natural repeat for each suggestion.

## Command line

Run `./baktune --help` in the checkout with Python 3 and uv on your PATH. The launcher resolves files relative to the caller and uses the locked project environment. To run it from any directory, link it into a directory on your PATH such as `ln -s "$PWD/baktune" ~/.local/bin/baktune`.

| Command | Purpose |
| --- | --- |
| `baktune mcp` | Run the local stdio server for an AI client |
| `baktune drums` | Screen drum timing from an analysis config |
| `baktune guitar`, `baktune bass` | Analyze or build a listening studio |
| `baktune band` | Rank passages or import annotations |
| `baktune demo`, `baktune serve` | Generate a demo or serve a local player |
| `baktune prepare`, `baktune delivery`, `baktune final` | Prepare, verify and review drum delivery |
| `baktune install-skill` | Install one self-contained skill |

Append `--help` to a command for its arguments. Existing script paths and saved review keys remain compatible.

## Development

Run `make check` for the lockfile, runtime export, Ruff, ty and the installer, engine and player test suites. The equivalent individual checks start with a locked environment.

```sh
uv sync --locked --extra mcp
uv run --locked --extra mcp ruff check . baktune
uv run --locked --extra mcp ruff format --check . baktune
uv run --locked --extra mcp ty check
uv run --locked --extra mcp python -m unittest discover -s tools
uv run --locked --extra mcp python -m unittest discover -s scripts
uv run --locked --extra mcp python -m unittest discover -s assets/player
```

Use `make audit` to look for newer versions and known advisories. Run `make update` to refresh the stable lock and test it. See [dependency maintenance](docs/dependencies.md) for optional format tests, the pip export and weekly update proposals.

The test suite generates temporary audio locally. [Browser checks](tools/README.md) exercise playback routing, layout, waveform navigation and decisions. [Design notes](assets/player/DESIGN.md) explain the review and final modes. English is the default UI. Add `--locale ko` when generating a demo or `"locale":"ko"` in a session config for Korean controls.
