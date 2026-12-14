# Connect a local AI assistant

## Mac setup (Apple silicon preview)

1. Quit the clients you want to configure. Open the locally built BakTune.app. This preview has an ad hoc signature and no Apple notarization. macOS may block a downloaded copy.
2. Choose Codex, Claude Desktop or Claude Code. Pick a dedicated song folder containing aligned WAV exports. Every configured BakTune client shares this folder, including its subdirectories. Run setup again to change it. The first install uses the bundled uv to download Python 3.12 and locked dependencies.
3. Restart the client. Ask “Use BakTune to list my WAVs. Wait for me to confirm the track roles.” Try “Open the synthetic demo” before a real review. If the client supports prompts, request the workflow for band, drums, guitar or bass.
4. Confirm BPM, origin, grouping and the reference. Ask for analysis first. For example, “Compare the bass with kick in bars 37–38 at 72 BPM. Leave anticipations alone.” Then ask for a preview and open its loopback link on the same Mac. Export decisions before closing the assistant.

The installer adds a local stdio entry to the selected client files. Existing skill directories are skipped. [Codex](https://developers.openai.com/codex/mcp/) uses ~/.codex/config.toml and ~/.agents/skills. Claude Code uses ~/.claude.json and ~/.claude/skills. [Claude Desktop](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop) uses ~/Library/Application Support/Claude/claude_desktop_config.json. Test each client after setup. ChatGPT Desktop and hosted web clients have no dedicated installer integration here.

Configuration backups under ~/Library/Application Support/BakTune/Backups may contain credentials. Keep them private. Setup stops on conflicting entries. To disconnect, remove the baktune server entry from each client, quit the clients and remove only the BakTune skills installed by setup. Save reviews before removing the BakTune support directory, which also holds runtimes and backups. Each install leaves earlier runtimes in place.

## Developers

Build on Apple silicon with Xcode command line tools and Homebrew uv using `tools/mac/build.sh`. Stage any new source files first. The script packages Git-listed working files, produces an app, ZIP and SHA-256 checksum in a new sibling directory. Set UV_ROOT to a distribution with bin/uv and both license files if needed.

For a manual stdio connection use the absolute path to `./baktune` as command with arguments `["mcp","--root","/absolute/song/path"]`. Python and uv must be on the client's PATH. Use a dedicated folder. The server accepts relative WAV paths and excludes hidden files and symlinks. Each call creates its own output under the Reviews directory or the explicit --output path. Local playback stops on server exit or after eight hours idle. Anyone with local access to the port can load the preview. Audio processing stays local. Filenames, measurements and tool results can reach the AI provider.

| Tool | Scope |
| --- | --- |
| inventory | WAV metadata |
| demo | Synthetic drum comparison |
| screen_drums | Role-based analysis with optional downbeat offset |
| review_drums | 2–32 distinct aligned mono PCM24 captures with shared edits |
| strings | Guitar or bass analysis and optional listening variants |

Previews assume 4/4, bar one at sample zero and up to 20 seconds. Use the CLI for delivery. The bridge cannot approve a take or write into the DAW.
