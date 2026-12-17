# Install BakTune on Mac

[한국어](free-preview.ko.md) · Preview 5 · Apple silicon · macOS 13+ · Not notarized by Apple

**Set up BakTune on the Mac that holds your recordings. Ask your AI to open the player.** You can try the example without preparing any files.

[Install](#install) · [Try the example](#demo) · [Connect a song](#ai) · [Troubleshoot](#help) · [Update or uninstall](#manage)

<a id="clients"></a>

## Where are you chatting?

**Browser or phone** · Ask for installation help in chat. Standard ChatGPT and Claude web chats can’t open your Mac folder through Preview 5. Sign in to an AI app on your Mac. [Download Claude Desktop](https://claude.ai/download) · [Local connections](https://support.claude.com/en/articles/11725091-when-to-use-desktop-and-web-connectors)

<a id="chatgpt"></a>
<a id="claude"></a>

| Your AI | Check this in BakTune | After **Settings saved** |
| --- | --- | --- |
| Claude for Mac | **Claude Desktop** | Reopen Claude and start a new chat with local tools. |
| Codex for Mac | **ChatGPT (Codex)** | Reopen Codex and start a new local chat. |
| ChatGPT for Mac | **ChatGPT (Codex)** | Try this only if local Codex tools are available. If missing, use Codex or Claude Desktop. |
| Codex in Terminal | **ChatGPT (Codex)** | Restart Codex locally. Check that `/mcp` lists `baktune`. |
| Claude Code in Terminal | **Claude Code** | Restart Claude Code locally. Check that `/mcp` lists `baktune`. |

Tool access depends on your account and workspace. [ChatGPT’s local Codex settings](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) have not been verified with Preview 5.

<details>
<summary>Already using Claude Code and want to stay in a browser?</summary>

After connecting Claude Code on your Mac, run `/remote-control` there and follow the link. Keep your Mac and session running. [Claude Code Remote Control](https://code.claude.com/docs/en/remote-control) is unverified with BakTune. Try the example first.

</details>

<a id="install"></a>

## Download and install

1. On your Mac, click [**Download BakTune Preview 5**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.5/BakTune-preview-arm64.zip). Keep the Mac online for setup.
2. In **Finder → Downloads**, double-click **BakTune-preview-arm64.zip**. Already see the **BakTune** folder? Go to step 3.
3. Drag the whole **BakTune** folder to **Applications** in the sidebar.
4. Quit the AI app with **⌘Q**, or exit your AI session in Terminal. Open **Applications → BakTune** and double-click **BakTune**. You’ll see **Which AI do you use?**

<details>
<summary>Optional · Check the ZIP against the published checksum</summary>

Save [**SHA256SUMS**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.5/SHA256SUMS) and the original ZIP in Downloads. Keep both filenames. In Terminal, run the following.

```sh
cd ~/Downloads && shasum -a 256 -c SHA256SUMS
```

Expect OK. Stop on a mismatch. A match only confirms the downloaded bytes.

</details>

<a id="security"></a>

## Is the first launch blocked?

Already open? [Try the example](#demo). The diagrams show the relevant macOS messages and controls.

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

<a id="demo"></a>

## Try the example

1. Check [your AI app](#clients) on the left. Choose **Example song → Connect example → Continue**. Every BakTune connection switches to the example only.
2. When **Settings saved** appears, click **Copy request**. Reopen your AI app and paste the message into a new chat.

   > Open the BakTune example and check my choices after I listen.

3. In **Paper Lanterns**, press **▶** below the waveform. Switch between **A Original**, **B Aligned** and **C Relaxed**.
4. Approve your favorite, including A if you prefer it. A **✓** marks your choice. You can ask the AI to check what you chose.

![Choosing take C in Paper Lanterns](../screenshots/hero-en.jpg)

<a id="setup"></a>
<a id="ai"></a>

## Connect your recordings

1. **Finder** · Put copies of one song’s WAVs in a folder. Match the start and sample rate of every track. Keep the silence before each part comes in.

   Use mono or stereo WAVs (24-bit PCM or 32-bit float, 22.05–384 kHz). Linked tracks must match in length. Backing can end earlier or later.

   | Example folder | What goes inside |
   | --- | --- |
   | `My Song/Drums` | `Kick.wav`, `Snare.wav`, `OH L.wav`, `OH R.wav` |
   | `My Song/Guitar` | `Guitar DI.wav`, `Guitar Amp.wav`, `Double.wav` |
   | `My Song/Bass` | `Bass DI.wav`, `Bass Amp.wav` |

   Use any filenames. Choose **My Song** to hear the parts together.

2. **BakTune** · Quit the player and AI app. Reopen BakTune or click **Back to setup**. Check your app on the left. Choose **My recordings → Select folder**.

   ![AI app on the left, My recordings on the right](../screenshots/preview3-connect.en.png)

3. Choose the song folder. All connected clients can access WAVs in the folder and its subfolders. Filenames and measurements may reach your AI provider. Check the folder and WAV count, then click **Continue**.
4. After **Settings saved**, click **Copy request**. Reopen the AI app and paste the following into a new chat.

   > List my recordings and open my song in BakTune. Wait before editing.

Check the song name and **Recordings** in the player. [Nothing opened?](#help)

<a id="source"></a>
<a id="drums"></a>
<a id="strings"></a>

## Compare and export drums, guitar or bass

1. Choose **Drums**, **Guitar** or **Bass**. Select only simultaneous recordings of the same performance. For guitar or bass, choose the clearest track first for note detection.
2. Check **Other files · change roles** for missing tracks. Confirm the take and start when asked.
3. Set **Tempo (BPM)** and **Timing reference**. Click **Save project → Proposals → Analyze and share** or **Share snapshot** if already analyzed.
4. Ask your AI about your part. For example, “Check the bass against the kick in my shared BakTune song. Send one passage to the player.”
5. Click **Check for proposals → Compare → Prepare takes**. Compare A (original), B (full shift) and C (half shift). Approve your choice for each passage and listen again wherever flagged.
6. Choose **‹ Session → Export → Export in project**. You’ll get individual WAVs and **Drums.zip**, **Guitar.zip** or **Bass.zip**. Click **Listen to final**. Keep the originals and project.

For a separate take, choose **‹ Sessions → New performance**.

<details>
<summary>Which files should move together?</summary>

- **Drums** · Select the kick, snare, overhead and room tracks from the same take.
- **Guitar** · Link DI and amp from the same take. Start a new performance for each separately played double.
- **Bass** · Link DI and amp from the same take. To follow the kick, use it only as a timing reference.

</details>

<a id="manage"></a>

## Update or uninstall

[Download Preview 5](#install) to update manually. For the earlier controls, see the [Preview 4 guide](https://github.com/catuscio/baktune/blob/v0.1.0-preview.4/docs/free-preview.md).

1. Save and quit the player and AI clients. Set the old BakTune folder aside. Keep BakTune Connect with it if present.
2. Move the new BakTune into Applications. Open it and choose **Manage → Update to this version → Continue**. If you never configured a client, [connect a song](#ai) first.
3. Restart your AI client and check that it can open the player. Then trash only the previous version. Running the old uninstaller also disconnects the new plugin.

To uninstall, choose **Manage → Disconnect and uninstall → Review removal** in the new BakTune and move it to the Trash. Projects and settings backups remain. Keep backups private because they can include credentials.

<a id="help"></a>

## Nothing opened?

- **Settings saved** means the configuration was written. **Player connection verified** appears after a connected AI opens the player. It doesn’t verify each account.
- **Your AI can’t find BakTune** · Check [the app you selected](#clients), restart it and try a fresh local chat. Check whether your workspace allows local tools.
- **Wrong song or missing tracks** · Stop, check that the folder contains WAV files and [select it again](#ai). Keep recordings, configuration files and tokens out of chat.

[Installation warning](#security) · [Update or disconnect](#manage) · [What we tested](verification.md)
