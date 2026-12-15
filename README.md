<div align="center">

<img src="assets/brand/app-light.png" width="96" height="96" alt="BakTune">

# BakTune

**An AI agent plugin for drums, guitar and bass. Hear timing edits in the mix.**

[![Preview 3](https://img.shields.io/badge/preview-0.1.0%20p3-blue?style=flat-square)](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.3)
![Apple silicon](https://img.shields.io/badge/macOS-Apple%20silicon-22262B?style=flat-square&logo=apple)
[![MCP](https://img.shields.io/badge/AI-MCP-52659B?style=flat-square)](docs/local-mcp.md)

[**Download for Mac**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.3/BakTune-preview-arm64.zip) · [**Installation guide**](docs/free-preview.md) · [Screenshots](screenshots/README.md) · [한국어](README.ko.md)

Requires a compatible Mac client · Free preview · Not notarized by Apple.

[![BakTune comparing the original snare with a 13 ms shift in take C](screenshots/hero-en.jpg)](docs/free-preview.md#demo)

</div>

## Starting from an AI chat?

> Help me try BakTune. Which AI should I open on my Mac? Check the connection using the example song first.

[Start with ChatGPT](docs/agents.md#i-use-chatgpt) · [Start with Claude](docs/agents.md#i-use-claude)

In a web chat? Ask for setup help here, then switch to an Apple silicon Mac with macOS 13 or later. Preview 3 connects locally to Codex, Claude Desktop or Claude Code. No public web connector is available.

## What does 13 ms sound like?

Listen to the snare on beat four of the first bar in **Paper Lanterns**. All four drum mics move together while guitar and bass stay put.

| A · Original | B · Aligned | C · Relaxed |
| :--- | :--- | :--- |
| 26 ms late | On the beat | 13 ms late |

Loop the phrase and switch takes without losing your place. If the original feels best, approve A.

## Work with the band

| Instrument | Ask your assistant | In BakTune |
| --- | --- | --- |
| [Drums](docs/free-preview.md#drums) | “Lock the first kick of the chorus to the rhythm guitar.” | Move the mics together and export a verified ZIP of individual WAVs. |
| [Guitar](docs/free-preview.md#strings) | “These are separate doubles. Keep the bends intact.” | Compare one note or a phrase in each performance. |
| [Bass](docs/free-preview.md#strings) | “Check the unison hits with the kick. Keep the pickups.” | Compare against a reference and export the approved performance. |

Compare, approve and export guitar and bass as PCM24 or float32 WAVs in fixed-tempo 4/4. Verify [detected notes](docs/strings-evaluation.md) by ear.

## Your recordings and AI

Original WAVs stay on your Mac. BakTune writes edits to separate files. Connecting [Codex, Claude Desktop or Claude Code](docs/free-preview.md#ai) can share filenames and analysis results with the service. [Privacy](docs/privacy.md)

## Documentation

[Player](assets/player/STUDIO.md) · [Local MCP](docs/local-mcp.md) · [Development](docs/developer.md) · [Verification](docs/verification.md) · [TLA+](formal/README.md) · [Advanced audio guide in Korean](docs/advanced.ko.md)
