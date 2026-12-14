# Player design

The player should answer three questions at a glance. Where am I in the song? Which audio is playing? Which version did I approve?

## Layout

| Area | Keep visible | Show on demand |
| --- | --- | --- |
| Header | Left section button, range, title, approval, previous and next | Section list from the left |
| Monitor strip | Song time, playing bar and beat, active version | Mixer, Hits and Details on the right |
| Transport | Center restart, play and repeat below the overview | Extra play button in the tools drawer |
| Timeline | Waveforms, zoom, visible range and overview | Individual offsets, fade spans and optional loops |
| Decision row | Progress, revisit, approval or undo | Full decision history and JSON export |

Pin the header and monitor strip together. Keep a single draggable comparison boundary on the waveform. Keep the review range fixed while the clock follows contextual bars. Keep trigger and panel on the same side. At desktop widths, dock tools to the right without covering the waveform. On narrow screens show a modal drawer with section context and playback. Esc and backdrop clicks close it. Restore focus to the trigger.

The selected audio has a filled button. Approval has a check and a version-specific action. The two states can differ. A never changes the comparison target until a different edit is selected. Show long version lists as a horizontally scrollable strip and bring the current selection into view. Final mode displays one drum waveform and a final label. Suppress approval, variant and swipe controls there.

## Visual system

Use the CSS tokens in `studio.css`. Keep the workspace flat and reserve raised surfaces for drawers. Center transport between progress and decisions when space permits. Use amber for A and blue for every comparison, including alternatives. Keep the play button white. Draw backing lanes in muted steel tones. The canvas reads six-digit hex tokens directly, appending alpha for overlays. Show unchanged hit labels only on selection or in Hits. Use both text and shape for status. Keep body copy at 14 px, button labels at 13 px and supporting data at 12 px. Use tabular numerals and a monospaced playback clock. Use visible focus rings, descriptive names and reduced-motion support.

Show up to three backing lanes by default. A hidden waveform can still be audible. Keep playback selection independent of zoom, lane visibility and approval. Fix the scale across the two drum versions. Scale backing lanes independently for timing review, never for judging their relative volume. The mini-map follows the current comparison. A vertical white line shows transport position.

## Test the rendered page

Use a generated demo and the [browser checks](../../tools/check_player.js). Verify both modes, many versions, a small viewport, keyboard movement, modal focus, a nonzero time origin and a section with no optional stems. Check the actual project read-only before handoff. Confirm the current range, version names, selected WAV, audio routing and loop boundaries. A screenshot alone cannot establish what is playing.
