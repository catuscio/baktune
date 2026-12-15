# Install BakTune on Mac

[한국어](free-preview.ko.md) · Apple silicon only · macOS 13+ · Not notarized by Apple

You need **Codex, Claude Desktop or Claude Code** and internet for setup. [Upgrading from Preview 1?](#manage)

[Choose an AI app first](agents.md) · [Try the example without recordings](#demo)

1. Click [**Download BakTune**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.2/BakTune-preview-arm64.zip).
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

1. Select **Connect a recording folder** and check the AI client you use.
2. Click **Select folder** and choose a folder dedicated to one song. All existing connections share its subfolders too. Filenames and measurements may reach your AI provider.

![Select your agent and recording folder in the BakTune plugin](../screenshots/18-connect-en.png)

3. After **Settings saved**, restart your AI client and send this message.

> List the tracks with BakTune and call open_player for my song. Wait before editing.

When you see your tracks, choose [drums](#drums) or [guitar and bass](#strings).

<a id="demo"></a>

## Play the example

Choose **Connect the example**, select your client and click **Continue**. All existing connections switch to the example only. Restart the client and ask “Use BakTune open_player to open the example.”

Click **▶** beside **Paper Lanterns**. When the waveform appears, click **▶** at the bottom center to play.

![Home with the large white play button beside Paper Lanterns](../screenshots/01-home.png)

Switch between **A Original**, **B Aligned** and **C Relaxed** at the top. Click **Approve** at the bottom right to keep your favorite. Look for the **✓** on your choice.

![Take C is playing with zero approvals so far](../screenshots/07-compare-takes.png)

[Open my recordings](#setup) · [Connect AI](#ai) · [Drums](#drums) · [Guitar and bass](#strings)

<a id="setup"></a>

## Prepare your first song

Make a new folder for one song. Export separate WAVs for kick, snare, left and right overheads, rhythm guitar and bass, for example. Use the same start, end and sample rate for every track. Keep the silence before a late guitar entrance so the tracks line up.

Choose this folder when you [connect your agent](#ai).

<a id="drums"></a>

## Compare one drum hit and export

1. Check the tracks your agent opened. To resume, go to **Sessions → Open recording or project**.
2. Enter the recording tempo in BPM. For a count-in or leading silence, set **Bar one starts at (seconds)** to the first downbeat. The screenshot uses 120 BPM as an example.
3. Check only drum microphones from the same performance. Confirm each role on the right. Use 2–32 mono 24-bit drum WAVs. Unchecked guitar and bass tracks remain audible. Click **Save project**.

![Four grouped microphones with a role for each](../screenshots/02-import-tracks.png)

4. In **Analysis**, pick one hit and click **Use in comparison**. The snare in the first row is 24 milliseconds late relative to the grid. Listen before deciding whether to move it.

![The button at the right of each row adds a timing candidate](../screenshots/04-timing-candidates.png)

5. In **Compare**, check the bar and shift. Negative moves earlier, positive later. Click **Prepare takes**, then **▶** beside the passage. Listen across both transitions before approving.

![A green check marks the approved take C](../screenshots/12-approve-c.png)

6. Choose **‹ Session → Export**. If the selection count is incomplete, check **Compare** for pending passages or **Revisit** flags.
7. Click **Export in project**. When **Verified** appears, click **▶** for a final listen and **Show folder** to find **Drums.zip** for your mix engineer. Keep the project and originals.

![Verified drum export with a folder button and final playback](../screenshots/15-verified-export.png)

<a id="strings"></a>

## Compare one guitar or bass note

Check the detected notes by ear. Start with fixed-tempo 4/4 and beat one at the start of the file.

1. Return to **Sessions** and click **Guitar / bass → Choose performance**. Open the WAV to edit and set the instrument, technique and BPM.
2. Add a **Timing reference**, such as kick for bass. Link DI and amp channels only if they recorded the same performance simultaneously. Keep separately played doubles independent.
3. Set the first and last bars. Click **Analyze notes → Select note**. Try **-10** to move the note ten milliseconds earlier.
4. Click **Prepare comparison** and approve a take for each passage. Choose **‹ Session → Export WAVs** and pick a fresh location.

<details>
<summary>Optional · Check the ZIP against the published checksum</summary>

We recommend downloading [**SHA256SUMS**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.2/SHA256SUMS) from the same release. Keep both files in Downloads with their original names. If your browser expanded the archive, retrieve the original ZIP. Open Terminal and paste this line.

```sh
cd ~/Downloads && shasum -a 256 -c SHA256SUMS
```

Look for OK after the filename. Stop on a mismatch. A match confirms the file matches the release checksum. It cannot establish safety.

</details>

<a id="manage"></a>

## Update or uninstall

1. Save and quit the player and AI clients. Set aside the old BakTune and BakTune Connect apps.
2. Move the new BakTune into Applications. Open it and choose **Update to this version**. If you never configured a client, [connect your agent](#ai) first.
3. Restart your AI client and check that it can open the player. Then trash only the old apps. Running the old uninstaller also disconnects the new plugin.

To uninstall completely, choose **Disconnect and uninstall** in the new BakTune and move it to the Trash. Projects and settings backups remain. Keep backups private because they can include credentials.
