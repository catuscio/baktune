(async () => {
  if (window !== top || window.probing) return;
  window.probing = true;
  const invoke = window.__TAURI__.core.invoke;
  const log = (message) => invoke("report", { message: String(message) });
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(f) {
    for (let j = 0; j < 220; j++) {
      if (f()) return f();
      await wait(50);
    }
    throw Error("timeout " + f);
  }
  try {
    await log("boot " + performance.now());
    const state = await invoke("load_review");
    await until(() => document.querySelector("article button"));
    await log(
      "home " + performance.now() + " " + document.body.innerText.slice(0, 220),
    );
    const primary = document.querySelector("article button");
    primary.focus();
    if (
      document.activeElement !== primary ||
      document.documentElement.scrollWidth > innerWidth
    )
      throw Error("home focus or layout");
    const theme = document.querySelector(".actions button");
    const oldMode = theme.textContent;
    theme.click();
    await until(() => theme.textContent !== oldMode);
    await until(() => document.documentElement.dataset.theme === "light");
    const libraryButton = document.querySelector(".library-title button");
    if (
      getComputedStyle(libraryButton).color ===
      getComputedStyle(libraryButton).backgroundColor
    )
      throw Error("Theme contrast");
    theme.click();
    await until(() => document.documentElement.dataset.theme === "dark");
    await wait(100);
    if (state.revision > 2 && document.documentElement.lang !== "en") {
      document.querySelector(".actions button:last-child").click();
      return;
    }
    const home = await invoke("fixture");
    const project = home + "/Band.baktune";
    async function call(action, args = {}) {
      const result = await invoke("engine", {
        request: { action, project, ...args },
      });
      if (result?.error) throw Error(result.error);
      return result;
    }
    if (home) {
      const folder = home + "/paper-v1/raw";
      const ids = (await call("scan", { folder })).tracks.map((t) => t.id);
      const roles = Object.fromEntries(
        ids.map((id, i) => [id, ["kick", "snare", "oh", "oh"][i]]),
      );
      const p = await call("create", {
        folder,
        bpm: 120,
        roles,
        microphones: ids,
      });
      await call("analyze");
      if (!(await call("analyze")).cached) throw Error("cache");
      await call("song_prepare", {
        revision: p.revision,
        locale: "en",
        sections: [
          { first: 1, last: 2, bar: 1, beat: 4, ms: -26 },
          { first: 3, last: 4, bar: 3, beat: 3, ms: 19 },
        ],
      });
      window.acceptFolder(project);
      const resume = await until(() =>
        document.querySelector(".panel button:not(:disabled)"),
      );
      await log(resume.innerText);
      resume.click();
    } else document.querySelector("section button").click();
    const frame = await until(() => document.querySelector("iframe"));
    const el = (q) => frame.contentDocument?.querySelector(q);
    const hit = (q) => {
      let button = el(q);
      if (!button || button.disabled) throw Error(q);
      button.click();
    };
    const ready = async () => {
      await until(
        () => el("#C") && !el("#done").disabled && !el("main").hidden,
      );
    };
    try {
      await ready();
    } catch (e) {
      await log(frame.contentDocument.body.innerText.slice(0, 450));
      throw e;
    }
    await log(
      "ready " + frame.contentWindow.location + " " + el("#ab").innerText,
    );
    if (home) {
      hit("#C");
      hit("#done");
      await until(() => window.songHost.read(1)?.approved === "C");
      hit("#next");
      await until(() => frame.contentWindow.location.search === "?2");
      await ready();
      hit("#A");
      hit("#done");
      await until(() => window.songHost.read(2)?.approved === "A");
      const view = await call("song_open");
      if (!view.complete) throw Error("incomplete");
      const clickLabel = async (label) => {
        const button = await until(() =>
          Array.from(document.querySelectorAll("button:not(:disabled)")).find(
            (b) => b.innerText.trim() === label,
          ),
        );
        button.click();
      };
      await clickLabel("‹ Session");
      for (const key of ["analysis", "ai", "storage", "compare", "export"]) {
        await until(() =>
          document.querySelector(
            ".tabs:not([inert]) [data-tab-value=" + key + "]",
          ),
        );
        document.querySelector("[data-tab-value=" + key + "]").click();
        await until(() =>
          document.querySelector(
            ".tabs:not([inert]) [data-tab-value=" +
              key +
              "][aria-selected=true]",
          ),
        );
        if (
          document
            .querySelector("#session-panel")
            .getAttribute("aria-labelledby") !==
            "tab-" + key ||
          document.documentElement.scrollWidth > innerWidth
        )
          throw Error("Tab " + key);
      }
      await log("Astryx tab states OK");
      await clickLabel("Export in project");
      await clickLabel("Listen to final");
      const finalFrame = await until(() =>
        document.querySelector(".live iframe"),
      );
      await until(
        () =>
          finalFrame.contentDocument?.querySelector("main")?.hidden === false &&
          finalFrame.contentDocument.querySelector("#play") &&
          window.songHost.player.mode === "final",
      );
      const { review, delivery: out } = await call("song_open");
      const data = await call("song_data", {
        review,
        section: 1,
        release: out.release,
      });
      if (!out.verified || data.player.mode !== "final" || !data.audio)
        throw Error("delivery");
      await log("Live C/A delivery verified");
    } else if (state.revision === 5) {
      if (
        !el("#ab").textContent.includes("Relaxed") ||
        !el("#C").classList.contains("approved") ||
        el("#flag").getAttribute("aria-pressed") !== "true"
      )
        throw Error("English restore");
      await log("English OK");
    } else if (state.revision === 2) {
      if (!el("#C").classList.contains("approved"))
        throw Error("lost approval");
      await log("restored C and A");
      await wait(150);
      hit("#flag");

      await until(() => window.bakHost.read(1)?.flag);
      for (const target of [false, true]) {
        hit("#flag");
        await until(() => window.bakHost.read(1)?.flag === target);
      }
    } else if (state.revision === 0) {
      const w = frame.contentWindow;
      el("#A").focus();
      el("#A").dispatchEvent(
        new w.KeyboardEvent("keydown", {
          code: "KeyC",
          key: "c",
          bubbles: true,
        }),
      );
      if (!el("#audition").textContent.includes("C")) throw Error("keyboard");
      if (window.bakHost.read(1)) throw Error("audition changed approval");
      let ctx,
        master,
        starts = 0;
      const Base = w.AudioContext;
      w.AudioContext = class extends Base {
        constructor() {
          super();
          ctx = this;
        }
        createGain() {
          const node = super.createGain();
          master ??= node;
          return node;
        }
        createBufferSource() {
          starts++;
          return super.createBufferSource();
        }
      };
      hit("#A");
      hit("#play");
      const tap = ctx.createScriptProcessor(2048, 2, 1);
      const samples = [];
      tap.onaudioprocess = (e) =>
        samples.push(new Float32Array(e.inputBuffer.getChannelData(0)));
      master.disconnect();
      master.connect(tap);
      tap.connect(ctx.destination);
      await wait(650);
      await log(
        "ctx " + ctx.state + " " + ctx.currentTime + " " + ctx.sampleRate,
      );
      const initial = starts;
      for (const key of ["B", "C", "A", "B", "C"]) {
        const start = performance.now();
        hit("#" + key);
        await log(
          "switch " +
            key +
            " " +
            ctx.currentTime +
            " " +
            (performance.now() - start),
        );
        await wait(870);
      }
      await log(
        "audio " +
          starts +
          " " +
          initial +
          " " +
          samples.length +
          " " +
          el("#loop").getAttribute("aria-pressed"),
      );
      hit("#play");
      if (
        starts !== initial ||
        samples.length === 0 ||
        ctx.state !== "running" ||
        ctx.currentTime < 4 ||
        el("#loop").getAttribute("aria-pressed") !== "true"
      )
        throw Error("audio continuity");
      if (samples.length) {
        const pcm = new Int16Array(samples.length * 2048);
        samples.forEach((a, j) =>
          a.forEach((x, k) => (pcm[2048 * j + k] = Math.round(x * 32767))),
        );
        for (let i = 0; i < pcm.length; i += 8000)
          await log(
            "PCM " +
              btoa(
                String.fromCharCode(
                  ...new Uint8Array(
                    pcm.buffer,
                    i * 2,
                    Math.min(8000, pcm.length - i) * 2,
                  ),
                ),
              ),
          );
      }
      hit("#done");
      await until(() => window.bakHost.read(1)?.approved === "C");
      hit("#next");
      await until(() => frame.contentWindow.location.search === "?2");
      await ready();
      hit("#A");
      hit("#done");
      await until(() => window.bakHost.read(2)?.approved === "A");
    }
    await log("DONE " + JSON.stringify((await invoke("load_review")).revision));
  } catch (e) {
    await log(
      "ERROR " + e + " " + e.stack + document.body.innerText.slice(0, 350),
    );
  }
})();
