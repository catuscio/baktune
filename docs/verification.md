# Evidence and release checks

[Mac guide](free-preview.md) · [Architecture](architecture.md) · [Test commands](developer.md#development)

## Preview 2 evidence

Recorded on Apple silicon, macOS 27.2.1, December 2026. These results describe the [tagged build](https://github.com/catuscio/baktune/tree/v0.1.0-preview.2), not a guarantee for current development. [Original test notes](https://github.com/catuscio/baktune/blob/v0.1.0-preview.2/docs/compatibility.ko.md) include earlier runs and retries.

| Scope | Evidence | Still to verify |
| --- | --- | --- |
| Installation | Temporary home, English and Korean setup, offline failure and retry, three client profiles, example and folder launch through local MCP, blocked direct player launch, update, removal and retention | Clean Mac with no developer tools, Finder permissions and download warning |
| AI | Codex CLI tool calls with synthetic WAVs, Claude Code local connection, Claude Desktop configuration tested via SDK, separate ChatGPT example prototype | Real conversations, desktop permissions, plugin distribution and web pairing |
| Engine | 168 Python checks, Rust test, optional formats and upgrade from a pre-Astryx project with restored choices, history and four identical WAVs | External devices and long sessions |
| Formal | TLC checked 5,833 approval, 102 project and 19 recovery states. Removing ten guards separately produced counterexamples | Models cover their specified bounds. See [TLA+](../formal/README.md) |
| Distribution | Unnotarized Apple silicon preview. Earlier Intel development builds ran under Rosetta. Windows cases simulated on Mac | Native Windows and Intel installations, signing and notarization |

## Audio baseline

- Synthetic drum matrix across 44.1, 48, 96 and 22.05 kHz with 2, 8, 4 and 32 mics respectively. All 46 outputs matched independent PCM24 expectations. A private eight-channel legacy map reproduced 199 fades across 45 passages with zero difference outside fades and up to one PCM24 step inside. Preserve previous approvals with their original audio. Never transfer them to a new render.
- Two separate stereo float32 guitar performances and a mono PCM24 bass performance retained source hashes. Candidate hashes and unchanged samples outside the test passages matched. [Onset measurements](strings-evaluation.md) use development data. [Research protocol](onset-research.ko.md) describes held-out evaluation.
- Fixed stereo WebKit checks compared solo, mono, click and return signals. Stable windows excluded the first 60 ms and final 20 ms between switches. Verify real cymbal and tom tails, polarity, guitar bends and bass releases in context.
- A five-minute 48 kHz synthetic 16-channel session took 4.30 s for the first analysis and 2.7 ms for cache reuse. Preparing 100 two-second edits took 2.98 s and added about 86 MiB. Peak worker RSS increased from about 202 MiB at 10 edits to 215 MiB at 100. These are observations on one setup.

## Before a release

Run on a clean checkout. Use temporary profiles and synthetic audio. The install check may download dependencies.

```sh
make check-p0
make check-formats
tools/check-upgrade.sh
uv run --locked --extra mcp python tools/check-client-local.py
uv run --locked --extra mcp python desktop/benchmark.py --projects --edits 100
out=$(tools/mac/free-preview.sh | tail -1)
tools/mac/check-connect.sh "$out/BakTune/BakTune.app"
tools/mac/check-install.sh "$out/BakTune/BakTune.app"
```

Use tools/mac/check-volume.sh on a disposable Mac volume, desktop/check-mac.sh --intel with Rosetta and tools/platform-windows.ps1 on Windows as separate platform checks. For signed releases use `tools/mac/release.sh /path/to/BakTune.app --notarize` with BAKTUNE_SIGN_ID and BAKTUNE_NOTARY_PROFILE. Keep credentials out of source. Check the published ZIP and checksum after download.

For each enabled client record the app version, mode, restrictions, successful tool call, open player, approval and verified export. Verify that rejection, stale proposals and disconnect preserve previous decisions. Separately test an unfamiliar Mac with five non-developer musicians. Give them only the repository link. The target is four independent completions through installation, first comparison, a requested change, approval and verified export. **No participants have been scored yet.**
