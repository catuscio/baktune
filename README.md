# BakTune · 박튠

**Tighten the timing. Keep the groove.**

Work with your AI assistant to review drums, guitars and bass against the same band performance. Switch versions while a phrase loops, inspect timing differences and record the musician’s choice. Everything runs locally from aligned WAVs with Python and an offline browser player.

| Skill | Use it for | Output |
| --- | --- | --- |
| [BakTune Drums](skills/baktune-drums/SKILL.md) | Grouped mic edits, phase checks and fills | Review and verified dry drum delivery |
| [BakTune Guitar](skills/baktune-guitar/SKILL.md) | Picks, strums, independent doubles and lead phrasing | Experimental listening copies and edit maps |
| [BakTune Bass](skills/baktune-bass/SKILL.md) | Kick relationships, release timing and low-end joins | Experimental listening copies and edit maps |
| [BakTune](SKILL.md) | Choosing a reference per passage and coordinating reviews | Agent workflow using the instrument tools |

[Connect your AI assistant · Mac installer and local MCP](docs/local-mcp.md)

[Start a guitar or bass review](references/strings.md) · [Listening research](references/guitar-bass-research.md) · [Detection evaluation](docs/strings-evaluation.md)

![BakTune Drums showing a snare moved 13 ms earlier against guitar and bass, with version C approved](docs/review.jpg)

In the synthetic example above, the original snare lands 26 ms behind the grid. B moves it all the way back. C moves it halfway. Loop the phrase, switch versions while it plays, and decide how much space to leave after the previous kick.

[Try the demo](#try-the-demo) · [Bring your own recordings](#bring-your-own-recordings) · [Player controls](assets/player/STUDIO.md) · [Delivery guide](references/preflight.md)

## Command line

Run `./baktune --help` in the checkout with Python 3 and uv on your PATH. The launcher resolves files relative to the caller and uses the locked project environment. To run it from any directory, link it into a directory on your PATH such as `ln -s "$PWD/baktune" ~/.local/bin/baktune`.

| Command | Purpose |
| --- | --- |
| `baktune drums` | Screen drum timing from an analysis config |
| `baktune guitar`, `baktune bass` | Analyze or build a listening studio |
| `baktune band` | Rank passages or import annotations |
| `baktune demo`, `baktune serve` | Generate a demo or serve a local player |
| `baktune prepare`, `baktune delivery`, `baktune final` | Prepare, verify and review drum delivery |
| `baktune install-skill` | Install one self-contained skill |

Append `--help` to a command for its arguments. Existing script paths and saved review keys remain compatible.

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

### Build a dry delivery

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

## Bring your own recordings

Use common-origin WAV exports. The default installation reads PCM and IEEE float WAVs, including WAVEX. Dry delivery requires mono PCM24 WAVs. For trusted AIFF, FLAC and other supported inputs, see [optional formats and native decoder risks](docs/dependencies.md#optional-audio-formats).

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

- The player uses a fixed 4/4 grid. The fill auditor can use measured time slots or a stepped tempo map. The offline delivery path requires aligned mono PCM24 WAV microphones. Some high-band screens need at least 32 kHz and explicit mic groups.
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

## Development

Run `make check` for the lockfile, runtime export, Ruff, ty and both test suites. The equivalent individual checks start with a locked environment.

```sh
uv sync --locked --extra mcp
uv run --locked --extra mcp ruff check .
uv run --locked --extra mcp ruff format --check .
uv run --locked --extra mcp ty check
uv run --locked --extra mcp python -m unittest discover -s scripts
uv run --locked --extra mcp python -m unittest discover -s assets/player
```

Use `make audit` to look for newer versions and known advisories. Run `make update` to refresh the stable lock and test it. See [dependency maintenance](docs/dependencies.md) for optional format tests, the pip export and weekly update proposals.

The test suite generates temporary audio locally. [Browser checks](tools/README.md) exercise playback routing, layout, waveform navigation and decisions. [Design notes](assets/player/DESIGN.md) explain the review and final modes. English is the default UI. Add `--locale ko` when generating a demo or `"locale":"ko"` in a session config for Korean controls.
