# Install BakTune on Mac

[한국어](free-preview.ko.md) · Apple silicon only · macOS 13+ · Not notarized by Apple

You need **Codex, Claude Desktop or Claude Code** and internet for setup. [Already have BakTune?](#manage)

[Choose an AI app first](agents.md) · [Try the example without recordings](#demo)

1. Click [**Download BakTune**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.3/BakTune-preview-arm64.zip).
2. In Finder → **Downloads**, double-click **BakTune-preview-arm64.zip**. Already see a **BakTune** folder? Skip to step 3.
3. Drag the **BakTune** folder to **Applications** in the sidebar.
4. Quit the AI client with **⌘Q**. Open **Applications → BakTune** and double-click **BakTune** to configure the plugin.

<a id="security"></a>

## Is the first launch blocked?

Already open? [Connect your agent](#ai). The diagrams show the relevant macOS messages and controls.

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

<a id="ai"></a>

## Connect your agent

First time here? [Try the example](#demo) before sharing any recordings.

1. On the left, check the [app you use](agents.md). **Detected** means the app was found on this Mac.
2. On the right, choose **My recordings → Select folder**. Select a folder for one song and click **Continue** to confirm. This folder and its subfolders are shared across all connected clients. Filenames and measurements may reach your AI provider.

![Choose a Mac app on the left and My recordings on the right](../screenshots/preview3-connect.en.png)

3. When **Settings saved** appears, reopen your AI app and send this in a new local chat.

> List my recordings and open my song in BakTune. Wait before editing.

Check the song name and expand **Recordings**. Once you see the right tracks, ask your AI which passages to compare. [Nothing opened?](agents.md#nothing-opened)

<a id="demo"></a>

## Play the example

1. Check your AI app on the left. Choose **Example song → Connect example → Continue**. All connected apps switch to the example only.
2. Reopen your AI app and ask **“Open the BakTune example and check my choices after I listen.”**
3. **Paper Lanterns** opens directly to the waveform. Press **▶** at the bottom center. If you’ve listened before, the player resumes at your last passage.
4. Switch between **A Original**, **B Aligned** and **C Relaxed**. Approve your favorite and look for **✓** beside your choice.

![Listening to take C in Paper Lanterns](../screenshots/hero-en.jpg)

[Open my recordings](#setup) · [Connect AI](#ai) · [Drums](#drums) · [Guitar and bass](#strings)

<a id="setup"></a>

## Prepare your first song

Make a new folder for one song. Export separate WAVs for kick, snare, left and right overheads, rhythm guitar and bass, for example. Use the same start, end and sample rate for every track. Keep the silence before a late guitar entrance so the tracks line up.

Choose this folder when you [connect your agent](#ai).

<a id="drums"></a>

## Compare one drum hit and export

1. In your song, expand **Manual setup**. To resume a saved project, choose **Open a session**.
2. Enter the tempo in BPM. If the recording starts with a count-in, set **Bar one starts at (seconds)** to the first downbeat.
3. Check only the drum mics from one performance (2–32 mono 24-bit WAVs). Confirm each role. Unchecked guitar and bass tracks remain audible. Click **Save project**.
4. In **Analysis**, click **Use in comparison** beside one hit. In **Compare**, check the bar and shift. Negative moves earlier, positive later.
5. Click **Prepare takes**. The player opens automatically. Listen across both transitions before approving.
6. Choose **‹ Session → Export**. If any passages are pending or flagged for another listen, finish them in **Compare**.
7. Click **Export in project**. When **Verified** appears, use **▶** for a final listen and **Show folder** to find **Drums.zip**. Keep the project and originals.

<a id="strings"></a>

## Compare one guitar or bass note

Check the detected notes by ear. Start with fixed-tempo 4/4 and beat one at the start of the file.

1. From your song folder, click **Manual setup → Guitar / bass → Choose performance**. Open the WAV to edit and set the instrument, technique and BPM.
2. Add a **Timing reference**, such as kick for bass. Link DI and amp channels only if they recorded the same performance simultaneously. Keep separately played doubles independent.
3. Set the first and last bars. Click **Analyze notes → Select note**. Try **-10** to move the note ten milliseconds earlier.
4. Click **Prepare comparison** and approve a take for each passage. Choose **‹ Session → Export WAVs** and pick a fresh location.

<details>
<summary>Optional · Check the ZIP against the published checksum</summary>

We recommend downloading [**SHA256SUMS**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.3/SHA256SUMS) from the same release. Keep both files in Downloads with their original names. If your browser expanded the archive, retrieve the original ZIP. Open Terminal and paste this line.

```sh
cd ~/Downloads && shasum -a 256 -c SHA256SUMS
```

Look for OK after the filename. Stop on a mismatch. A match confirms the file matches the release checksum. It cannot establish safety.

</details>

<a id="manage"></a>

## Update or uninstall

1. Save and quit the player and AI clients. Set the old BakTune folder aside. Keep BakTune Connect with it if present.
2. Move the new BakTune into Applications. Open it and choose **Manage → Update to this version → Continue**. If you never configured a client, [connect your agent](#ai) first.
3. Restart your AI client and check that it can open the player. Then trash only the previous version. Running the old uninstaller also disconnects the new plugin.

To uninstall completely, choose **Manage → Disconnect and uninstall → Review removal** in the new BakTune and move it to the Trash. Projects and settings backups remain. Keep backups private because they can include credentials.
