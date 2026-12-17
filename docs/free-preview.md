# Install BakTune on Mac

[한국어](free-preview.ko.md) · Preview 4 · Apple silicon · macOS 13+ · Not notarized by Apple

**Set up BakTune on the Mac that holds your recordings. Ask your AI to open the player.** You can try the example without preparing any files.

[Install](#install) · [Try the example](#demo) · [Connect a song](#ai) · [Troubleshoot](#help) · [Update or uninstall](#manage)

<a id="clients"></a>

## Where are you chatting?

**Browser or phone** · Ask for installation help in chat. Standard ChatGPT and Claude web chats can’t open your Mac folder through Preview 4. Sign in to an AI app on your Mac. [Download Claude Desktop](https://claude.ai/download) · [Local connections](https://support.claude.com/en/articles/11725091-when-to-use-desktop-and-web-connectors)

<a id="chatgpt"></a>
<a id="claude"></a>

| Your AI | Check this in BakTune | After **Settings saved** |
| --- | --- | --- |
| Claude for Mac | **Claude Desktop** | Reopen Claude and start a new chat with local tools. |
| Codex for Mac | **ChatGPT (Codex)** | Reopen Codex and start a new local chat. |
| ChatGPT for Mac | **ChatGPT (Codex)** | Try this only if local Codex tools are available. If missing, use Codex or Claude Desktop. |
| Codex in Terminal | **ChatGPT (Codex)** | Restart Codex locally. Check that `/mcp` lists `baktune`. |
| Claude Code in Terminal | **Claude Code** | Restart Claude Code locally. Check that `/mcp` lists `baktune`. |

Tool access depends on your account and workspace. [ChatGPT’s local Codex settings](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) have not been verified with Preview 4.

<details>
<summary>Already using Claude Code and want to stay in a browser?</summary>

After connecting Claude Code on your Mac, run `/remote-control` there and follow the link. Keep your Mac and session running. [Claude Code Remote Control](https://code.claude.com/docs/en/remote-control) is unverified with BakTune. Try the example first.

</details>

<a id="install"></a>

## Download and install

1. On your Mac, click [**Download BakTune Preview 4**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.4/BakTune-preview-arm64.zip). Keep the Mac online for setup.
2. In **Finder → Downloads**, double-click **BakTune-preview-arm64.zip**. Already see the **BakTune** folder? Go to step 3.
3. Drag the whole **BakTune** folder to **Applications** in the sidebar.
4. Quit the AI app with **⌘Q**, or exit your AI session in Terminal. Open **Applications → BakTune** and double-click **BakTune**. You’ll see **Which AI do you use?**

<details>
<summary>Optional · Check the ZIP against the published checksum</summary>

Save [**SHA256SUMS**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.4/SHA256SUMS) and the original ZIP in Downloads. Keep both filenames. In Terminal, run the following.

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
2. When **Settings saved** appears, reopen your AI app. Send this in a new chat.

   > Open the BakTune example and check my choices after I listen.

3. In **Paper Lanterns**, press **▶** below the waveform. Switch between **A Original**, **B Aligned** and **C Relaxed**.
4. Approve your favorite, including A if you prefer it. A **✓** marks your choice. You can ask the AI to check what you chose.

![Choosing take C in Paper Lanterns](../screenshots/hero-en.jpg)

<a id="setup"></a>
<a id="ai"></a>

## Connect your recordings

1. **Finder** · Put one song’s WAVs in a folder. For Preview 4, export every track with the same start, end and sample rate. Keep the silence before each part comes in.

   | Example folder | What goes inside |
   | --- | --- |
   | `My Song/Drums` | `Kick.wav`, `Snare.wav`, `OH L.wav`, `OH R.wav` |
   | `My Song/Guitar` | `Guitar DI.wav`, `Guitar Amp.wav`, `Double.wav` |
   | `My Song/Bass` | `Bass DI.wav`, `Bass Amp.wav` |

   Use any filenames. Choose **My Song** to hear the parts together.

2. **BakTune** · Quit the player and AI app. Reopen BakTune or click **Back to setup**. Check your app on the left. Choose **My recordings → Select folder**.

   ![AI app on the left, My recordings on the right](../screenshots/preview3-connect.en.png)

3. Select the song folder in the Mac picker. All connected clients can access WAVs in this folder and its subfolders. Filenames and measurements may reach your AI provider. Check the path before clicking **Continue**.
4. **AI app** · After **Settings saved**, reopen the app and send this in a new local chat.

   > List my recordings and open my song in BakTune. Wait before editing.

Check the song name and **Recordings**. Try asking your AI, “Does the chorus rush? Suggest one passage to hear first.” [Nothing opened?](#help)

[Drums](#drums) · [Guitar or bass](#strings) · [New instrument picker in the development build](#source)

<a id="drums"></a>

## Preview 4 · Drums

1. Expand **Manual setup** and enter **Tempo (BPM)**. For a count-in, expand **First downbeat · tempo and meter changes** and set **Bar one starts at (seconds)**.
2. Check only the mics from the same drum performance (2–32 mono 24-bit WAVs). Check the roles and click **Save project**. Leave guitar and bass unchecked to hear them as backing.
3. Under **Analysis**, click **Use in comparison** beside a hit. In **Compare**, check the passage and shift. Negative moves earlier, positive later.
4. Click **Prepare takes**. Listen through both transitions and approve a take for each passage. A keeps the original.
5. Choose **‹ Session → Export → Export in project**. Resolve any flagged passages in **Compare** first. After **Verified**, press **▶** for a final listen. **Show folder** opens the location of **Drums.zip**.

<details>
<summary>Save a song note in a drum project</summary>

Choose **Proposals → Share snapshot**. Tell your AI “For this song, remember to follow the lead guitar in the outro.”
In **Proposals → Check for proposals → Song notes**, choose **Confirm** or **Forget**.
The AI can read saved notes when you share this project again. You approve edits separately.

</details>

<a id="strings"></a>

## Preview 4 · Guitar or bass

Use a fixed 4/4 tempo with bar one at the start of the WAV. Choose mono or stereo 24-bit PCM or 32-bit float WAVs.

1. Expand **Manual setup → Guitar / bass → Choose performance**. Choose the WAV to edit. Set the instrument, playing style and BPM.
2. Add a **Timing reference**, such as the kick for bass. Link DI and amp only if they captured the same performance. Give separately played doubles their own comparisons.
3. Set the first and last bars. Click **Analyze notes → Select note**. Check the shift. For example, **-10 ms** moves the note ten milliseconds earlier.
4. Click **Prepare comparison**. Listen and approve one take per passage. Choose **‹ Session → Export WAVs** and select a fresh destination.

<a id="manage"></a>

## Update or uninstall

1. Save and quit the player and AI clients. Set the old BakTune folder aside. Keep BakTune Connect with it if present.
2. Move the new BakTune into Applications. Open it and choose **Manage → Update to this version → Continue**. If you never configured a client, [connect a song](#ai) first.
3. Restart your AI client and check that it can open the player. Then trash only the previous version. Running the old uninstaller also disconnects the new plugin.

To uninstall, choose **Manage → Disconnect and uninstall → Review removal** in the new BakTune and move it to the Trash. Projects and settings backups remain. Keep backups private because they can include credentials.

<a id="help"></a>

## Nothing opened?

- **Settings saved** means the configuration was written. **Player connection verified** appears after a connected AI opens the player. It doesn’t verify each account.
- **Your AI can’t find BakTune** · Check [the app you selected](#clients), restart it and try a fresh local chat. Check whether your workspace allows local tools.
- **Wrong song or missing tracks** · Stop, check that the folder contains WAV files and [select it again](#ai). Keep recordings, configuration files and tokens out of chat.

<a id="source"></a>

## Development build · One workflow for all three instruments

<details>
<summary>Built from source and see the instrument picker? Open these instructions. Preview 4 uses the separate controls above.</summary>

Use mono or stereo WAVs (24-bit PCM or 32-bit float, 22.05–384 kHz). Match starts and sample rates. Linked tracks must match in length too. Backing can end earlier or later.

1. Choose your song folder, check the WAV count and click **Continue**. After **Settings saved**, click **Copy request**. Reopen your AI app and paste it in a new chat.
2. Choose **Drums**, **Guitar** or **Bass**. Select only simultaneous recordings of the same performance. For guitar or bass, choose the clearest track first for note detection.
3. Check **Other files · change roles** for missing tracks. Confirm the take and start when asked.
4. Set **Tempo (BPM)** and **Timing reference**. Click **Save project → Proposals → Analyze and share** or **Share snapshot** if already analyzed.
5. Ask your AI about your part. For example, “Check the bass against the kick in my shared BakTune song. Send one passage to the player.”
6. Click **Check for proposals → Compare → Prepare takes**. Compare A (original), B (full shift) and C (half shift). Approve your choice for each passage and listen again wherever flagged.
7. Choose **‹ Session → Export → Export in project**. You’ll get individual WAVs and **Drums.zip**, **Guitar.zip** or **Bass.zip**. Click **Listen to final**. Keep the originals and project.

For a separate take, choose **‹ Sessions → New performance**.

</details>

[Installation warning](#security) · [Update or disconnect](#manage) · [What we tested](verification.md)
