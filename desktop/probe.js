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
    if (
      !primary.getAttribute("aria-label") ||
      !primary.querySelector("svg") ||
      primary.innerText.trim()
    )
      throw Error("Missing icon-only home action");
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
    const existing = await invoke("review_fixture");
    if (existing) {
      // Only disposable test copies. Never call save, prepare, export or play.
      const read = async () => {
        const result = await invoke("engine", {
          request: { action: "song_open", project: existing },
        });
        if (!result?.saved) throw Error("Fixture unavailable");
        return JSON.stringify(result.saved);
      };
      const before = await read();
      await until(() => window.acceptFolder);
      window.acceptFolder(existing);
      const resume = await until(() =>
        document.querySelector(".panel button:not(:disabled)"),
      );
      resume.click();
      const frame = await until(() => document.querySelector(".live iframe"));
      const get = (q) => frame.contentDocument?.querySelector(q);
      for (const key of ["A", "B", "A"]) {
        const button = await until(
          () => get("#" + key) && !get("main")?.hidden && get("#" + key),
        );
        button.click();
        await until(() => get("#audition")?.textContent.includes(key));
      }
      if (before !== (await read())) throw Error("Approval mutated");
      await log("DONE fixture A/B/A unchanged");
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
      const buttonByText = (text) =>
        Array.from(document.querySelectorAll("button")).find(
          (b) => b.innerText.trim() === text,
        );
      const click = async (text) => {
        const b = await until(() => {
          const el = buttonByText(text);
          return el && !el.closest("[inert]") && !el.disabled && el;
        });
        b.click();
        await wait(80);
      };
      await click("Guitar / bass");
      await click("Export external review");
      for (let i = 0; i < 3; i++) await click("Choose");
      const exportLabel = "Choose folder and export";
      const exportButton = await until(() => buttonByText(exportLabel));
      if (
        !exportButton.disabled &&
        exportButton.getAttribute("aria-disabled") !== "true"
      )
        throw Error("Missing confirmation guard");
      document.querySelector('.workspace input[type="checkbox"]').click();
      await click(exportLabel);
      await until(() => document.body.innerText.includes("receipt.json"));
      await click("‹ Sessions");
      await log("Strings confirmation, linked export and receipt OK");
      for (const instrument of ["guitar", "bass"]) {
        await click("Guitar / bass");
        await until(() => document.querySelector(".take-view .timing-row"));
        if (instrument === "bass") {
          const selector = document.querySelector(
            ".take-view .timing-row [role=combobox],.take-view .timing-row button",
          );
          if (!selector) throw Error("Missing instrument control");
          selector.click();
          const bass = await until(() =>
            Array.from(document.querySelectorAll("[role=option]")).find(
              (o) => o.textContent.trim() === "Bass",
            ),
          );
          bass.click();
        }
        await click("Choose performance");
        await click("Analyze notes");
        await click("Select note");
        await click("Prepare comparison");
        const frame = await until(() => document.querySelector(".live iframe"));
        const get = (q) => frame.contentDocument?.querySelector(q);
        await until(
          () => get("#C") && !get("#done").disabled && !get("main").hidden,
        );
        if (window.songHost.player.instrument !== instrument)
          throw Error("Wrong instrument");
        get("#B").click();
        get("#done").click();
        await until(() => window.songHost.read(1)?.approved === "B");
        await click("‹ Session");
        await click("Export WAVs");
        await until(() => document.body.innerText.includes("Verified"));
        await click("‹ Sessions");
        await log(instrument + " native analysis, approval and export OK");
      }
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
    if (
      frame.contentDocument.documentElement.dataset.theme !==
      document.documentElement.dataset.theme
    )
      throw Error("Player theme differs from session");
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
            (b) =>
              b.innerText.trim() === label ||
              b.getAttribute("aria-label") === label,
          ),
        );
        button.click();
      };
      await clickLabel("‹ Session");
      for (const key of ["analysis", "ai", "compare", "export"]) {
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
      document.querySelector("[data-tab-value=ai]").click();
      await until(() =>
        document.querySelector("[data-tab-value=ai][aria-selected=true]"),
      );
      if (document.querySelector("textarea"))
        throw Error("Unexpected handoff field");
      await clickLabel("Share snapshot");
      for (let attempt = 0; attempt < 100; attempt++) {
        if ((await call("inbox")).song_notes?.length) break;
        await wait(100);
      }
      await clickLabel("Check for proposals");
      await until(() =>
        document.body.innerText.includes("Follow the arpeggio"),
      );
      if (!document.body.innerText.includes("AI suggestion"))
        throw Error("Expected a pending song note");
      await clickLabel("Confirm");
      await until(() =>
        document
          .querySelector(".track-summary")
          ?.textContent.includes("Confirmed by me"),
      );
      if ((await call("inbox")).song_notes[0]?.status !== "confirmed")
        throw Error("Note confirmation missing");
      await clickLabel("Stop sharing");
      await until(() => !document.querySelector(".track-summary"));
      await clickLabel("Share snapshot");
      const notes = await until(() => document.querySelector(".track-summary"));
      if (!notes.open) notes.querySelector("summary").click();
      await until(() => document.body.innerText.includes("Confirmed by me"));
      await clickLabel("Forget");
      await until(() => !document.querySelector(".track-summary"));
      if ((await call("inbox")).song_notes.length)
        throw Error("Forgotten song note was retained");
      await clickLabel("Stop sharing");
      await until(() => document.body.innerText.includes("Sharing stopped."));
      await log("Song notes confirmed, restored and forgotten");
      await clickLabel("Storage");
      const drawer = await until(() => document.querySelector("dialog[open]"));
      await until(() => drawer.innerText.includes("Analysis cache"));
      await clickLabel("Close");
      await until(() => !document.querySelector("dialog[open]"));
      if (
        JSON.stringify((await call("song_open")).saved) !==
        JSON.stringify(view.saved)
      )
        throw Error("Session navigation changed decisions");
      await log("Storage drawer preserved approvals");
      await clickLabel("‹ Sessions");
      await until(() => document.querySelector(".library-title"));
      window.acceptFolder(project);
      await until(() => document.querySelector(".sf-range"));
      await clickLabel("+ Add range");
      await until(() => document.querySelectorAll(".sf-range").length === 2);
      await clickLabel("Remove");
      await until(() => document.querySelectorAll(".sf-range").length === 1);
      document.querySelector("[data-tab-value=export]").click();
      await log("Astryx tab states, reopen and range controls OK");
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
      for (const id of ["review", "ab", "wipe", "stack", "audition", "records"])
        if (!finalFrame.contentDocument.getElementById(id)?.hidden)
          throw Error("Editing control on final playback: " + id);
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
      const keydown = (selector, key, options = {}) =>
        el(selector).dispatchEvent(
          new w.KeyboardEvent("keydown", {
            key,
            bubbles: true,
            cancelable: true,
            ...options,
          }),
        );
      const pressed = (selector, expected) => {
        if (el(selector).getAttribute("aria-pressed") !== String(expected))
          throw Error(selector + " expected " + expected);
      };
      el("#A").focus();
      keydown("#A", "c", { code: "KeyC" });
      if (!el("#audition").textContent.includes("C")) throw Error("keyboard");
      for (const [version, shift] of [
        ["B", 26],
        ["C", 13],
      ]) {
        hit("#" + version);
        if (
          !el("#legend .edited").textContent.includes(
            version + " · -" + shift + " ms",
          ) ||
          !el("#hit").textContent.includes("A → " + version) ||
          !el("#hit .edited").textContent.includes(shift + " ms")
        )
          throw Error("Inspector and waveform mismatch " + version);
      }
      hit("#menu");
      if (
        !el("#sections").open ||
        el("nav [aria-current=page]")?.getAttribute("href") !== "?1"
      )
        throw Error("Current section");
      keydown("nav .on", "a", { code: "KeyA" });
      if (!el("#audition").textContent.includes("C"))
        throw Error("Modal shortcut leaked");
      hit("#sections button");
      await until(() => el("#menu").getAttribute("aria-expanded") === "false");
      keydown("#menu", "?");
      if (!el("#guide").open) throw Error("Help shortcut");
      hit("#guide button");
      hit("#wipe");
      if (el("#blade").hidden) throw Error("Swipe missing");
      for (const [key, value] of [
        ["ArrowRight", "60"],
        ["Home", "0"],
        ["End", "100"],
      ]) {
        keydown("#blade", key, { shiftKey: true });
        if (el("#blade").getAttribute("aria-valuenow") !== value)
          throw Error("Swipe boundary " + key);
      }
      hit("#stack");
      if (!el("#blade").hidden) throw Error("Overlay");
      hit("#plus");
      if (el("#scale").valueAsNumber <= 0) throw Error("Zoom in");
      hit("#resetView");
      if (el("#scale").valueAsNumber !== 0) throw Error("Fit");
      for (const target of [false, true]) {
        hit("#loop");
        pressed("#loop", target);
      }
      for (const id of ["inspector", "notes", "mixer"]) {
        const trigger = "[data-panel=" + id + "]";
        hit(trigger);
        if (
          !el("#drawer").open ||
          el("#" + id).hidden ||
          el(trigger).getAttribute("aria-expanded") !== "true"
        )
          throw Error("Open " + id);
        if (id === "mixer") {
          for (const selector of ["#mono", "#solo"]) {
            for (const target of [true, false]) {
              hit(selector);
              pressed(selector, target);
            }
          }
          const volume = el("#clickVolume");
          volume.value = "-18";
          volume.dispatchEvent(new w.Event("input", { bubbles: true }));
          pressed("#clickToggle", true);
          if (el("#clickRead").textContent !== "-18 dB")
            throw Error("Metronome volume");
          hit("#clickToggle");
          pressed("#clickToggle", false);
        }
        hit("#closePanel");
        if (el("#drawer").open || !el("#" + id).hidden)
          throw Error("Close " + id);
      }
      if (window.bakHost.read(1)) throw Error("Audition changed approval");
      await log(
        "Player shortcuts, panels, timing, zoom, loop and monitor controls OK",
      );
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
      // Zoom may move the paused cursor when the original position leaves the viewport.
      // The PCM reference is always measured from the start of the section.
      hit("#A");
      hit("#reset");
      const verifyPlayback = (label) => {
        const buttons = ["#play", "#compactPlay", "#toolPlay"].map(el);
        const paths = buttons.map((b) =>
          b.querySelector("svg path")?.getAttribute("d"),
        );
        if (
          !paths[0] ||
          new Set(paths).size !== 1 ||
          buttons.some(
            (b) =>
              b.title !== label ||
              b.getAttribute("aria-label") !== label ||
              b.innerText.trim(),
          )
        )
          throw Error("Playback controls out of sync: " + label);
        return paths[0];
      };
      const playPath = verifyPlayback("재생");
      hit("#compactPlay");
      if (verifyPlayback("일시정지") === playPath)
        throw Error("Pause icon missing");
      const tap = ctx.createScriptProcessor(2048, 2, 1);
      const samples = [];
      const right = [];
      tap.onaudioprocess = (e) => {
        samples.push(new Float32Array(e.inputBuffer.getChannelData(0)));
        right.push(new Float32Array(e.inputBuffer.getChannelData(1)));
      };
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
      for (const [selector, mode] of [
        ["#solo", "solo"],
        ["#mono", "mono"],
        ["#clickToggle", "click"],
      ]) {
        hit(selector);
        await log("mix " + mode + " " + ctx.currentTime);
        await wait(900);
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
      for (const selector of ["#clickToggle", "#mono", "#solo"]) hit(selector);
      await log("mix restored " + ctx.currentTime);
      await wait(650);
      hit("#toolPlay");
      if (verifyPlayback("재생") !== playPath)
        throw Error("Play icon not restored");
      await log("Playback icons synchronized");
      if (
        starts !== initial ||
        samples.length === 0 ||
        ctx.state !== "running" ||
        ctx.currentTime < 4 ||
        el("#loop").getAttribute("aria-pressed") !== "true"
      )
        throw Error("audio continuity");
      tap.onaudioprocess = null;
      tap.disconnect();
      for (const [tag, blocks] of [
        ["PCM", samples],
        ["PCMR", right],
      ]) {
        const pcm = new Int16Array(blocks.length * 2048);
        blocks.forEach((a, j) =>
          a.forEach((x, k) => (pcm[2048 * j + k] = Math.round(x * 32767))),
        );
        for (let i = 0; i < pcm.length; i += 8000)
          await log(
            tag +
              " " +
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
      // Simulate a failed write without modifying the user's disk or Rust state.
      const save = w.bakHost.save;
      try {
        w.bakHost.save = async () => {
          throw Error("Synthetic rejection");
        };
        hit("#done");
        await until(
          () => !el("#saveError").hidden && !frame.contentDocument.body.inert,
        );
        if (
          window.bakHost.read(1) ||
          (await invoke("load_review")).revision !== 0
        )
          throw Error("Failed save changed approval");
      } finally {
        w.bakHost.save = save;
      }
      hit("#done");
      await until(
        () =>
          window.bakHost.read(1)?.approved === "C" && el("#saveError").hidden,
      );
      hit("#A");
      if (el("#recall").hidden || !el("#C").classList.contains("approved"))
        throw Error("Lost C");
      hit("#recall");
      pressed("#done", true);
      if (!el("#audition").textContent.includes("C")) throw Error("Recall C");
      await log("Failed write, retry and recall OK");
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
