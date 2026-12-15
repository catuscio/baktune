# Install the free Mac preview

[한국어](free-preview.ko.md) · [GitHub release](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.1)

**This preview has an ad hoc signature and no Apple Developer ID signature or notarization.** Its signature cannot establish the developer’s identity. If you are unsure whether to trust the app, wait for a notarized build. You need no paid developer account to download it.

## Download and verify

Check Apple menu → About This Mac for an Apple M-series chip. Connect requires macOS 13 or newer. We have not tested every version. This download does not support Intel Macs or Windows.

1. Under Assets on the release page, download **BakTune-preview-arm64.zip**. The Source code links are for developers.
2. We recommend downloading **SHA256SUMS** from the same release. Keep both files in Downloads with their original names. If your browser expanded the archive, retrieve the original ZIP. Open Terminal and paste this line.

   ```sh
   cd ~/Downloads && shasum -a 256 -c SHA256SUMS
   ```

   Look for OK after the filename. Stop on a mismatch. A match confirms the file matches the release checksum. It cannot establish safety.
3. Double-click the ZIP in Finder. Move the BakTune folder containing both apps into Applications.

## First launch

Open **BakTune**. If macOS cannot verify the developer or check the app for malicious software, close the alert. Confirm the source and file before proceeding. Only if you trust the app, open Apple menu → System Settings → Privacy & Security. Scroll down, check the app name and click **Open Anyway**. Authenticate if prompted and choose **Open**. This saves an exception for that app. **BakTune Connect** may require its own confirmation.

**Stop if macOS reports damage, malware or a risk of harm to your computer.** If the button is absent or an organization blocks installation, leave security protections enabled. See [Apple’s guide to Mac alerts](https://support.apple.com/en-us/102445).

## Start listening

- **Try the example.** Open Paper Lanterns in BakTune. Play a loop and switch versions. No AI account or engine setup is required.
- **Use your tracks.** Save and quit BakTune and any AI clients you plan to configure. Open BakTune Connect and select **Set up audio without AI**. Initial setup needs internet access. Reopen BakTune and choose WAVs exported from a common start. Try copies first and export approved takes to a fresh location.
- **Connect AI.** Choose **Connect a recording folder** in Connect, select Codex, Claude Desktop or Claude Code, and pick a folder dedicated to one song. Every configured client shares that folder and its subfolders. Filenames and measurements may reach the AI service. Restart your client and ask “Use BakTune to list my WAVs. Let me confirm the instruments.” **Share example choices** switches all existing connections to example-only mode. See [local setup](local-mcp.md) and [manual web handoff in Korean](web-handoff.ko.md).

Both apps start in Korean if it is the primary system language and otherwise use English. Each remembers its own language override.

## Update or remove

Check GitHub manually for previews. Optional weekly checks in Connect only look for stable releases and never auto-install. Save and quit the apps and connected clients. Replace both apps together. If you installed the engine, open the new Connect and choose **Update to this version**.

To remove, quit BakTune and connected clients. Run **Disconnect and uninstall** in Connect, then move both apps to the Trash. If you only tried the example, simply remove both apps. Manage your projects and backups separately.
