# Browser checks

Use generated audio in a fresh browser tab. The test changes local decisions in a synthetic session and restores the old key in a finally block. It routes Web Audio through a silent gain node and closes the context at the end. Reload the tab after running it. Never run it on a musician's review.

```sh
uv run --locked scripts/demo.py ../qa-standard
uv run --locked scripts/demo.py ../qa-many --many
uv run --locked scripts/demo.py ../qa-final --mode final --locale ko
uv run --locked assets/player/serve_studio.py ../qa-standard/studio --port 18831
```

Run the server separately for the other two studios on ports 18832 and 18833. Use a browser runner with a Playwright-compatible page. Load [check_player.js](check_player.js) into the runner's JavaScript scope. Pass the page object to `checkPlayer`. The helper needs real pointer activation and an active tab for audio and animation frames.

```js
await page.setViewportSize({ width: 390, height: 680 })
await page.goto("http://127.0.0.1:18831/index.html?1")
console.log(await checkPlayer(page))
```

Check standard mode at 1440 and 768 px, many variants at 320 px and final mode at 390 and 1200 px. Inspect the screenshots for clipped labels, covered controls and waveform readability. Try keyboard navigation between sections, then verify that a canceled approval stays canceled after reload. Replace a preview in a throwaway build and check the stale-decision warning.

On the actual project, check the number of sections, current title, range and playing time, drawer alignment, version availability and the controls for the supplied tracks. Compare the preview PCM with the current dry mix separately. Keep actual user decisions intact.

## Regression checks

Run `make check` from the repository root to include the static CSS and playback checks. Run `checkPlayer(page)` separately in each fresh demo tab. Use another fresh tab on section 1 of the many-version demo for the resize and keyboard checks.

```js
console.log(await checkResponsive(page))
```

This test switches versions, resizes the viewport, scrolls the strip, then opens and dismisses nested dialogs. It leaves decisions unchanged. For the retry check, use a disposable server with only the demo index. Load it without section data, restore the numbered demo folder and press Retry. Apply the [review checklist](../assets/player/DESIGN.md#repeatable-interface-review) to screenshots and manual checks.
