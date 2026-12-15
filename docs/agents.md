# Which AI should I open?

[한국어](agents.ko.md) · [BakTune Preview 3](../README.md)

**First, open the AI you want to use on your Mac and sign in.** Use the same account you normally use. BakTune is free. Your AI provider sets its own limits and may require a plan or administrator approval for tools.

## I use ChatGPT

- **In a browser or on a phone** · You can ask for installation help here. Preview 3 has no public web plugin to open recordings. Switch to the Mac that has your WAVs.
- **In the Mac app** · Check whether you have local Codex tools under **Settings → MCP servers**. If so, try **ChatGPT (Codex)** in BakTune. [OpenAI describes a shared local configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli). This is an unverified path in Preview 3. If the option is missing, use an available Codex client or Claude Desktop.
- **Already using Codex** · Choose **ChatGPT (Codex)**. In a local terminal session, restart Codex and check `/mcp` for `baktune`. A cloud task cannot open your local player.

## I use Claude

- **In a browser or on a phone** · [Get Claude for Mac](https://claude.ai/download), open it and sign in. Choose **Claude Desktop** in BakTune. [Claude distinguishes web and local connectors](https://support.claude.com/en/articles/11725091-when-to-use-desktop-and-web-connectors).
- **In the Mac app** · Choose **Claude Desktop**. After restarting, start a new local conversation that has access to the BakTune tools. Access depends on your mode and workspace.
- **Already using Claude Code in Terminal** · Choose **Claude Code**. Start a fresh local session and check `/mcp` for `baktune`.

## Try a song without sharing any files of your own

1. Quit your AI app with **⌘Q**. [Install BakTune](free-preview.md). If you already installed it, open **Applications → BakTune → BakTune**.
2. Check your app on the left. Choose **Example song → Connect example → Continue**. This switches all connected clients to the example.
3. Reopen your AI app and ask **“Open the BakTune example and check my choices after I listen.”**
4. The **Paper Lanterns** waveform opens directly on your Mac. [Play the example](free-preview.md#demo) and compare A, B and C. Only you can approve a take.
5. Ready for your song? [Prepare WAVs](free-preview.md#setup), then [connect one song folder](free-preview.md#ai).

## Nothing opened?

**Settings saved** means BakTune wrote the configuration. **Player connection verified** means a connected assistant opened the player for this installation. Quit and reopen the selected client and start a fresh local conversation. Check that your workspace permits local tools. If the agent can’t see BakTune, return to setup and check which app you selected. If the agent sees the wrong tracks, stop and reconnect the correct song folder. Keep the recordings on your Mac. You never need to paste configuration files, tokens or audio into chat.

[Installation warning](free-preview.md#security) · [Update or disconnect](free-preview.md#manage) · [What we tested](verification.md)
