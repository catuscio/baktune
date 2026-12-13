# Drum Tighten

**Edit live drums against the band, hear alternatives in place, and deliver the chosen takes as aligned microphone tracks.**

Drum Tighten is a local Python toolkit, a browser player and an optional [agent skill](SKILL.md). It works from exported audio. You can use it without a DAW integration or an AI account.

![Drum Tighten showing a snare moved 13 ms earlier against guitar and bass, with version C approved](docs/review.jpg)

In the synthetic example above, the original snare lands 26 ms behind the grid. B moves it all the way back. C moves it halfway. Loop the phrase, switch versions while it plays, and decide how much space to leave after the previous kick.

[Try the demo](#try-the-demo) · [Bring your own recordings](#bring-your-own-recordings) · [Player controls](assets/player/STUDIO.md) · [Delivery guide](references/preflight.md)

## Try the demo

You need Python 3.10 or newer, a modern browser and a working SoundFile installation. The demo generates its own microphones, guitar and bass. All audio stays on your machine.

```sh
git clone https://github.com/catuscio/drum-tighten.git
cd drum-tighten
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/demo.py ../drum-demo
python assets/player/serve_studio.py ../drum-demo/studio
```

Open [the first section](http://127.0.0.1:18775/index.html?1). Start at a comfortable monitoring level. The server binds to loopback. Press Ctrl+C in the terminal to stop it.

1. Click **Focus · Loop** and press **Play**. Listen for the snare against the guitar.
2. Press **A**, **B** or **C**. Playback continues at the same position. Open **Hits** to compare the offsets or **Mixer** to isolate the drums.
3. Approve the version you prefer. Move to the second section with **→** and listen to the kick return. You can approve the original too.
4. Choose **Details → Export decisions** after both sections have a choice. Save the file as `../drum-demo/snapshot.json`. A Revisit flag keeps a section open.

The selected button tells you what is playing. A check tells you what is approved. Browser decisions are local to the profile, host, port and project ID. Export your decisions before changing any of those.

### Build a dry delivery

Run the commands below from the repository root with the same virtual environment active. Each build needs a new directory.

```sh
python scripts/delivery.py build ../drum-demo/plan.json ../drum-demo/snapshot.json ../drum-demo/release
python scripts/delivery.py verify ../drum-demo/release/Drums/group.json ../drum-demo/release/Drums.zip --receipt ../drum-demo/release/receipt.json
python scripts/final_player.py ../drum-demo/plan.json ../drum-demo/release ../drum-demo/listen
python assets/player/serve_studio.py ../drum-demo/listen --port 18776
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

The repository root is a skill directory. Install a fresh copy in the skill location your agent uses. For a personal Codex installation, run this from the cloned repository before starting a new session.

```sh
mkdir -p "$HOME/.agents/skills"
git clone https://github.com/catuscio/drum-tighten.git "$HOME/.agents/skills/drum-tighten"
```

If a copy already exists, compare it and preserve local changes before updating. Point the agent to the Python environment with the dependencies installed.

> Use $drum-tighten to inspect these exports. Rank the transitions where the drums disagree with both guitars. Leave the files untouched and show me one natural repeat for each suggestion.

## Development

```sh
python -m unittest discover -s scripts
python -m unittest discover -s assets/player
python scripts/maintenance.py compare /path/to/another/player-template
```

The test suite generates temporary audio locally. [Browser checks](tools/README.md) exercise playback routing, layout, waveform navigation and decisions. [Design notes](assets/player/DESIGN.md) explain the review and final modes. English is the default UI. Add `--locale ko` when generating a demo or `"locale":"ko"` in a session config for Korean controls.
