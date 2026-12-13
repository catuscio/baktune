# Phase, polarity and Logic Pro

The Python tools work on exported audio. They do not control the DAW. Use the current session's authorized tools for any DAW interaction. Check transport, active project, selected regions and available commands. Avoid focus changes while the user is working, and never edit during recording.

## Preserve the recording

- Polarity inversion reverses sign. Arrival delays produce frequency-dependent phase differences. Spaced overheads can carry intentional stereo timing cues.[^overheads] Keep those relationships when moving the kit.
- Check for existing inversions on regions, inputs, buses and plug-ins. Treat undocumented recording-chain polarity as unknown. Compare the current setup with only the bottom snare reversed, at equal monitoring gain, through close mics, overheads, full drums and band. Listen for body, wire, center and kick bleed before making a choice.
- Compare kick low end, snare center and tom decay with overheads. Distinguish existing cancellation from newly introduced changes.

## Work on a copy

1. Confirm a recoverable project copy with the latest mix, routing and automation. File-level operations need independent media. A project alternative can still reference shared files.
2. Verify matching region boundaries across every simultaneously recorded drum track. In Logic, group editing and Quantize-Locked keep the kit together. Check the actual group settings before the first move.[^apple]
3. Pick one kick and one snare as timing references when appropriate. Check tom-led passages separately. Disable Q-Reference and group processing while correcting reference transients, then restore them before moving hits. Check for missed hits, duplicates and spill.
4. Try Slicing across the group with stable anchors before and after the passage. Test one short change, inspect all channels and adjust strength or range to the groove. Compare manual grouped splits and crossfades for large moves and fills. Keep handles before attacks and after decays.
5. Stop and undo a partial group move. Check relative delays, stereo image, flams, clicks, gaps, repeats, tails and mono bass. Compare drums, bass, guitars and the whole band in turn. Save and verify media links. Avoid applying Flex again to an offline edit.

## Actual mix check

Bounce the current mix over identical boundaries including the final tail. Include vocal, bus, spatial, master and automation processing. Check file identity, rate, length and peak. Compare level-matched stereo and mono before and after. Listen for lost guitars or cymbals, shifting snare center and thin kick or bass. Recheck after routing changes. Label a reconstructed mix or browser fold-down explicitly and leave the DAW check pending until performed.

[^apple]: Apple, [Record, edit, and time correct multitrack drums in Logic Pro for Mac](https://support.apple.com/en-mz/102087).
[^overheads]: Hugh Robjohns, [What time delay between stereo overhead mics is acceptable?](https://www.soundonsound.com/sound-advice/q-what-time-delay-between-stereo-overhead-mics-acceptable), Sound On Sound.
