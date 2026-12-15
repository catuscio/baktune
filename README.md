# BakTune

[한국어](README.ko.md) · [MIT License](LICENSE)

BakTune is an AI agent plugin for editing drum, guitar and bass timing. Compare edits in the mix and export approved takes as WAV files.

![Comparing a snare edit with the original recording](screenshots/hero-en.jpg)

## Quick start

Requires an Apple silicon Mac running macOS 13 or later and a local AI client. Standard web chats cannot connect directly.

1. Open [Codex](docs/free-preview.md#chatgpt), [Claude Desktop or Claude Code](docs/free-preview.md#claude) on your Mac.
2. [Download BakTune](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.4/BakTune-preview-arm64.zip), unzip it and open **BakTune.app**. This preview is not notarized by Apple. See the [installation guide](docs/free-preview.md#install) if macOS blocks it.
3. Select your AI client and choose **Example song → Connect example → Continue**.
4. Restart your AI client and ask “Open the BakTune example.”

## How it works

1. [Connect a folder of WAV files](docs/free-preview.md#ai) and tell your AI which passage to check.
2. Loop the passage, compare the original with suggested edits and approve a take.
3. Export the approved takes as separate WAV files.

[Drums](docs/free-preview.md#drums) · [Guitar and bass](docs/free-preview.md#strings) (fixed-tempo 4/4)

## Your music stays yours

BakTune processes audio on your Mac and leaves the original WAV files unchanged. Your AI provider may receive filenames, analysis results and song notes. [Privacy](docs/privacy.md)
