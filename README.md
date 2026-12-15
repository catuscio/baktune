<div align="center">

<img src="assets/brand/app-light.png" width="96" height="96" alt="BakTune">

# BakTune

**Fine-tune drums, guitar and bass with AI. Hear every edit in the mix.**

[![Preview 1](https://img.shields.io/badge/preview-0.1.0-blue?style=flat-square)](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.1)
![Apple silicon](https://img.shields.io/badge/macOS-Apple%20silicon-22262B?style=flat-square&logo=apple)
[![MCP](https://img.shields.io/badge/AI-MCP-52659B?style=flat-square)](docs/local-mcp.md)

[**Download for Mac**](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.1) · [**Installation guide**](docs/free-preview.md) · [Screenshots](screenshots/README.md) · [한국어](README.ko.md)

Free preview · Not notarized by Apple.

[![BakTune comparing the original snare with a 13 ms shift in take C](screenshots/hero-en.jpg)](docs/free-preview.md#demo)

</div>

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

Guitar and bass editing is experimental and supports fixed-tempo 4/4 songs.

## Your recordings and AI

Original WAVs stay on your Mac. BakTune writes edits to separate files. Connecting [Codex, Claude Desktop or Claude Code](docs/free-preview.md#ai) can share filenames and analysis results with the service. For web chat, review and copy the timing measurements yourself.

## Documentation

[Player controls](assets/player/STUDIO.md) · [Local MCP](docs/local-mcp.md) · [Developer guide](docs/developer.md) · [TLA+ models](formal/README.md)

In Korean · [Tempo maps](docs/timing-map.ko.md) · [Import earlier edits](docs/legacy-import.ko.md) · [Compatibility](docs/compatibility.ko.md) · [Benchmarks](docs/performance.ko.md)
