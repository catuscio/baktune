// Real WKWebView and Python worker, synthetic sources and no user preferences.
(async () => {
  if (window !== top || window.liveTest) return;
  window.liveTest = true;
  // Model the visible player, even on unattended Macs where the OS hides windows.
  // This runs only in a disposable probe. Production observes the real document.
  Object.defineProperty(document, "hidden", {
    configurable: true,
    value: false,
  });
  window.dispatchEvent(new Event("focus"));
  const log = (message) => window.__TAURI__.core.invoke("report", { message });
  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const find = (selector) => document.querySelector(selector);
  async function until(f) {
    const start = Date.now();
    while (Date.now() - start < 22000) {
      const ready = f();
      if (ready) return ready;
      await wait(60);
    }
    throw Error("timeout " + f + " " + document.body.innerText.slice(-280));
  }
  async function capture(step) {
    await wait(260);
    if (document.documentElement.scrollWidth > innerWidth)
      throw Error(step + " overflow");
    await window.__TAURI__.core.invoke("snapshot", { name: step });
    await log("SCREEN " + step);
  }
  try {
    const [language, instrument] =
      await window.__TAURI__.core.invoke("live_case");
    const count = instrument === "drums" ? 4 : 1;
    await log("Testing " + instrument + " · " + language);
    if (document.documentElement.lang !== language) {
      localStorage.setItem("bak.lang", language);
      location.reload();
      return;
    }
    if (instrument === "drums") {
      await until(() => find(".sf-roles"));
      if (find(".sf-track[data-picked]")) throw Error("Automatic group");
      await capture("roles");
      await log("SETUP");
      const hint = await until(() =>
        find(".session-form .group-heading button"),
      );
      if (!/120 BPM \((자동 추정|estimated)\)/.test(document.body.innerText))
        throw Error("Missing automatic estimate on setup card");
      await capture("suggestion");
      hint.click();
    }
    await until(
      () =>
        document.querySelectorAll(".sf-track[data-picked]").length === count,
    );
    const save = find(".sf-save button");
    if (!save.disabled && save.getAttribute("aria-disabled") !== "true")
      throw Error("No explicit group consent");
    if (/어떤 악기|Which instrument/.test(document.body.innerText))
      throw Error("Asked for the instrument twice");
    if (!/추정 템포|Estimated tempo/.test(document.body.innerText))
      throw Error("Missing automatic tempo label");
    const prefs = find(".actions button");
    prefs.click();
    const switcher = await until(() =>
      find(".display-options button:last-child"),
    );
    switcher.click();
    await until(() => document.documentElement.lang !== language);
    find(".display-options button:last-child").click();
    await until(() => document.documentElement.lang === language);
    prefs.click();
    if (
      document.querySelectorAll(".sf-track[data-picked]").length !== count ||
      find(".sf-confirm input").checked
    )
      throw Error("Language change reset the draft");
    await capture("group");
    find(".sf-settings").scrollIntoView({ block: "center" });
    await capture("timing");
    const grid = find(".sf-settings + details");
    grid.querySelector("summary").click();
    const origin = await until(() => grid.querySelector("input"));
    grid.scrollIntoView({ block: "center" });
    origin.focus();
    const step = (key) =>
      origin.dispatchEvent(
        new KeyboardEvent("keydown", { key, bubbles: true }),
      );
    step("ArrowUp");
    await until(() => Number(origin.value) === 0.001);
    step("ArrowDown");
    await until(() => Number(origin.value) === 0);
    origin.blur();
    await capture("downbeat");
    grid.querySelector("summary").click();
    const checks = document.querySelectorAll(".sf-confirm input");
    checks[0].click();
    if (checks.length !== 2) throw Error("Unexpected extra checkbox");
    await until(
      () => !save.disabled && save.getAttribute("aria-disabled") !== "true",
    );
    if (instrument === "drums") {
      // A retry withdrew the automatic BPM after the player loaded it.
      const selection = () =>
        JSON.stringify({
          options: Array.from(
            document.querySelectorAll(".sf-confirm input"),
            (box) => box.checked,
          ),
          tracks: Array.from(
            document.querySelectorAll(".sf-track[data-picked]"),
            (track) => track.innerText,
          ),
        });
      const chosen = selection();
      await log("EXPIRE");
      const tempoWarning = '.session-form .sf-settings + [role="alert"]';
      const confirmTempo = await until(() => find(tempoWarning + " button"));
      if (
        !/120 BPM/.test(confirmTempo.innerText) ||
        (!save.disabled && save.getAttribute("aria-disabled") !== "true")
      )
        throw Error("Stale estimate still saves");
      confirmTempo.click();
      await until(() => !find(tempoWarning));
      await until(
        () => !save.disabled && save.getAttribute("aria-disabled") !== "true",
      );
      if (/추정 템포|Estimated tempo/.test(document.body.innerText))
        throw Error("Manual BPM still labeled automatic");
      if (selection() !== chosen)
        throw Error("Manual BPM changed selected tracks or consent");
      await log("Expired estimate blocked and manual BPM confirmed");

      // A replacement mic setup must not erase timing in a collapsed panel.
      grid.querySelector("summary").click();
      origin.focus();
      step("ArrowUp");
      await until(() => Number(origin.value) === 0.001);
      origin.blur();
      const meterButton = (pattern) =>
        Array.from(grid.querySelectorAll("button")).find((button) =>
          pattern.test(button.innerText),
        );
      const rows = () => grid.querySelectorAll(".timing-row");
      for (let n = 1; n <= 2; n++) {
        meterButton(/박자 추가|Add meter/).click();
        await until(() => rows().length === n);
      }
      const beatCount = rows()[1].querySelectorAll("input")[2];
      beatCount.focus();
      beatCount.dispatchEvent(
        new KeyboardEvent("keydown", { key: "ArrowUp", bubbles: true }),
      );
      await until(() => Number(beatCount.value) === 5);
      beatCount.blur();
      grid.querySelector("summary").click();
      await log("REGROUP");
      const review = await until(() =>
        find(".session-form .group-heading button"),
      );
      if (!/126 BPM/.test(document.body.innerText))
        throw Error("Missing replacement setup");
      review.click();
      await until(() => !review.isConnected);
      grid.querySelector("summary").click();
      if (
        rows().length !== 2 ||
        Number(rows()[1].querySelectorAll("input")[2].value) !== 5 ||
        Number(origin.value) !== 0.001 ||
        Number(find(".sf-settings input").value) !== 120 ||
        checks[0].checked ||
        (!save.disabled && save.getAttribute("aria-disabled") !== "true")
      )
        throw Error("Replacing a setup lost timing or kept group consent");
      for (let n = 2; n > 0; n--) {
        Array.from(rows()[n - 1].querySelectorAll("button"))
          .find((button) => /삭제|Remove/.test(button.innerText))
          .click();
        await until(() => rows().length === n - 1);
      }
      origin.focus();
      step("ArrowDown");
      await until(() => Number(origin.value) === 0);
      origin.blur();
      grid.querySelector("summary").click();
      checks[0].click();
      await until(
        () => !save.disabled && save.getAttribute("aria-disabled") !== "true",
      );
      if (selection() !== chosen)
        throw Error("Unexpected grouping or consent after review");
      await log("Regrouping preserved manual tempo, downbeat and meter");
    }
    if (
      /Share measurements|분석 결과와 트랙 이름을 연결한 AI에 공유하기/.test(
        document.body.innerText,
      )
    )
      throw Error("Redundant sharing prompt");
    await capture("ready");
    const orb = () => find(".session-orb");
    if (orb()?.dataset.pace !== "idle") throw Error("Idle before analysis");
    let animatedWork = false;
    const pace = new MutationObserver(() => {
      if (orb()?.dataset.pace === "working") animatedWork = true;
    });
    pace.observe(orb(), { attributeFilter: ["data-pace"] });
    save.click();
    await until(
      () => find(".hit-row") && find(".ai-line") && !find("[aria-busy=true]"),
    );
    await until(() => orb()?.dataset.pace === "idle");
    pace.disconnect();
    if (!animatedWork) throw Error("No working pace during analysis");
    window.scrollTo(0, 0);
    await capture("candidates");
    await log("INSPECT");
    await until(() => find(".ai-focus svg path"));
    await capture("passage");
    function checkControls() {
      if (
        find(".ai-line input, .ai-line button") ||
        /AI와 비교본 공유|Share comparison|새 제안 듣기|Review proposal|AI 따라가기|Follow assistant/.test(
          document.body.innerText,
        )
      )
        throw Error("Redundant AI control");
    }
    checkControls();
    await log("QUEUE");
    const layer = () => find(".live iframe")?.contentDocument;
    await until(() => layer()?.querySelector("#joinReport b"));
    await until(() => orb()?.dataset.pace === "idle");
    if (window.songHost.read(1)?.approved || window.songHost.isPlaying())
      throw Error("Unexpected decision or sound");
    await capture("review");
    await log("COMPARISON");
    const pane = layer();
    if (pane.querySelector("#edges").getAttribute("aria-pressed") !== "true")
      throw Error("Missing fade focus");
    pane.querySelector('[data-panel="inspector"]').click();
    await until(() => !pane.querySelector("#inspector").hidden);
    if (!pane.querySelector("#hit .edited")?.textContent?.includes("24"))
      throw Error(
        "Focus missed the moved attack: " +
          pane.querySelector("#hit").textContent,
      );
    await capture("checks");
    pane.querySelector("#A").click();
    await until(
      () => pane.querySelector("#joinReport").dataset.version === "A",
    );
    pane.querySelector("#C").click();
    await until(
      () => pane.querySelector("#joinReport").dataset.version === "C",
    );
    if (!pane.querySelector("#joinReport").innerText.includes("ms"))
      throw Error("Missing movement");
    if (!pane.querySelector("#hit .edited")?.textContent?.includes("12"))
      throw Error(
        "Half-move marker not updated: " +
          pane.querySelector("#hit").textContent,
      );
    await capture("half");
    if (orb()?.dataset.pace !== "idle")
      throw Error("Audition changed orb pace");
    checkControls();
    // Exercise the real Web Audio graph, muted at the last connection in this test iframe only.
    const { defaultView: player } = pane;
    const base = player.AudioContext;
    let clock;
    player.AudioContext = class extends base {
      constructor() {
        super();
        clock = this;
        const mute = this.createGain();
        mute.gain.value = 0;
        mute.connect(this.destination);
        const connection = player.AudioNode.prototype.connect;
        player.AudioNode.prototype.connect = function (other, ...args) {
          return connection.call(
            this,
            other === clock.destination ? mute : other,
            ...args,
          );
        };
      }
    };
    const play = pane.querySelector("#play");
    play.click();
    await until(() => window.songHost.isPlaying() && clock?.currentTime > 0);
    const beforeDisplay = clock;
    const appearance = () => pane.documentElement.dataset.theme;
    const previousTheme = appearance();
    const snapshot = () => pane.querySelector("#mini").toDataURL();
    const previousMini = snapshot();
    const openMenu = find(".live .orb-control button");
    openMenu.click();
    const toggleTheme = await until(() =>
      find(".live .display-options button"),
    );
    const toggleLanguage = find(".live .display-options button:last-child");
    toggleTheme.click();
    await until(() => appearance() !== previousTheme);
    if (snapshot() === previousMini) throw Error("Stale waveform colors");
    toggleLanguage.click();
    await until(() => pane.documentElement.lang !== language);
    const english = language === "ko";
    if (
      !pane
        .querySelector("#joinReport b")
        .textContent.includes(english ? "Join checks" : "연결부 검사") ||
      play.title !== (english ? "Pause" : "일시정지") ||
      pane.querySelector("#separate").getAttribute("aria-label") !==
        (english ? "Separate" : "따로 보기") ||
      pane.querySelector("#panelTitle").textContent !==
        pane.querySelector('[data-panel="inspector"]').textContent
    )
      throw Error("Stale player labels");
    find(".orb-menu")
      .getAnimations()
      .forEach((a) => a.finish());
    await capture("display");
    const colors = find(".live .cycle-color button");
    const swatch = colors.querySelector(".cycle-swatch");
    if (!swatch.offsetWidth || swatch.offsetWidth !== swatch.offsetHeight)
      throw Error("Palette control shape");
    const canvas = find(".live .session-orb canvas");
    if (orb()?.dataset.palette !== "citrus") throw Error("Default is Yuja");
    const wavePair = () => {
      const style = player.getComputedStyle(pane.documentElement);
      return ["--original", "--edit"]
        .map((name) => style.getPropertyValue(name).trim())
        .join(" ");
    };
    const expected = () => document.documentElement.dataset.waveColors;
    // While audio plays, the viewport can move between visits to Ocean.
    // Verify actual painted pixels on every visit, independent of scrolling.
    function hasInk(id, hex) {
      const canvas = pane.querySelector(id);
      const { data } = canvas
        .getContext("2d")
        .getImageData(0, 0, canvas.width, canvas.height);
      const [r, g, b] = hex
        .slice(1)
        .match(/../g)
        .map((v) => parseInt(v, 16));
      let hits = 0;
      for (let i = 0; i < data.length; i += 4) {
        if (
          data[i + 3] >= 90 &&
          Math.abs(data[i] - r) <= 3 &&
          Math.abs(data[i + 1] - g) <= 3 &&
          Math.abs(data[i + 2] - b) <= 3 &&
          ++hits >= 8
        )
          return true;
      }
      return false;
    }
    const waveImages = new Set();
    const overviewImages = new Set();
    const initialPair = wavePair();
    if (
      !/^#[\da-f]{6} #[\da-f]{6}$/i.test(initialPair) ||
      initialPair !== expected()
    )
      throw Error("Missing initial waveform colors");
    for (const color of [
      "ocean",
      "lilac",
      "sorbet",
      "sunset",
      "citrus",
      "ocean",
    ]) {
      const oldPair = wavePair();
      colors.click();
      await until(
        () =>
          orb()?.dataset.palette === color &&
          orb()?.dataset.pace === "idle" &&
          find(".cycle-color").dataset.color === color &&
          wavePair() !== oldPair &&
          wavePair() === expected(),
      );
      if (color === "citrus" && wavePair() !== initialPair)
        throw Error("Returning to Yuja changed its colors");
      const edit = expected().split(" ")[1];
      for (const id of ["#waves", "#mini"]) {
        if (!hasInk(id, edit)) throw Error(id + " did not paint " + edit);
      }
      waveImages.add(pane.querySelector("#waves").toDataURL());
      overviewImages.add(snapshot());
      if (
        find(".live .session-orb canvas") !== canvas ||
        !window.songHost.isPlaying()
      )
        throw Error("Palette switch reloaded playback or WebGL");
    }
    if (waveImages.size < 5 || overviewImages.size < 5)
      throw Error("Color changes must repaint both waveform views in place");
    if ((await window.__TAURI__.core.invoke("orb_palette", {})) !== "ocean")
      throw Error("Palette did not persist");
    toggleLanguage.click();
    toggleTheme.click();
    await until(
      () =>
        pane.documentElement.lang === language &&
        appearance() === previousTheme,
    );
    find(".live .preference-actions > button").click();
    await until(() => openMenu.getAttribute("aria-expanded") === "false");
    const shortcuts = await until(() => find(".shortcut-dialog:modal"));
    if (
      !shortcuts.innerText.includes(
        language === "en" ? "Keyboard shortcuts" : "단축키",
      )
    )
      throw Error("Player keyboard guide locale");
    shortcuts.getAnimations().forEach((animation) => animation.finish());
    await capture("keys");
    if (getComputedStyle(shortcuts).opacity !== "1")
      throw Error("Invisible shortcuts");
    shortcuts.querySelector("button").click();
    await until(() => !shortcuts.open);
    if (
      layer() !== pane ||
      clock !== beforeDisplay ||
      !window.songHost.isPlaying() ||
      window.songHost.read(1)?.approved ||
      pane.querySelector("#joinReport").dataset.version !== "C"
    )
      throw Error("Display switch changed playback or approval");
    await log(
      "In-place display switch OK, six color changes and shortcut dialog",
    );
    const playingSince = clock.currentTime;
    await log("PLAYING");
    await until(() => find(".live .ai-line")?.textContent.includes("-12"));
    checkControls();
    // A seek also stops the transport momentarily. It must not consume the queue.
    pane.querySelector("#reset").click();
    await wait(100);
    if (
      !window.songHost.isPlaying() ||
      clock.currentTime <= playingSince ||
      pane.querySelector("#joinReport").dataset.version !== "C"
    )
      throw Error("Interrupted playback");
    if (layer() !== pane || window.songHost.read(1)?.approved)
      throw Error("Replaced the open comparison");
    await capture("pending");
    play.click();
    await until(
      () =>
        layer() !== pane &&
        layer()?.querySelector("#joinReport b") &&
        window.songHost?.proposal?.[0]?.ms === -12 &&
        orb()?.dataset.pace === "idle",
    );
    if (window.songHost.read(1)?.approved || window.songHost.isPlaying())
      throw Error("Pause caused playback or approval");
    checkControls();
    await capture("paused");
    find(".live .player-back").click();
    await until(() => !find(".live") && find(".ai-line"));
    await log("AUTO");
    await until(() => layer()?.querySelector("#joinReport b"));
    if (window.songHost.read(1)?.approved || window.songHost.isPlaying())
      throw Error("Unexpected playback or approval");
    if (window.songHost.proposal[0].ms !== 8)
      throw Error("Wrong latest proposal");
    await capture("auto");
    // A synthetic revisit is a real saved decision, not an audition.
    const status = () =>
      window.__TAURI__.core.invoke("engine", {
        request: { action: "share_status" },
      });
    let before;
    for (let n = 0; n < 80 && !before?.token; n++) {
      await wait(70);
      before = await status();
    }
    if (!before?.token) throw Error("Missing current comparison binding");
    layer().querySelector("#flag").click();
    await until(() => window.songHost.read(1)?.flag);
    let after;
    for (let n = 0; n < 80; n++) {
      await wait(70);
      after = await status();
      if (after?.token && after.token !== before.token) break;
    }
    if (
      !after?.token ||
      after.token === before.token ||
      after.id !== before.id ||
      after.review !== before.review ||
      after.reviewRevision <= before.reviewRevision
    )
      throw Error("Decision did not refresh the binding");
    if (window.songHost.read(1)?.approved)
      throw Error("Review flag approved a take");
    await log("DECISION");
    checkControls();
    await log("DONE live");
  } catch (e) {
    await log(("ERROR " + e.message + " " + e.stack).replace(/\s+/g, " "));
  }
})();
