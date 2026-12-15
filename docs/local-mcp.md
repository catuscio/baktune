# Connect a local AI assistant

In the paired Mac preview, **BakTune** is the player and **BakTune Connect** is the installer. Use **AI 없이 오디오 엔진 준비** to prepare the engine without adding clients. Existing settings are retained. For validation and experimental clients see [the distribution checklist](distribution.ko.md).

## Desktop example only

In the connection helper, choose **예제 선택만 AI에 연결** and select the client. This switches every existing BakTune connection to a single read-only tool without a recording folder. Restart clients and ask for `demo_decisions` after choosing takes in the Tauri player. The browser demo is a different session. With an existing recording folder, use **이 버전으로 업데이트** to keep that folder and add the same tool. See [Mac verification](p0-verification.ko.md).

## Mac setup (Apple silicon preview)

1. Quit the clients you want to configure. Open BakTune Connect (called BakTune.app when built by tools/mac/build.sh alone). This preview has an ad hoc signature and no Apple notarization. macOS may block a downloaded copy.
2. Select **설치 또는 녹음 폴더 변경** (install or change folder). Choose Codex, Claude Desktop or Claude Code. Pick a dedicated song folder containing aligned WAV exports. Every configured BakTune client shares this folder, including its subdirectories. Run setup again to change it. The first install uses the bundled uv to download Python 3.12 and locked dependencies.
3. Restart the client. Ask “Use BakTune to list my WAVs. Wait for me to confirm the track roles.” Try “Open the synthetic demo” before a real review. If the client supports prompts, request the workflow for band, drums, guitar or bass.
4. Confirm BPM, origin, grouping and the reference. Ask for analysis first. For example, “Compare the bass with kick in bars 37–38 at 72 BPM. Leave anticipations alone.” Then ask for a preview and open its loopback link on the same Mac. Export decisions before closing the assistant.

The installer adds a local stdio entry to the selected client files. Existing skill directories are skipped. [Codex](https://developers.openai.com/codex/mcp/) uses ~/.codex/config.toml and ~/.agents/skills. Claude Code uses ~/.claude.json and ~/.claude/skills. [Claude Desktop](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop) uses ~/Library/Application Support/Claude/claude_desktop_config.json. Test each client after setup. ChatGPT Desktop and hosted web clients have no dedicated installer integration here.

## Update or disconnect on macOS

Quit all connected clients first. Open the new copy of BakTune Connect.

- **이 버전으로 업데이트** uses the version bundled in this app. It keeps the shared folder and client settings. Choose the install option instead if the original folder moved. Setup tracks the files of the skills it installs and preserves changed or independently installed copies, including skills from older installers without a receipt.
- **박튠 연결 및 설치 파일 제거** disconnects all three supported clients and moves managed skills, launch files and recognized runtimes to the Trash. It needs the managed Python installation. A customized server entry can prevent removal. Remove that entry manually and retry. Move the installer app itself to the Trash when finished.
- Both installation and update retire older recognized runtimes to the Trash. Check the new version before emptying it. Shared Python and uv caches remain available to other tools.
- Recordings, browser approvals, Reviews and Backups are retained. Configuration backups under `~/Library/Application Support/BakTune/Backups` may contain credentials. Keep them private. Export decisions before switching sessions and review the remaining files before deleting them.

## Developers

Build on Apple silicon with Xcode command line tools and Homebrew uv using `tools/mac/build.sh`. Stage any new source files first. The script packages Git-listed working files, produces an app, ZIP and SHA-256 checksum in a new sibling directory. Set UV_ROOT to a distribution with bin/uv and both license files if needed.

For a manual stdio connection use the absolute path to `./baktune` as command with arguments `["mcp","--root","/absolute/song/path"]`. Python and uv must be on the client's PATH. Use a dedicated folder. The server accepts relative WAV paths and excludes hidden files and symlinks. Each call creates its own output under the Reviews directory or the explicit --output path. Local playback stops on server exit or after eight hours idle. Anyone with local access to the port can load the preview. Audio processing stays local. Filenames, measurements and tool results can reach the AI provider.

| Tool | Scope |
| --- | --- |
| demo_decisions | Read desktop example choices and revisit flags |
| inventory | WAV metadata |
| current_project | Read the currently shared desktop summary |
| propose_sections | Propose bar ranges for the shared project |
| request_cancel | Request cancellation of the linked job |
| demo | Synthetic drum comparison |
| screen_drums | Role-based analysis with optional downbeat offset |
| review_drums | 2–32 distinct aligned mono PCM24 captures with shared edits |
| strings | Guitar or bass analysis and optional listening variants |

Previews assume 4/4, bar one at sample zero and up to 20 seconds. Use the CLI for delivery. The bridge cannot approve a take or write into the DAW.

## Work with a desktop song

In the player, open a session and use **AI → Share snapshot** with a recording folder connected. This shares names, roles, optional timing candidates and choices across BakTune clients configured for that folder. It also permits cancellation of jobs started from this session while shared. Read `current_project` to acknowledge the snapshot. A snapshot persists locally until replaced or revoked. Share again after editing. **Stop sharing** revokes this exchange. To remove the underlying recording-folder access, disconnect in Connect.

For a user-requested proposal, pass the returned token to `propose_sections` with `sections` such as `[{"first":1,"last":2,"bar":1,"beat":4,"ms":-12}]`. One-based beats may be fractional. Negative values advance the hit. Submit up to 100 sections. Shifts must be finite and nonzero. Leave enough source audio for both fades. Optional `layout` accepts static markup such as `<p>Backbeat <move 1></p>`. The player supplies the numeric offset. It discards unsupported layouts. The user chooses **Check for proposals**, reviews the numbers and prepares the takes. No tool can approve a version. Call `request_cancel` only upon a user cancellation request, with both the token and current job ID. Cancellation may take until the next checkpoint.

### Language in a proposal

Read `current_project` before drafting. Its `language` is a tag such as `ko-KR`, `en-US` or `ja-JP` for new explanations. Its `locale` selects Korean or English player controls. Keep the musician's original words, instrument labels, filenames, measurements and IDs unchanged. For example, when the shared language is `ko-KR`, send the returned token and these fields to `propose_sections`.

```json
{
  "language": "ko-KR",
  "sections": [{"first": 1, "last": 2, "bar": 1, "beat": 4, "ms": -12}],
  "layout": "<p>기타에 맞춰 스네어를 조금 당겨 들어보세요. <move 1></p>"
}
```

The assistant writes the explanation directly. BakTune supplies the numeric value, sets the HTML language and isolates signed numbers from right-to-left text. A mismatched declared tag suppresses the layout and preserves the proposed movements. Older clients can omit the tag. BakTune checks the tag only. It sends no text to a translation service.

For `demo`, `review_drums` and `strings`, omit `locale` to use the current shared folder's preferences. Without a matching share, the local process uses its system locale, with English as the fallback. An explicit language tag overrides these defaults for one preview. Other languages use English controls and can retain assistant-written labels and explanations in the requested language.
