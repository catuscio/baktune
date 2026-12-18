// Run in a fresh browser tab on section 1 of a synthetic demo only.
// The caller supplies a Playwright-compatible page. Reload after the test.
async function checkPlayer(page) {
  await page.locator("main:not([hidden])").waitFor({ timeout: 10000 });
  if (!(await page.evaluate(() => project.synthetic === true))) throw Error("Use a demo");
  // A real pointer gesture grants Web Audio activation in a fresh tab.
  await page.locator("#menu").click();
  await page.locator("#sections button").click();
  return page.evaluate(async () => {
    if (!project.synthetic || n !== 1 || !location.hostname.match(/^(localhost|127\.0\.0\.1)$/))
      throw Error("Use the synthetic demo on localhost");
    const test = (ok, label) => {
      if (!ok) throw Error(label);
    };
    const frame = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    const click = async (s) => {
      const el = document.querySelector(s);
      test(el && !el.disabled, s);
      el.click();
      await frame();
    };
    const box = (s) => document.querySelector(s).getBoundingClientRect();
    const key = reviewKey(n),
      saved = localStorage.getItem(key);
    const metroKey = storage + ":metronome";
    const savedClick = localStorage.getItem(metroKey);
    const sources = info.tracks.length + 1;
    const Native = window.AudioContext,
      starts = [],
      gains = [];
    let context;
    // Send every source through a silent output without changing system volume.
    window.AudioContext = class extends Native {
      constructor() {
        super();
        context = this;
        this.sink = super.createGain();
        this.sink.gain.value = 0;
        this.sink.connect(super.destination);
      }
      get destination() {
        return this.sink;
      }
      createBufferSource() {
        const s = super.createBufferSource(),
          connect = s.connect.bind(s),
          start = s.start.bind(s);
        // Observe each source's own gain, independent of the mono and stereo buses.
        s.connect = (node, ...ports) => {
          gains.push(node);
          return connect(node, ...ports);
        };
        s.start = (...args) => {
          starts.push(args);
          start(...args);
        };
        return s;
      }
    };
    try {
      test(document.documentElement.scrollWidth <= innerWidth, "horizontal overflow");
      test(box("#menu").left < box("#bars").left, "menu alignment");
      const arrow = document.querySelector("#reset polygon");
      test(arrow?.isPointInFill(new DOMPoint(15, 12)) && !arrow.isPointInFill(new DOMPoint(10, 6)), "restart arrow");
      test(box("#play").top > box("#mini").bottom, "play below overview");
      test(Math.abs(box("#play").left + box("#play").width / 2 - box("#plot").left - box("#plot").width / 2) < 2, "centered transport");
      for (const token of ["original", "edit", "lane1", "lane2", "lane3", "muted-foreground"]) {
        const value = getComputedStyle(document.documentElement).getPropertyValue("--" + token);
        test(/^#[0-9a-f]{6}$/i.test(value.trim()), "canvas color " + token);
      }
      if (project.mode === "review" && box("main").width >= 840) {
        test(box("#progress").right < box("#reset").left, "progress left of playback");
        test(box("#loop").right < box("#done").left, "approval right of playback");
      }
      await click("#menu");
      test(box("#sections").left === 0 && document.querySelector("nav .on"), "left drawer");
      document.querySelector("#sections").close();
      await frame();
      test(document.activeElement.id === "menu", "focus return");
      await click('[data-panel="mixer"]');
      test(box("#drawer").right >= innerWidth * 0.85, "tools on right");
      const volume = document.querySelector("#clickVolume");
      volume.value = "6";
      volume.dispatchEvent(new Event("input"));
      test(document.querySelector("#clickRead").textContent === "+6 dB", "metronome boost");
      volume.value = "-12";
      volume.dispatchEvent(new Event("input"));
      test(document.querySelector("#clickRead").textContent === "-12 dB", "metronome level");
      await click("#mono");
      await click("#closePanel");
      await click("#plus");
      test(parseFloat(document.querySelector("#factor").textContent) > 1, "zoom");
      await click("#resetView");
      await click("#windowLoop");
      window.scrollTo(0, document.body.scrollHeight);
      await frame();
      test(box("#topbar").top === 0 && box("#bars").bottom <= innerHeight, "sticky context");
      window.scrollTo(0, 0);
      if (project.mode === "review") {
        await click("#C");
        await click('[data-panel="inspector"]');
        test(
          document.querySelector("#hit").textContent.includes("+13 ms"),
          "variant-specific hit timing",
        );
        await click("#closePanel");
        await click("#A");
        test(document.querySelector("#audition").innerText.endsWith("A"), "audition A");
        test(document.querySelector("#legend").textContent.includes("A ↔ C"), "keep comparison");
        const view = (id) => {
          const buttons = [...document.querySelectorAll(".viewModes button")];
          test(buttons.length === 3 && buttons.every(b =>
            b.getAttribute("aria-pressed") === String(b.id === id) &&
            b.classList.contains("on") === (b.id === id) &&
            b.getAttribute("aria-label") && box("#" + b.id).width > 0), "waveform view " + id);
        };
        view("stack");
        await click("#stack");
        view("separate");
        await click("#stack");
        view("stack");
        await click("#separate");
        view("separate");
        await click("#wipe");
        view("wipe");
        test(!document.querySelector("#slide") && !document.querySelector("#blade").hidden, "single swipe control");
        document.querySelector("#blade").dispatchEvent(new KeyboardEvent("keydown", {key: "ArrowLeft", bubbles: true}));
        test(document.querySelector("#blade").getAttribute("aria-valuenow") === "49", "keyboard swipe");
        await click("#wipe");
        view("separate");
        await click("#stack");
        view("stack");
        test(document.querySelector("#blade").hidden, "overlay restored");
        const last = document.querySelector("#ab").lastElementChild;
        await click("#" + last.id);
        test(box("#" + last.id).right <= box("#ab").right + 1, "selected version visible");
        await click("#A");
        if (document.querySelector("#done").getAttribute("aria-pressed") === "true")
          await click("#done");
        await click("#done");
        test(snapshot().saved[1].sha256 === project.hashes[1].A, "hashed approval");
        await click("#B");
        test(snapshot().saved[1].approved === "A", "audition independent of approval");
        await click("#done");
        test(snapshot().saved[1].history.at(-1).before === "A", "history");
        await click("#done");
        test(snapshot().saved[1].approved === null, "approval undo");
        await click("#flag");
        test(snapshot().saved[1].flag, "flag");
        await click("#A");
      } else {
        test(!box("#review").width && !box("#ab").width && !box(".viewModes").width, "final view");
        test(localStorage.getItem(key) === saved, "read-only final");
      }
      await click("#play");
      await new Promise((r) => setTimeout(r, 150));
      test(Math.abs(gains.at(-1).gain.value - 10 ** (-12 / 20)) < 0.001, "metronome gain");
      await click('[data-panel="mixer"]');
      volume.value = "6";
      volume.dispatchEvent(new Event("input"));
      await new Promise((r) => setTimeout(r, 100));
      test(Math.abs(gains.at(-1).gain.value - 10 ** (6 / 20)) < 0.001, "boosted metronome gain");
      await click("#clickToggle");
      await click("#closePanel");
      await new Promise((r) => setTimeout(r, 100));
      test(gains.at(-1).gain.value < 0.001, "muted metronome");
      test(context.state === "running", "Web Audio requires a browser gesture");
      test(
        starts.length === sources && new Set(starts.map((a) => a.join())).size === 1,
        "synchronized starts",
      );
      if (project.mode === "review") {
        const level = key => gains[info.tracks.findIndex(t => t.key === key)].gain.value;
        test(level("A") > 0.99 && level("B") < 0.01, "A routing");
        await click("#B");
        await new Promise((r) => setTimeout(r, 120));
        test(
          level("A") < 0.01 &&
            level("B") > 0.99 &&
            starts.length === sources,
          "B routing without restart",
        );
      }
      await click("#play");
      const clock = document.querySelector("#time");
      const paused = clock.textContent;
      await frame();
      test(clock.textContent === paused, "paused clock");
      test(document.querySelector("#needle").style.transform.includes("translateX"), "playhead");
      await click("#reset");
      test(clock.textContent !== paused, "paused seek");
      return {
        width: innerWidth,
        mode: project.mode,
        layers: starts.length,
        versions: document.querySelectorAll("#ab button").length,
        ok: true,
      };
    } finally {
      if (context) await context.close();
      window.AudioContext = Native;
      if (savedClick == null) localStorage.removeItem(metroKey);
      else localStorage.setItem(metroKey, savedClick);
      if (project.mode === "review") {
        if (saved == null) localStorage.removeItem(key);
        else localStorage.setItem(key, saved);
      }
    }
  });
}

// Use a fresh many-version demo. Only change the selection, never the saved decision.
async function checkResponsive(page) {
  await page.locator("main:not([hidden])").waitFor();
  if (!(await page.evaluate(() => project.synthetic && !!document.querySelector("#R"))))
    throw Error("Use the many-version demo");
  const initial = page.viewportSize();
  const sizes = [[1440, 900], [1080, 600], [768, 370], [640, 320], [390, 844], [320, 568]];
  try {
    await page.setViewportSize({width: 1440, height: 900});
    await page.keyboard.press("r");
    for (const [width, height] of sizes) {
      await page.setViewportSize({width, height});
      await page.evaluate(async () => {
        await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        const rect = s => document.querySelector(s).getBoundingClientRect();
        const strip = rect("#ab"), current = rect("#R");
        const check = (ok, label) => {
          if (!ok) throw Error(innerWidth + "x" + innerHeight + " " + label);
        };
        check(document.documentElement.scrollWidth <= innerWidth, "overflow");
        check(current.left >= strip.left - 1 && current.right <= strip.right + 1, "R clipped");
        check(document.querySelector("#audition").innerText.endsWith("R"), "incorrect version");
        check(rect("#topbar").height < innerHeight / 2, "header too tall");
        check(rect("#play").bottom <= innerHeight || rect("#compactPlay").width, "no play control");
        check(rect("#plot").bottom <= rect("#done").top, "covered waveform");
      });
    }
    await page.locator("#ab").evaluate(el => { el.scrollLeft = 0; });
    if (!(await page.locator("#audition").innerText()).endsWith("R"))
      throw Error("Browsing the strip changed the listening label");
    await page.keyboard.press("a");
    await page.locator("#ab").evaluate(el => { el.scrollLeft = el.scrollWidth; });
    if (!(await page.locator("#audition").innerText()).endsWith("A") ||
        !(await page.locator("#legend").innerText()).includes("A ↔ R"))
      throw Error("Lost original or comparison");
    await page.locator("[data-panel=notes]").first().click();
    await page.locator("#mobileHelp").click();
    await page.locator("#guide[open]").waitFor();
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await page.locator("#drawer[open]").waitFor({state: "detached"});
    if (!(await page.evaluate(() => document.activeElement.dataset.panel === "notes")))
      throw Error("Missing focus return");
    return {sizes, ok: true};
  } finally {
    if (initial) await page.setViewportSize(initial);
  }
}
