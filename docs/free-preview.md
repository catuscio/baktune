# Install the free Mac preview

[한국어](free-preview.ko.md) · [GitHub release](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.1)

**This preview has an ad hoc signature and no Apple Developer ID signature or notarization.** Its signature cannot establish the developer’s identity. If you are unsure whether to trust the app, wait for a notarized build. You need no paid developer account to download it.

[Demo](#demo) · [Setup](#setup) · [Drums](#drums) · [Guitar and bass](#strings) · [AI](#ai) · [Uninstall](#manage)

## 1. Download and verify

Check Apple menu → About This Mac for an Apple M-series chip. Connect requires macOS 13 or newer. We have not tested every version. This download does not support Intel Macs or Windows.

1. Under Assets on the release page, download [**BakTune-preview-arm64.zip**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.1/BakTune-preview-arm64.zip). The Source code links are for developers.

<details>
<summary>Optional · Check the ZIP against the published checksum</summary>

We recommend downloading [**SHA256SUMS**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.1/SHA256SUMS) from the same release. Keep both files in Downloads with their original names. If your browser expanded the archive, retrieve the original ZIP. Open Terminal and paste this line.

```sh
cd ~/Downloads && shasum -a 256 -c SHA256SUMS
```

Look for OK after the filename. Stop on a mismatch. A match confirms the file matches the release checksum. It cannot establish safety.

</details>

2. In Finder, open **Downloads** and double-click the ZIP. Skip this if your browser already expanded it.
3. Drag the **BakTune** folder onto **Applications** in the Finder sidebar. Open the folder in Applications to see both apps.

| App | When to open it |
| --- | --- |
| **BakTune** | **Double-click this one now.** Listen to the example and edit songs here. |
| BakTune Connect | Use this for first-time recording setup, AI connections and updates. |

If you see **Paper Lanterns**, [start listening](#demo).

<a id="security"></a>

## 2. First launch

Open **BakTune**. If macOS cannot verify the developer or check the app for malicious software, close the alert. Confirm the source and file before proceeding. Only if you trust the app, open Apple menu → System Settings → Privacy & Security. Scroll down, check the app name and click **Open Anyway**. Authenticate if prompted and choose **Open**. This saves an exception for that app. **BakTune Connect** may require its own confirmation.

**Stop if macOS reports damage, malware or a risk of harm to your computer.** If the button is absent or an organization blocks installation, leave security protections enabled. See [Apple’s guide to Mac alerts](https://support.apple.com/en-us/102445).

<a id="demo"></a>

## 3. Save your first choice

Open **BakTune**. If you see **Set up BakTune**, close Connect and open the other app in the same folder. Screenshots show Korean controls. Use the language button at the top right to switch languages.

![Home with the large white play button beside Paper Lanterns](../screenshots/01-home.png)

1. Click the large **▶** beside **Paper Lanterns**. If you resume in the second section, open the list at top left and choose **1–2 bars · Snare backbeat**.
2. Turn the volume down and click **▶** below the waveform. Use the repeat button next to it to hear the same passage again.

![Take C is playing with zero approvals so far](../screenshots/07-compare-takes.png)

3. With **A Original**, count the beats in bar one. Listen for the snare on four. Switch to **B** to hear it 26 milliseconds earlier, then **C** to hear it halfway between. You can switch during playback.
4. The picture shows C selected and **0 / 2** approved. To keep C, click **Approve C** at bottom right. To keep the original, select A and approve it instead.
5. Use **›** at the top to hear the kick return. After approving both passages, wait for **Saved on this Mac** and click **‹ Songs**. Check that both choices appear.

You can stop here. Continue to use your own recordings.

<a id="setup"></a>

## 4. Prepare your first song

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

## 5A. Compare one drum hit and export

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

## 5B. Compare one guitar or bass note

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

<a id="manage"></a>

## Update or remove

Check GitHub manually for previews. Optional weekly checks in Connect only look for stable releases and never auto-install. Save and quit the apps and connected clients. Replace both apps together. If you installed the engine, open the new Connect and choose **Update to this version**.

To remove, quit BakTune and connected clients. Run **Disconnect and uninstall** in Connect, then move both apps to the Trash. If you only tried the example, simply remove both apps. Keep your projects and backups separately. Keep settings backups private because they may contain credentials.
