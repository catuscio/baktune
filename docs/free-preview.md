# Install BakTune on Mac

[한국어](free-preview.ko.md) · Apple silicon only · Connect requires macOS 13+ · Not notarized by Apple

1. Click [**Download BakTune**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.1/BakTune-preview-arm64.zip).
2. In Finder → **Downloads**, double-click **BakTune-preview-arm64.zip**. Already see a **BakTune** folder? Skip to step 3.
3. Drag the **BakTune** folder to **Applications** in the sidebar.
4. Open **Applications → BakTune**. You’ll see two apps. Double-click **BakTune**. Leave **BakTune Connect** for later.

<a id="security"></a>

## If macOS says “BakTune.app Not Opened”

Already open? [Play the example](#demo). Screenshots show macOS in Korean.

**Stop if macOS reports malware or damage.**

**1.** Click **Done** at the bottom. The blue button moves the app to the Trash.

<img src="../screenshots/install/blocked.png" width="330" alt="Done below Move to Trash">

**2.** Go to **Apple menu → System Settings → Privacy & Security**. Scroll down on the right.

<img src="../screenshots/install/privacy.png" width="680" alt="Privacy & Security in the sidebar">

**3.** Under **Security**, check the blocked app is **BakTune.app**. Only if you trust the download above, click **Open Anyway** on the right.

<img src="../screenshots/install/security.png" width="680" alt="Open Anyway beside BakTune.app">

<details>
<summary>I can’t see Open Anyway</summary>

Double-click BakTune again, click **Done** and return here. The button appears for about an hour after you try to open the app. If it is still missing, see [Apple Support](https://support.apple.com/en-us/102445).

<img src="../screenshots/install/no-button.png" width="680" alt="Security without the button">

<img src="../screenshots/install/help.png" width="680" alt="Mac help on the time limit">

</details>

**4.** When asked again, click **Open Anyway** in the middle.

<img src="../screenshots/install/confirm.png" width="330" alt="Open Anyway in the middle">

**5.** Use **Touch ID** or click **Use Password** and enter your Mac administrator password.

<img src="../screenshots/install/authenticate.png" width="330" alt="Touch ID or Use Password">

If Connect shows the same alert on first launch, check the app name and repeat these steps.

<a id="demo"></a>

Click **▶** beside **Paper Lanterns**. When the waveform appears, click **▶** at the bottom center to play.

![Home with the large white play button beside Paper Lanterns](../screenshots/01-home.png)

Switch between **A Original**, **B Aligned** and **C Relaxed** at the top. Click **Approve** at the bottom right to keep your favorite. Look for the **✓** on your choice.

![Take C is playing with zero approvals so far](../screenshots/07-compare-takes.png)

[Open my recordings](#setup) · [Connect AI](#ai) · [Drums](#drums) · [Guitar and bass](#strings)

<a id="setup"></a>

## Prepare your first song

Make a new folder for one song. Export separate WAVs for kick, snare, left and right overheads, rhythm guitar and bass, for example. Use the same start, end and sample rate for every track. Keep the silence before a late guitar entrance so the tracks line up.

Save and quit BakTune with **⌘Q**. Open **BakTune Connect**. Initial setup needs internet and downloads about 55 MB. Allow at least 500 MB free plus room for recordings and exports.

![Connect showing the example-only option selected](../screenshots/18-connect.png)

**The first option in the picture shares only demo choices.** For your recordings, pick one of these instead.

| Goal | Select on the left | Next |
| --- | --- | --- |
| Work locally or use a web assistant | Third option, **Set up audio without AI** | Click **Continue** |
| Use an installed AI client | Second option, **Connect a recording folder** | [Connect an assistant](#ai) |

When you see **Done**, close Connect and reopen **BakTune**. You only need setup once. Choose [drums](#drums) or [guitar and bass](#strings).

<a id="drums"></a>

## Compare one drum hit and export

1. Click **Open recording or project** and choose the song folder, or drag the folder onto Home.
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

This feature is experimental. Start with fixed-tempo 4/4 and beat one at the start of the file.

1. From Home, click **Guitar / bass → Choose performance**. Open the WAV to edit and set the instrument, technique and BPM.
2. Add a **Timing reference**, such as kick for bass. Link DI and amp channels only if they recorded the same performance simultaneously. Keep separately played doubles independent.
3. Set the first and last bars. Click **Analyze notes → Select note**. Try **-10** to move the note ten milliseconds earlier.
4. Click **Prepare comparison** and approve a take for each passage. Choose **‹ Session → Export WAVs** and pick a fresh location.

<a id="ai"></a>

## Connect an assistant

For **Codex, Claude Desktop or Claude Code**, first save and quit the client.

1. Open Connect. Pick **Connect a recording folder** and check only the clients you use.
2. Click **Select folder** and choose one song. Every existing BakTune connection shares this folder and its subfolders. Filenames and measurements may reach the AI service. Avoid sharing your whole music library.
3. When you see **Done**, restart your AI client and send this message.

> Use BakTune to list the WAVs in my connected folder. Let me confirm which tracks are kick and guitar. Leave the files unchanged.

Once you see your filenames, try “Find a kick that rushes ahead of the rhythm guitar in the chorus. Let me compare one passage with the original.”

**Only seeing the demo?** Choose the second option in Connect again. The first option, **Share example choices**, changes every existing connection to example-only mode.

**Using ChatGPT or Claude on the web?** Run drum analysis, open **AI**, expand the web option and click **Prepare request**. Review the text, copy it into your chat and paste the JSON portion of the reply back into BakTune. The assistant sees the measurements you send and has no direct access to your WAVs.

<details>
<summary>Optional · Check the ZIP against the published checksum</summary>

We recommend downloading [**SHA256SUMS**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.1/SHA256SUMS) from the same release. Keep both files in Downloads with their original names. If your browser expanded the archive, retrieve the original ZIP. Open Terminal and paste this line.

```sh
cd ~/Downloads && shasum -a 256 -c SHA256SUMS
```

Look for OK after the filename. Stop on a mismatch. A match confirms the file matches the release checksum. It cannot establish safety.

</details>

<a id="manage"></a>

## Update or remove

Check GitHub manually for previews. Optional weekly checks in Connect only look for stable releases and never auto-install. Save and quit the apps and connected clients. Replace both apps together. If you installed the engine, open the new Connect and choose **Update to this version**.

To remove, quit BakTune and connected clients. Run **Disconnect and uninstall** in Connect, then move both apps to the Trash. If you only tried the example, simply remove both apps. Keep your projects and backups separately. Keep settings backups private because they may contain credentials.
