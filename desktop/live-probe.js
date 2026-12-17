// Real WKWebView and Python worker, synthetic sources and no user preferences.
(async () => {
  if (window !== top || window.liveTest) return;
  window.liveTest = true;
  // Model the visible player, even on unattended Macs where the OS hides windows.
  // This runs only in a disposable probe. Production observes the real document.
  if (document.hidden)
    Object.defineProperty(document, "hidden", {
      configurable: true,
      value: false,
    });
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
    const checks = document.querySelectorAll(".sf-confirm input");
    checks[0].click();
    checks[checks.length - 1].click();
    await until(
      () => !save.disabled && save.getAttribute("aria-disabled") !== "true",
    );
    const consent = checks[checks.length - 1];
    consent.scrollIntoView({ block: "center" });
    if (
      consent.getBoundingClientRect().bottom >= save.getBoundingClientRect().top
    )
      throw Error("Sharing consent hidden by Save");
    await capture("consent");
    save.click();
    await until(
      () =>
        find(".hit-row") && find(".ai-line input") && !find("[aria-busy=true]"),
    );
    window.scrollTo(0, 0);
    await capture("candidates");
    await log("INSPECT");
    await until(() => find(".ai-focus svg path"));
    await capture("passage");
    find(".ai-line input").click();
    await until(() => !find(".ai-focus") && !find(".ai-line input").checked);
    await log("QUEUE");
    const held = await until(() => find(".ai-line button"));
    await capture("queued");
    if (window.songHost || find("iframe"))
      throw Error("Follow-off changed playback");
    find(".ai-line input").click();
    held.click();
    const layer = () => find(".live iframe")?.contentDocument;
    await until(() => layer()?.querySelector("#joinReport b"));
    if (window.songHost.read(1)?.approved || window.songHost.isPlaying())
      throw Error("Unexpected decision or sound");
    await capture("review");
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
    const share = await until(() =>
      [...document.querySelectorAll(".live header button")].find((el) =>
        /Share comparison|AI와 비교본 공유/.test(el.innerText),
      ),
    );
    share.click();
    await until(() => find(".ai-line input"));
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
    const before = clock.currentTime;
    await log("PLAYING");
    const during = await until(() => find(".ai-line button"));
    during.click();
    await until(() =>
      /Pause to review|재생을 멈추고/.test(document.body.innerText),
    );
    if (
      !window.songHost.isPlaying() ||
      clock.currentTime <= before ||
      pane.querySelector("#joinReport").dataset.version !== "C"
    )
      throw Error("Interrupted playback");
    if (layer() !== pane || window.songHost.read(1)?.approved)
      throw Error("Replaced the open comparison");
    play.click();
    await until(() => !window.songHost.isPlaying());
    await until(
      () => !/Pause to review|재생을 멈추고/.test(document.body.innerText),
    );
    if (find(".brandbar")?.getClientRects().length)
      throw Error("Covered settings still focusable");
    await capture("pending");
    find(".live header button").click();
    await until(() => !find(".live") && find(".ai-line input"));
    await log("AUTO");
    await until(() => layer()?.querySelector("#joinReport b"));
    if (window.songHost.read(1)?.approved || window.songHost.isPlaying())
      throw Error("Unexpected playback or approval");
    if (window.songHost.proposal[0].ms !== 8)
      throw Error("Wrong latest proposal");
    await capture("auto");
    await log("DONE live");
  } catch (e) {
    await log("ERROR " + e.message + " " + e.stack);
  }
})();
