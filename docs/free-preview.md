# Install BakTune on Mac

[한국어](free-preview.ko.md) · Apple silicon · macOS 13 or later · Preview 12

[Download](#install) · [First launch](#security) · [Connect your assistant](#clients) · [Open your recordings](#ai) · [Optional analysis packs](#packs) · [Update](#manage)

<a id="install"></a>

## 1. Open BakTune

1. [**Download BakTune for free**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/BakTune-preview-arm64.zip) on the Mac with your recordings. The built-in audio engine can be set up offline. Cloud assistants and update downloads require internet access.
2. In **Finder → Downloads**, double-click **BakTune-preview-arm64.zip**. If you already see the **BakTune** folder, go to the next step.
3. Drag the entire **BakTune** folder to **Applications** in the sidebar.
4. In **Applications → BakTune**, double-click the **BakTune** app.

This preview has no Apple notarization. Continue only if you trust the publisher and downloaded it directly from the link above.

<details>
<summary>Optional · Check the ZIP against the published checksum</summary>

Save [**SHA256SUMS**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/SHA256SUMS) and the original ZIP in Downloads. Keep both filenames. In Terminal, run the following.

```sh
cd ~/Downloads && shasum -a 256 -c SHA256SUMS
```

Expect OK. Stop on a mismatch. A match only confirms the downloaded bytes.

</details>

<a id="security"></a>

## Is the first launch blocked?

Already open? [Connect your AI app](#clients). The diagrams show the relevant macOS messages and controls.

Use these steps only if Apple **could not verify** the app is free of malware. Stop if macOS reports malware or damage.

**1.** Click **Done** at the bottom of the first alert.

<img src="../screenshots/install/blocked.en.svg" width="460" alt="Done">

**2.** Go to **Apple menu → System Settings → Privacy & Security**. Scroll to **Security**. Only if you trust the BakTune.app download above, click **Open Anyway** on the right.

<img src="../screenshots/install/security.en.svg" width="460" alt="Open Anyway">

<details>
<summary>I can’t see Open Anyway</summary>

Double-click BakTune again, click **Done** and return here. The button appears for about an hour after you try to open the app. If it is still missing, see [Apple Support](https://support.apple.com/en-us/102445).

</details>

**3.** Click **Open Anyway** in the middle of the next alert.

<img src="../screenshots/install/confirm.en.svg" width="460" alt="Open Anyway">

**4.** Use **Touch ID**. To authenticate with your Mac administrator password instead, click **Use Password…**.

<img src="../screenshots/install/authenticate.en.svg" width="460" alt="Use Password…">

<a id="clients"></a>
<a id="chatgpt"></a>
<a id="claude"></a>

## 2. Connect your assistant

![BakTune shows a draft with a copy icon and buttons for ChatGPT and Claude.](../screenshots/preview6/home-en.png)

1. Click **Start with ChatGPT** or **Start with Claude**. If you see **Download** instead, click it to get the official Mac app. Sign in and return to BakTune.
2. BakTune registers the selected app. If prompted, save your work in that app, quit it with **⌘Q**, then click the same button again.
3. Review the draft in the new chat and send it yourself. If the message box is empty, click the **copy icon** next to the prompt in BakTune and paste with **⌘V**. You can add “Start with guitar” if you already know.

ChatGPT needs a Mac app with [local Codex tools](https://learn.chatgpt.com/docs/extend/mcp?surface=cli). For Claude, use [Claude for Mac](https://claude.com/download). Your account or organization may restrict local tools. [Check the connection](#help)

<details>
<summary>Using a browser, phone or terminal?</summary>

- Standard ChatGPT and Claude web chats and mobile apps can help you install BakTune. Opening recordings requires a local connection on your recording Mac.
- In BakTune, click the gear at the top right. Under **Terminal connections**, connect **Codex CLI** or **Claude Code**. Restart the local agent, check that `/mcp` lists `baktune`, then paste the request from the start screen.
- An existing Claude Code session can offer [Remote Control](https://code.claude.com/docs/en/remote-control) through a browser. This combination is unverified with BakTune. Keep your Mac running and use it to pick the folder and listen.

</details>

<a id="demo"></a>

**To try it without recordings**, replace the draft with “Open the BakTune example.” Press ▶ and switch between A, B and C, then approve your favorite. The example has no export.

<a id="setup"></a>
<a id="ai"></a>

## 3. Open your recordings

1. Put WAVs for one song in a folder. Include the backing you want to hear. Any filenames work. Keep backups and other songs outside this folder because BakTune includes subfolders.
2. When your assistant calls BakTune, a folder picker opens on the Mac. Select your song, check the folder name and WAV count, then click **Continue**. [Filenames and measurements may reach your AI provider.](privacy.md)
3. If you haven’t named an instrument, choose drums, guitar or bass in chat. Check the suggested track roles. Confirm which tracks captured the same take, the tempo and the timing reference.
4. Check the group, tempo and reference in the player. Choose **Review setup** if shown, then **Save and analyze**. When you save or open a ready project matching the connected recordings folder, BakTune automatically makes its summary available to the connected assistant. Saved decisions and version changes refresh it.

The summary includes track names, measurements and saved choices. Audio stays on the Mac. You can also ask for folder-only measurements without creating a project.

<details>
<summary>Which WAVs should move together?</summary>

Export every track from the same start at the same sample rate. Keep leading silence. Use mono or stereo WAVs at 24-bit PCM or 32-bit float, 22.05–384 kHz. Linked files must also end together. Backing may end elsewhere.

- **Drums** · Select the kick, snare, overheads, rooms and other channels recorded on the same take.
- **Guitar** · Link the DI and amp from one take. Work on separately played doubles independently.
- **Bass** · Link the DI and amp from one take. If you want to follow the kick, use it only as a timing reference.

</details>

<a id="source"></a>
<a id="drums"></a>
<a id="strings"></a>

## 4. Listen and decide

1. After analysis, ask “Which three passages should I listen to first?” A large offset can be intentional.
2. Try “Show me the first passage. Let me hear it a little earlier.” The player automatically prepares the latest valid proposal when idle. It preserves drafts and waits during active edits or playback. Pause or let playback finish to let a pending proposal open. Playback, approval and export remain manual.

![A waveform and the bars being inspected with the assistant](../screenshots/preview6/passage-en.png)

3. Press ▶ to compare **A** (original), **B** (suggested move) and **C** (half the move) when available. Listen to joins and sustain. Approve your preferred take for each passage.
4. Choose **‹ Session → Export → Export in project**. You’ll get individual WAVs and a ZIP for the instrument. Click **Listen to final** and keep your originals and project.

![Timing moves and checks for the selected join](../screenshots/preview6/checks-en.png)

For another take, choose **‹ Sessions → New performance**.

<a id="packs"></a>

## Optional analysis packs

Analysis, editing and export work without packs. Packs require Apple silicon and macOS 14 or later. In BakTune **Settings → Optional analysis packs**, install ONNX Runtime first. Then install a model and choose **Enable**. Only one beat model can run at a time. You can also enable the guitar model.

BakTune contacts GitHub for a pack only when you choose **Download**. The runtime and both beat models come from the BakTune Preview 12 release. Basic Pitch comes from Spotify’s official repository. To install offline, choose **Import** for each local file. Keep `runtime.zip` intact. BakTune checks each file’s size and SHA-256.

| Pack | File | MB |
| --- | --- | ---: |
| ONNX Runtime | [runtime.zip](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/runtime.zip) | 12.11 |
| Beat This! Small | [small0.onnx](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/small0.onnx) | 9.99 |
| Beat This! Full | [final0.onnx](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/final0.onnx) | 82.59 |
| Basic Pitch | [nmp.onnx](https://raw.githubusercontent.com/spotify/basic-pitch/v0.4.0/basic_pitch/saved_models/icassp_2022/nmp.onnx) | 0.23 |

[Credits and licenses](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/Analysis-Packs-NOTICES.txt) · [Checksums for the three release packs](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/Analysis-Packs-SHA256SUMS.txt)

Analysis runs on your Mac. If a model fails, BakTune reports it and uses built-in analysis. Check the pulse by ear if the tempo sounds doubled or halved. **Disable** keeps a model on disk. **Remove → Confirm removal** deletes the installed copy. Removing the runtime disables all models. Your approvals and manual timing choices stay intact.

### Development builds only

From BakTune home, choose **Download packs** at the top right of the start window, or **Settings → Optional analysis packs**. Opening the list only checks local files. Choose **Download** or **Import** for each file. Then choose **Enable** for the mode you want. The assistant can explain the steps and, when asked, check installation and activation. It cannot change packs.

The [source experiments](verification.md#development-audio) below are separate from the Preview 12 download. A fresh installation uses built-in analysis only. Neither neural models nor ONNX Runtime are bundled or fetched automatically. Importing a file leaves a new mode off.

- With Small and Full installed, choose **Enable ensemble** to run them in sequence. This replaces the active beat mode and takes longer. If the pulse conflicts with built-in analysis, choose a BPM before continuing.
- With Basic Pitch installed, choose **Enable bass** for extra listening cues. Guitar and bass have independent switches. Neither switch grants permission for the other.
- **Drum Bleed** is import-only. Choose the original `Drum-Bleed-1.zip` without unpacking it, or select `drum-bleed-1.onnx`. Keep the archive and its notice. Repacked ZIP files fail verification. It can hide some quiet markers in the overview, including real strokes. Inspect the passage to hear and check them. The pack cannot move a hit or make it editable.

Removing or repairing a damaged shared file turns off the modes that depend on it. Enable them again only if you want to use them. A musician-supplied BPM always takes precedence.

If the model pulse is within 3% of just one of two tempos, the assistant can identify that match. You still choose the BPM, including when one tempo is double the other. A passage spanning multiple tempos has no single BPM for the model to check.

Changing the beat mode or retrying a failed measurement can expire an automatic tempo in an open setup. Enter the BPM or confirm the displayed number before saving. Your manual BPM stays in place.
Reviewing a new track group for the same folder keeps that BPM, the first downbeat and any tempo or meter changes. Confirm the new group before saving.

## Reopen a session

After connecting an AI app, choose **Resume latest** on the BakTune start screen. For another song, choose **Open project** to see recent sessions or **Open recording or project** to select a saved `.baktune` folder.

With **Import archived drums**, select the original WAV folder, check the tempo and downbeat, then select the archived `group.json`. **Save as new project** creates comparisons without carrying over approvals. For guitar and bass, choose **Recover guitar or bass reviews**.

If a session record is damaged, BakTune checks the last saved record and source list. When a verified copy is available, check its revision and choose **Restore session**. BakTune keeps the damaged record separately. Older projects get a recovery copy when you next save a project revision.

<a id="manage"></a>

## Update or disconnect

**Development builds.** On first launch after replacement, BakTune refreshes existing managed connections and unmodified installed skills. It leaves custom or removed skills alone. Restart an already running AI client to load new tools. Choose **Resume latest** or **Open project** to continue a saved `.baktune` project with its drafts, comparisons and decisions. Reconnect external drives before opening linked recordings. An update preserves folder access and approval decisions. Check the project linking behavior above before reopening.

In the development build, **BakTune home → Settings → Check for updates** from the player looks for a new app version. After installation, BakTune looks for the saved project by path in recent sessions. If missing, open it manually. **Refresh AI connections** on the start screen keeps the installed app version. Enabling a pack affects the next analysis.

On Preview 9 or earlier, install Preview 12 manually from the link above. From Preview 10, save your work, close the player and AI apps, then choose **BakTune → Check for Updates…**. When a newer signed preview is available, choose **Download and install**. BakTune verifies the archive, replaces the app, refreshes existing connections and reopens. Run the app from a writable Applications folder.

If you move BakTune, quit the old copy and open the app once in its new location to refresh existing connections. Reopening the same app brings the current window forward.

Choose **Send feedback** in orb settings or ask your AI for a draft. Email is optional. Confirm on your Mac to send. [Privacy](privacy.md)

- **Update manually** after saving and quitting the player and AI apps. Set the old app aside and [install the new one](#install). **Settings → Refresh AI connections** preserves existing connections. To pick a song from chat, click the [connection button](#clients) once for each app you use. Once the new version works, trash only the old app.
- **Release a song** by asking “Disconnect this recording folder in BakTune.” **Proposals → Stop sharing** stops the link for the current open project. Reopening links it again while the folder remains connected.
- **Uninstall** using **Settings → Review removal** in the new app. Complete the removal and move the app to the Trash. Recordings, projects and settings backups remain. Backups may contain credentials. Uninstalling turns off the models and keeps their files. Remove packs in Settings first to free the space.

<a id="help"></a>

## Nothing opened?

Ask “Check my BakTune connection.” If the tool is missing, save your work, quit the AI app with **⌘Q** and click the app button in BakTune again. A regular web chat cannot open the Mac picker. [What we tested](verification.md) · [Tool guide](local-mcp.md)
