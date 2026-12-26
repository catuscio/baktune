# BakTune controls and shortcuts

[한국어](controls.ko.md) · [Mac setup](https://github.com/catuscio/baktune/blob/main/docs/free-preview.md)

Available controls depend on your installed Mac app. Your assistant can read these instructions without seeing your screen.

<a id="start"></a>
## Start and settings

- Open BakTune on the Mac with the recordings. Choose ChatGPT or Claude. Download the app if needed. Review and send the suggested message. If the chat is empty, copy and send the request. To practice, ask for the BakTune example song.
- Open the top-right orb to switch between Light mode and Dark mode, change between 한국어 and English or open **Shortcuts**. On the start screen use **Orb color** to pick Jebikkot, Bombit, Noeul, Yuja or Bada. The first launch uses **Yuja**. This Mac remembers your choice.
- In feedback-enabled builds choose **Send feedback** in orb settings, or explicitly ask your assistant for a draft. Review the text and optional category and reply email. Confirm on your Mac to send to the developers. Entries expire after 90 days. Cancel to discard. Local test builds save only on this Mac.
- The running Dock icon shows the selected orb on a white background. The top-left symbol stays black in Light mode and white in Dark mode. Other BakTune windows refresh when focused. Finder and the pinned Dock icon after quitting use Yuja. The orb has an idle speed and a working or loading speed. Reduce Motion in macOS stops the animation. The microphone does not drive it.
- The GitHub mark at the bottom of the start screen opens the BakTune repository in your default browser. The link contains no song information.
- The start window follows recent activity through **Find tempo → Recordings → Tracks & tempo → Timing → Compare**. Go back to start and choose **View session progress** to return. The conversation itself stays in chat.
- Settings also manages terminal connections, installation, updates and removal. Cancel when offered. Use the BakTune menu to check for updates or enable weekly checks. Uninstalling turns off optional models and keeps their files. To free the space, remove them under **Optional analysis packs** before uninstalling.
- In the development build, **BakTune home → Settings → Check for updates** from the player looks for a new app version. After installation, BakTune looks for the saved project by path in recent sessions. If missing, open it manually. **Refresh AI connections** on the start screen keeps the installed app version. Enabling a pack affects the next analysis.
- From Preview 10, save your work, close the player and AI apps, then choose **BakTune → Check for Updates**. Confirm **Download and install** for a signed newer preview. Use a writable Applications folder. Preview 9 and earlier require a manual upgrade. macOS may still ask you to approve the app.
- From Preview 11, local engine setup works offline. Reopening the same app brings the current session forward. Quit the player to return to setup. If a saved project is damaged, review the recovery prompt. Recovery requires a verifiable saved copy and keeps the damaged file.
- Give the assistant your goal and what you know. For example, “These are drums at 72 BPM. Check timing and suggest where to listen.” Respond to folder or setup prompts in the app. Some clients require another chat message after saving, such as “I saved it. Please continue.”

- From Preview 9 on a paired Mac, choose **Resume latest** to reopen your last project. **Open project** shows recent sessions. Choose **Open recording or project** for a saved .baktune folder. For **Import archived drums**, select the original WAV folder, check tempo and downbeat, then select group.json. The new comparisons start without approvals.

<a id="packs"></a>
## Optional analysis packs

1. From the player, open BakTune home. In builds with **Download packs** on the start screen, this button opens the list only. You can also open **Settings → Optional analysis packs**. No recording, project sharing or extra permission is needed to ask for help or check pack status.
2. Install **ONNX Runtime** and the model you want. For each file, choose **Download** where offered or **Import** a matching file you already have. Runtime has no separate switch. A fresh installation uses built-in analysis. Installing files leaves activation up to you.
3. Choose **Enable** for Beat This! Small or Full. Where available, **Enable ensemble** requires both files and replaces the single beat model. Only one beat mode can be selected. For Basic Pitch, **Enable guitar** and **Enable bass** are independent.
4. Experimental **Drum Bleed** only supports **Import** of the matching `drum-bleed-1.onnx` or `Drum-Bleed-1.zip`, then **Enable**. It needs one mono close mic each for kick, snare and hi-hat. It can hide real soft hits from the overview. Details and edit protection remain available.

Ask what is installed or enabled to request a local status check in supported versions. Availability means this Mac is supported and the required files passed verification. An enabled mode can still be unavailable. Check **Analysis** for evidence from a particular run. If a model fails, built-in analysis continues. Check the files and enable the mode again after repair. The assistant can explain the list and cannot change these settings.

<a id="project"></a>
## Recordings and saving a project

- Choose one song's WAV folder in the Mac picker opened by your assistant. A clear tempo estimate fills an editable value. Choose between alternatives such as 72 and 144 or supply the BPM if needed. Cancelling keeps the previous connection.
- Check the suggested setup in the player or choose drums, guitar or bass. Assign roles, the first track to analyze, linked microphones or DI and amp, backing and excluded files. Confirm one simultaneous performance with a common start. Use separate projects for separately played doubles.
- Choose the beat grid or another track as your reference. Adjust BPM, meter, tempo changes, bar one and playing style as needed. Choose **Save and analyze** and select the destination. When you save or open a ready project matching the connected recordings folder, BakTune automatically makes its summary available to the connected assistant. Saved decisions and version changes refresh it.
- Each song goes into a **.baktune** project folder. The default links to the original WAVs. You can opt to include copies. Back up the whole folder together with any linked recordings.
- From **Sessions**, open a recent or existing project. Drop a folder where supported. Relink moved recordings to matching files. The app also provides import for earlier drum work and recovery of earlier guitar and bass comparisons.
- Use **Storage** to inspect sizes, change the cache location for future analysis or reset it. Clearing the cache can affect other songs. Recordings and approvals are retained.

<a id="analysis"></a>
## Analysis and proposals

- For model setup, go to BakTune home and open **Settings → Optional analysis packs**. If a model fails, **Analysis** names it and built-in analysis continues.
- In **Analysis**, inspect measurements, show **More candidates** or reanalyze. Choose a candidate to fill in **Compare** with the range and detected attack position. Changing the target bar or beat switches to the grid.
- In development builds, expand **Measurements** on a new candidate to see the detection cue, estimated onset uncertainty, repeated timing and whether a move needs previewing. A pattern needs support from at least three other bars at the same beat and subdivision. A difference can be intentional. The uncertainty is an estimate in milliseconds. A held proposal leaves the recording in place.
- Positive offsets are late and negative offsets are early. If bar one is uncertain, compare similar attacks or use a reference track. Distinguish the bars the assistant inspected from the full range measured.
- The player automatically prepares the latest valid proposal when idle. It preserves drafts and waits during active edits or playback. Pause or let playback finish to let a pending proposal open. Playback, approval and export remain manual.
- Ask the assistant to inspect a passage to highlight it without starting playback.
- Confirm or forget proposed song notes yourself. **Stop sharing** and disconnecting the recordings are separate actions.

<a id="compare"></a>
## Comparison drafts and recovery

- In **Compare → New comparison**, enter the first and last bars, target bar, beat and move in ms. Negative moves advance and positive moves delay. Use **+ Add range** and remove to manage up to 100 non-overlapping passages of up to 20 seconds each.
- Numbers committed with Enter or by leaving the field, range changes and selected analysis candidates autosave inside the same **.baktune** project. You can also use **File → Save Comparison Draft** or ⌘S. Saving leaves sharing, approval and export untouched.
- Watch for **Saving draft…** then **Draft saved**. Reopening shows **Draft restored**. **Discard draft** clears the draft only. On failure choose **Retry save**. If another window changed it, check both before reopening the project. A forced quit can recover up to the last successful save.
- Successfully preparing a comparison clears the matching draft. Failure, cancellation and other proposals preserve it. Choose an existing version, **Resume**, or open a section to listen.

<a id="player"></a>
## Playback and waveforms

- Use **Sections** or the arrows to navigate. Restart the section, play, pause or toggle **Loop**. Check the files and choose **Retry** if audio cannot load.
- Select a version letter to switch at the same position. A standard comparison offers the original (A), the requested move (B) and half the move (C). Read the labels for examples or earlier reviews. Choosing what to hear and approving it are separate.
- Select **Overlay** again to return to **Separate**. In **Swipe**, drag the boundary left or right. Choose Swipe again to return to the previous view. A is the original. The comparison uses the chosen version letter. The waveform colors follow the selected orb palette. Yuja uses orange for the original and teal for the comparison. Dashed lines mark original hit positions and solid lines mark edited ones. In **Overlay**, the two colors blend where the waveforms overlap at the current zoom. Colors have no effect on playback or the exported WAVs.
- Click the waveform to seek. Drag in the full view to zoom to a range. Drag when zoomed or scroll horizontally to pan. Use vertical scrolling, double-click, the zoom buttons or slider to change scale. Choose **Fit** to reset. Click the overview or drag its range or edges to move or resize the view. Zooming keeps your loop.
- In **Hits**, select markers, navigate edits, zoom to a hit or show fades. Depending on the material, inspect edit points, timing offsets or microphone intervals and listen from the lead-in. Guitar and bass may include playing style, detected starts, candidates, pitch and releases.
- **Details** shows explanations, listening cues and records. It also offers Help in compact layouts.
- In the top-right orb menu, press the **color dot** repeatedly to cycle through Yuja → Bada → Jebikkot → Bombit → Noeul. The menu stays open. Switch language and appearance even during playback. Earlier AI prose and user labels may keep their original language.

<a id="mixer"></a>
## Mixer and metronome

- In **Mixer**, turn on **Metronome** and set **Metronome volume** between −48 and +12 dB. Start low when boosting above 0 dB.
- Depending on the tracks, toggle backing and vocals or isolate the performance. Vocal volume ranges from −12 to +6 dB. Choose **Mono** to sum channels or select **Visible waveforms**.
- Supported drum comparisons can isolate overheads or toms or flip snare bottom polarity. Return to the full kit afterwards. Isolation may restrict controls or approval.
- These monitoring choices stay local. They leave source and exported WAVs unchanged.

<a id="export"></a>
## Approval and export

- **Approve** saves the chosen version for the section. You can pick the original. Use **Undo** on the approved version or recall it to listen. **Revisit** is an independent review flag. Decisions autosave. Resolve any save warning before leaving.
- **Details → Decision history** shows your record. Where available, **Export decisions** downloads the choices. Earlier external guitar and bass reviews have their own import and export path.
- In **Export**, review outstanding sections and revisit flags. Complete the required approvals and check the files, choices and estimated space. **Export in project** or **Choose folder** creates and verifies WAVs and a ZIP. Use **Show folder** and **Listen to final** to check the result. Final playback is read-only.
- Request cancellation where available during analysis, preparation or export. The assistant can propose sections. Approval, undo, revisit and final export belong to the musician.

<a id="sharing"></a>
## What the assistant can read and how to stop sharing

- Your assistant requests a tool over the local MCP connection and receives a result. It has no live feed of your screen or clicks. UI help can use the connection's guide alone. Some chat apps need another message before retrieving an update.
- **Choosing a recordings folder** grants the assistant access through the recording tools. The first page includes up to 32 relative WAV names including subfolders, IDs, format, rate, length, channels, role hints and tempo candidates. It can page through more tracks and request song or passage measurements without opening a project.
- When you save or open a ready project matching the connected recordings folder, BakTune automatically makes its summary available to the connected assistant. Saved decisions and version changes refresh it. The snapshot can include song name and revision, instrument and style, track names, roles and grouping, reference, tempo, bar one, language, measurement summaries and candidates, optional model names and statuses, saved section approvals and revisit flags, and completion state.
- BakTune checks the project and files locally and stores the snapshot. On a `current_project` request it returns this data, any matching live job identifiers and song notes. The app can then show that the assistant checked it. Within this share the assistant can highlight a passage, propose changes or notes, or request cancellation of a matching job. The app checks for changes and displays them.
- Only the open matching project links. The local snapshot does not upload WAVs or initiate a network transfer. During an active share, **Confirm** and **Forget** for song notes appear on the next read. The example song has its own `demo_decisions` tool for saved decisions and revisit flags.
- A/B audition, playhead, looping, zoom, mixer, metronome, orb color, theme and unfinished comparison drafts stay local. WAVs stay on the Mac by default. Filenames, measurements, notes and conversation can reach your AI provider. Keep temporary listening links private because they can provide access to audio. Other tools have separate file permissions.
- **Proposals → Stop sharing** stops the link for the current open project. Reopening links it again while the folder remains connected. To revoke recordings access too, ask your assistant to disconnect BakTune recordings with `choose_recordings(source="disconnect")`. Switching to a new folder or the example also ends the previous connection. Switching chats alone can reuse a connection. Revocation cannot erase information already in a conversation.

<a id="shortcuts"></a>
## Keyboard shortcuts

- **⌘S** or **Ctrl+S** — save an editable project comparison draft, committing the current numeric field first. The Mac player also offers **File → Save Comparison Draft**.
- **Space** — play or pause. A keyboard-focused button receives Space instead.
- **← / →** — previous or next section when there are multiple sections. The first and last sections wrap around.
- **Shift + ← / →** — find the previous or next moved edit. Some views such as isolated microphone pairs restrict this.
- **Available A–Z version keys** — audition that version. Use the same physical keys with a Korean keyboard layout. Final playback does not switch versions.
- **V** — toggle vocals when present outside microphone isolation. An available V version takes precedence.
- **?** — open keyboard shortcuts. You can also choose **Shortcuts** in the top-right orb on the start screen or in the player. Expand **Editing & tabs** for the remaining keys. **Esc** — dismiss open help, lists, panels, menus or dialogs.
- In **Swipe**, Tab to the boundary. **← / →** moves it by one percentage point, **Shift + ← / →** by ten. **Home / End** move to the edges.
- **Tab / Shift+Tab** — focus the next or previous control. **Enter / Space** activates a button. Within horizontal tabs use **← / →, Home / End** then activate. Step numeric inputs with **↑ / ↓** and commit with **Enter** or by leaving the field.
- Input fields, text composition and modal dialogs restrict playback shortcuts. Use the buttons for looping, mixer, approvals and export. These actions have no dedicated shortcut.
- Standard Mac player menu keys include **⌘W** close, **⌘Q** quit, **⌘M** minimize, **⌘H** hide, **⌥⌘H** hide others and **⌃⌘F** toggle full screen. In text fields use **⌘A/X/C/V** for select all, cut, copy and paste, and **⌘Z / ⇧⌘Z** to undo or redo text edits. Undo approval in the player. Setup can block quitting while a connection task is running.
