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

For a live proposal, focus the view on its measured source and destination. Open with the overlay and exact fade spans visible. The Hits panel reports the active version’s measured movement, fades, source integrity, phase and decay. Preserve unknowns and distinguish the original from edited takes. Never start playback automatically.

The selected audio has an outlined segment and a persistent listening label. Approval has a check and a version-specific action. The two states can differ. A never changes the comparison target until a different edit is selected. Show long version lists as a horizontally scrollable strip and reveal the selection on a version change or resize. Let a listener scroll away to browse without changing the listening label. Final mode displays one drum waveform and a final label. Suppress approval, variant and swipe controls there.

## Visual system

Use the Astryx Neutral roles from the [workspace design](../../DESIGN.md). The offline subset in `theme.css` maps them to player controls. The desktop host sets `data-theme="light"` or `data-theme="dark"` on the document root before initialization. Standalone files default to dark. The builder inlines this sheet before layout and waveform styles. The player uses native HTML controls with no runtime theme or framework dependency.

| Component | Tokens and states |
| --- | --- |
| Button | Use `data-variant="default"` for Play and Approve, `outline` for secondary actions and `ghost` for toolbar icons. Unmarked buttons use the secondary pair. |
| Toggle group | Use `.segments` with pressed buttons for version and view selection. Keep keyboard focus visible with `--ring`. |
| Slider | Wrap a native range in `.slider`. Call `paintSlider` after setting its value, including changes from the keyboard or stored preferences. |
| Dialog and sheet | Use card colors for help, sidebar colors for navigation and tools, and popover colors for floating hit details. |
| Audio | Reserve `--original`, `--edit` and `--approved` for the recording, comparison and confirmed choice. |

Keep surface and foreground tokens paired. Derive corner sizes from `--radius` and keep audio geometry independent of control sizing. Keep the workspace flat and reserve raised surfaces for drawers. Center transport between progress and decisions when space permits. Use one stable pair for A and every comparison, including alternatives. Standalone pages use amber and blue. The Mac player reads a theme-specific pair from the selected orb and repaints in place. Use dashed original markers, solid edit markers and blend overlapping waveforms in the existing Overlay view. Use additive blending on dark and multiply on light. Overlap describes the displayed pixels at the current zoom. Use the inverse accent for Play. Draw backing lanes in muted steel tones. The canvas reads six-digit hex tokens directly, appending alpha for overlays. Show unchanged hit labels only on selection or in Hits. Use both text and shape for status. Keep body copy at 14 px, button labels at 13 px and supporting data at 12 px. Use tabular numerals and a monospaced playback clock. Use visible focus rings, descriptive names and reduced-motion support.

Show up to three backing lanes by default. A hidden waveform can still be audible. Keep playback selection independent of zoom, lane visibility and approval. Fix the scale across the two drum versions. Scale backing lanes independently for timing review, never for judging their relative volume. The mini-map follows the current comparison. A vertical white line shows transport position.

## Test the rendered page

Use a generated demo and the [browser checks](../../tools/check_player.js). Verify both modes, many versions, a small viewport, keyboard movement, modal focus, a nonzero time origin and a section with no optional stems. Check the actual project read-only before handoff. Confirm the current range, version names, selected WAV, audio routing and loop boundaries. A screenshot alone cannot establish what is playing.


## Repeatable interface review

Apply the [StyleGallery craft review](https://github.com/changeroa/StyleGallery/blob/main/design-engineering/interface-craft.md) and the [baseline-ui checklist](https://github.com/ibelick/skills/tree/main/skills/baseline-ui) to the standalone player. These are review references. Keep the player offline with native controls, CSS and JavaScript.

1. Define a task and a failure before styling. For example, select R, resize to phone width, listen to A and verify that R remains the visual comparison. Approval must stay independent.
2. Run the [browser protocol](../../docs/verification.md#browser-checks) on synthetic audio. Test manual strip scrolling, keyboard input, compact playback, Escape and focus return. Check the loading state and retry path with a missing demo section.
3. Capture desktop, narrow and landscape views with long names and many versions. Compare the same states before and after. Confirm that the header leaves room for the drum lane, and that every lane and action can be reached by scrolling. Check optional mixer rows, browser zoom and safe areas.
4. Use the shared layer and color tokens. Reserve green checks for decisions. Use the original and edit tokens for audio identity. Keep numeric columns stable. Avoid decorative animation. Move playheads with transforms and schedule updates only for playback or a view change. Use native dialogs and range inputs.
5. Report observed behavior, measurements and any untested conditions separately. Record device, viewport, state, expected result, observed failure and retest. Screenshots cannot certify keyboard access, physical touch targets, screen readers or audio routing. Keep private sessions out of published examples.
