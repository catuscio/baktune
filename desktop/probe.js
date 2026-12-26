(async () => {
  if (window !== top || window.probing) return;
  window.probing = true;
  const invoke = window.__TAURI__.core.invoke;
  const log = (message) => invoke("report", { message: String(message) });
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(f) {
    const deadline = Date.now() + 22000;
    while (true) {
      const result = f();
      if (result) return result;
      if (Date.now() >= deadline) throw Error("timeout " + f);
      await wait(50);
    }
  }
  // Astryx also renders a separate, hidden status for each button.
  const savedStatus = (label) =>
    Array.from(
      document.querySelectorAll('.live header span[role="status"]'),
    ).some((node) => node.innerText.trim() === label);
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
    const preferences = document.querySelector(".actions button");
    preferences.click();
    const theme = await until(() =>
      document.querySelector(".display-options button"),
    );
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
      document.querySelector(".display-options button:last-child").click();
      await until(() => document.documentElement.lang === "en");
    }
    preferences.click();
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
        document.querySelector(
          "#session-panel:not([inert]) .panel button:not(:disabled)",
        ),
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
    const shiftInput = () => document.querySelectorAll(".sf-range input")[4];
    async function typeShift(ms) {
      const field = await until(() => {
        const input = shiftInput();
        return input && !input.closest("[inert]") && input;
      });
      field.focus();
      Object.getOwnPropertyDescriptor(
        HTMLInputElement.prototype,
        "value",
      ).set.call(field, String(ms));
      field.dispatchEvent(new Event("input", { bubbles: true }));
      await wait(60);
      if (document.activeElement !== field || Number(field.value) !== ms)
        throw Error("Draft input " + field.value);
    }

    if (
      home &&
      navigator.platform.includes("Mac") &&
      (await invoke("probe_editor_menu", { action: "check" }))
    ) {
      window.acceptFolder(project);
      await until(() => document.querySelector('[data-draft="restored"]'));
      if (Number(shiftInput().value) !== -17)
        throw Error("Draft missing after native close");
      await typeShift(-19);
      await invoke("probe_editor_menu", { action: "save" });
      await until(() => document.querySelector('[data-draft="saved"]'));
      const state = await call("open");
      const saved = await call("comparison_draft", { id: state.id });
      if (saved.sections[0]?.ms !== -19) throw Error("Native Save draft");
      await typeShift(-21);
      await log("Menu Save and cross-process recovery OK");
      await log("DONE " + (await invoke("load_review")).revision);
      await invoke("probe_editor_menu", { action: "quit" });
      return;
    }
    if (home) {
      const buttonByText = (text) =>
        Array.from(document.querySelectorAll("button")).find(
          (b) => b.innerText.trim() === text,
        );
      const click = async (text) => {
        const b = await until(() => {
          const el = buttonByText(text);
          return (
            el &&
            !el.closest('[inert], [aria-disabled="true"], [hidden]') &&
            !el.disabled &&
            el
          );
        });
        b.click();
        await wait(80);
      };
      const recover = () => click("Recover guitar or bass reviews");
      await recover();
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
        // Seed a review from the previous format, then reopen it through recovery.
        const options = {
          instrument,
          target: home + "/strings/" + (instrument === "bass" ? 1 : 0) + ".wav",
          first: 1,
          last: 1,
          bpm: 120,
          locale: "en",
        };
        const { notes } = await call("take_analyze", options);
        await call("take_prepare", {
          ...options,
          sections: [{ first: 1, last: 1, sample: notes[0].sample, ms: -10 }],
        });
        await recover();
        await click("Open");
        (
          await until(() =>
            document.querySelector(".take-view .listen-button button"),
          )
        ).click();
        const frame = await until(() => document.querySelector(".live iframe"));
        const get = (q) => frame.contentDocument?.querySelector(q);
        await until(
          () => get("#C") && !get("#done").disabled && !get("main").hidden,
        );
        if (window.songHost.player.instrument !== instrument)
          throw Error("Wrong instrument");
        get("#B").click();
        get("#done").click();
        await until(
          () =>
            window.songHost.read(1)?.approved === "B" &&
            savedStatus("Complete"),
        );
        await click("‹ Session");
        await click("Export WAVs");
        await until(() =>
          document.body.innerText.includes("Exported WAVs verified"),
        );
        await click("‹ Sessions");
        await log(instrument + " native analysis, approval and export OK");
      }
      const folder = home + "/paper-v1/raw";
      const ids = (await call("scan", { folder })).tracks.map((t) => t.id);
      const roles = Object.fromEntries(
        ids.map((id, i) => [id, ["kick", "snare", "oh", "oh"][i] ?? "skip"]),
      );
      const p = await call("create", {
        folder,
        bpm: 120,
        roles,
        microphones: ids.slice(0, 4),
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
        document.querySelector(
          "#session-panel:not([inert]) .panel button:not(:disabled)",
        ),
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
              !b.closest('[inert], [aria-disabled="true"], [hidden]') &&
              b.getClientRects().length > 0 &&
              (b.innerText.trim() === label ||
                b.getAttribute("aria-label") === label),
          ),
        );
        button.click();
      };
      await clickLabel("Back to session");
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
        // The tab and its lazy panel are separate Suspense boundaries.
        await until(
          () =>
            document
              .querySelector("#session-panel:not([inert])")
              ?.getAttribute("aria-labelledby") ===
            "tab-" + key,
        );
        if (document.documentElement.scrollWidth > innerWidth)
          throw Error("Tab " + key);
      }
      document.querySelector("[data-tab-value=ai]").click();
      await until(() =>
        document.querySelector("[data-tab-value=ai][aria-selected=true]"),
      );
      if (document.querySelector("textarea"))
        throw Error("Unexpected handoff field");
      await until(() => document.body.innerText.includes("Stop sharing"));
      for (let attempt = 0; attempt < 100; attempt++) {
        if ((await call("inbox")).song_notes?.length) break;
        await wait(100);
      }
      // Notes also arrive via the live link. No manual request is needed.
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
      await until(
        () =>
          !document.querySelector(".track-summary") &&
          document.body.innerText.includes("Sharing stopped."),
      );
      await clickLabel("‹ Sessions");
      await until(() => document.querySelector(".library-title"));
      window.acceptFolder(project);
      await until(() =>
        document.querySelector(".tabs:not([inert]) [data-tab-value=ai]"),
      );
      document.querySelector("[data-tab-value=ai]").click();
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
      await typeShift(-13);
      window.dispatchEvent(
        new KeyboardEvent("keydown", { code: "KeyS", key: "s", metaKey: true }),
      );
      await until(() => document.querySelector('[data-draft="saved"]'));
      await clickLabel("‹ Sessions");
      await until(() => document.querySelector(".library-title"));
      window.acceptFolder(project);
      await until(() => document.querySelector('[data-draft="restored"]'));
      if (
        Number(shiftInput().value) !== -13 ||
        document.querySelectorAll(".sf-range").length !== 2
      )
        throw Error("Draft restore");
      if (
        JSON.stringify((await call("song_open")).saved) !==
        JSON.stringify(view.saved)
      )
        throw Error("Draft changed choices");
      await clickLabel("Remove");
      await until(() => document.querySelectorAll(".sf-range").length === 1);
      await clickLabel("Discard draft");
      await clickLabel("Keep editing");
      await until(() => !document.querySelector("dialog[open]"));
      await clickLabel("Discard draft");
      await clickLabel("Discard");
      await until(() => document.querySelector('[data-draft="idle"]'));
      await log(
        "Draft shortcut, restore, cancel and discard preserved approvals",
      );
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
      for (const id of [
        "review",
        "ab",
        "wipe",
        "stack",
        "separate",
        "audition",
        "records",
      ]) {
        const control = finalFrame.contentDocument.getElementById(id);
        if (!control?.closest("[hidden]") || control.getClientRects().length)
          throw Error("Editing control on final playback: " + id);
      }
      const { review, delivery: out } = await call("song_open");
      const data = await call("song_data", {
        review,
        section: 1,
        release: out.release,
      });
      if (!out.verified || data.player.mode !== "final" || !data.audio)
        throw Error("delivery");
      await log("Live C/A delivery verified");
      await clickLabel("Back to session");
      await clickLabel("‹ Sessions");
      const folder = home + "/paper-v1/raw";
      const performanceFiles = {
        Drums: ["01 Kick", "02 Snare", "03 Overhead L", "04 Overhead R"],
        Guitar: ["05 Guitar DI", "06 Guitar Amp"],
        Bass: ["08 Bass DI", "09 Bass Amp"],
      };
      for (const [name, names] of Object.entries(performanceFiles)) {
        await until(() => document.querySelector(".library-title"));
        window.acceptFolder(folder);
        const inputs = await until(() => {
          const items = document.querySelectorAll(
            '.sf-instruments input[type="radio"]',
          );
          return (
            items.length === 3 &&
            [...items].every(
              (input) =>
                !input.closest("[inert]") && !input.matches(":disabled"),
            ) &&
            items
          );
        });
        if ([...inputs].some((i) => i.checked))
          throw Error("Preselected performance");
        const instrument = name.toLowerCase();
        const choose = [...inputs].find((i) => i.value === instrument);
        await until(() => {
          choose.focus();
          return document.activeElement === choose;
        });
        choose.click();
        const file = async (label) =>
          until(() =>
            [...document.querySelectorAll(".sf-name")]
              .find((el) => el.textContent.includes(label))
              ?.querySelector("input"),
          );
        const save = await until(() =>
          [...document.querySelectorAll("button")].find(
            (el) => el.innerText.trim() === "Save and analyze",
          ),
        );
        if (document.querySelector(".sf-track[data-picked]"))
          throw Error("Files selected automatically");
        for (const label of names) (await file(label)).click();
        const confirmation = await until(() =>
          document.querySelector(".sf-confirm input"),
        );
        if (!save.disabled && save.getAttribute("aria-disabled") !== "true")
          throw Error("Group without consent");
        confirmation.click();
        await until(
          () => !save.disabled && save.getAttribute("aria-disabled") !== "true",
        );
        const last = await file(names.at(-1));
        last.click();
        await wait(30);
        last.click();
        await wait(30);
        if (
          confirmation.checked ||
          document.querySelector(".sf-confirm input").checked
        )
          throw Error("Consent retained after membership change");
        document.querySelector(".sf-confirm input").click();
        if (document.documentElement.scrollWidth > innerWidth)
          throw Error("Import layout");
        await clickLabel("Save and analyze");
        await until(
          () =>
            document.querySelector(
              '[data-tab-value="analysis"][aria-selected=true]',
            ) && document.querySelector(".hit-row"),
        );
        document.querySelector('[data-tab-value="ai"]').click();
        const path = home + "/strings/" + name + ".baktune";
        const load = (action) => call(action, { project: path });
        const created = await load("open");
        const targets = created.microphones.map(
          (k) => created.tracks.find((t) => t.id === k).name,
        );
        if (
          created.instrument !== instrument ||
          targets.join() !== names.map((n) => n + ".wav").join()
        )
          throw Error(name + " group");
        await until(() => document.body.innerText.includes("Stop sharing"));
        if (Object.keys(await call("inbox")).length)
          throw Error("Previous session read the current proposal");
        const snapshot = await load("share_status");
        const inbox = await call("inbox", {
          project: path,
          token: snapshot.token,
        });
        if (
          snapshot.id !== created.id ||
          snapshot.project !== path ||
          snapshot.instrument !== instrument ||
          !snapshot.token ||
          inbox.id !== created.id
        )
          throw Error("Wrong sharing scope");
        await clickLabel("Stop sharing");
        await until(() => document.body.innerText.includes("Sharing stopped."));
        if (Object.keys(await load("share_status")).length)
          throw Error("Stopped project is still shared");
        (
          await until(() =>
            document.querySelector(
              ".tabs:not([inert]) [data-tab-value=analysis]",
            ),
          )
        ).click();
        await until(() => document.querySelector(".hit-row"));
        const measured = await load("analyze");
        const i = measured.candidates.findIndex(
          (c) =>
            c.bar === 1 &&
            c.beat === (instrument === "bass" ? 3 : 4) &&
            c.sub === "1" &&
            c.ms > 0,
        );
        if (i < 0 || !measured.cached) throw Error(name + " measured event");
        const candidateRows = () => document.querySelectorAll(".hit-row");
        while (candidateRows().length <= i) {
          const before = candidateRows().length;
          await clickLabel("More candidates");
          // The last page removes the button. Wait for the rendered rows
          // before looking for it again, even on a slow WebView.
          await until(() => candidateRows().length > before);
          await log(
            name + " candidates " + before + " → " + candidateRows().length,
          );
        }
        const useHit = await until(() =>
          candidateRows()[i]?.querySelector("button:not(:disabled)"),
        );
        useHit.click();
        await until(() =>
          document
            .querySelector(".sf-range")
            ?.innerText.includes("Detected start"),
        );
        await until(() => document.querySelector('[data-draft="saved"]'));
        const readDraft = () =>
          call("comparison_draft", { project: path, id: created.id });
        if (!Number.isInteger((await readDraft()).sections[0].sample))
          throw Error("Missing draft onset");
        await clickLabel("‹ Sessions");
        await until(() => document.querySelector(".library-title"));
        window.acceptFolder(path);
        await until(
          () =>
            document.querySelector('[data-draft="restored"]') &&
            document
              .querySelector(".sf-range")
              ?.innerText.includes("Detected start"),
        );
        await clickLabel("Prepare takes");
        const take = await until(() => document.querySelector(".live iframe"));
        if ((await readDraft()).sections.length)
          throw Error("Rendered draft was retained");
        const el = (q) => take.contentDocument?.querySelector(q);
        await until(
          () => el("#B") && !el("#done").disabled && !el("main").hidden,
        );
        if (
          (window.songHost.player.instrument ?? "drums") !== instrument ||
          window.songHost.read(1)?.approved
        )
          throw Error("Wrong take");
        el("#B").click();
        el("#done").click();
        // The host snapshot is updated before React commits the saved status
        // and enables navigation. Wait for both parts of the interaction.
        await until(
          () =>
            window.songHost.read(1)?.approved === "B" &&
            savedStatus("Choice saved"),
        );
        await clickLabel("Back to session");
        (
          await until(() =>
            document.querySelector(
              ".tabs:not([inert]) [data-tab-value=export]",
            ),
          )
        ).click();
        await clickLabel("Export in project");
        await until(() => document.body.innerText.includes(name + ".zip"));
        if (!(await load("song_open")).delivery?.verified)
          throw Error("Unverified final");
        await clickLabel("Listen to final");
        await until(
          () =>
            document
              .querySelector(".live iframe")
              ?.contentDocument?.querySelector("main")?.hidden === false &&
            window.songHost.player.mode === "final",
        );
        await clickLabel("Back to session");
        await clickLabel("‹ Sessions");
        await log(name + " project and approved export OK");
      }
      await until(() => document.querySelector(".library-title"));
      window.acceptFolder(project);
      await until(() => window.finishBakTune && shiftInput());
      await typeShift(-17);
      await log("Closing with an uncommitted number field");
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
      if (window.bakHome) {
        const before = frame.contentDocument;
        for (let trip = 0; trip < 2; trip++) {
          let returned = false;
          const resume = window.bakResume;
          window.bakResume = () => {
            resume();
            returned = true;
          };
          document.querySelector(".home-mark").click();
          await until(() => returned);
          window.bakResume = resume;
          if (
            frame.contentDocument !== before ||
            !el("#audition").textContent.includes("C")
          )
            throw Error("Home reset player");
        }
        await log("Single-window home and resume OK");
      }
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
      const guide = await until(() =>
        document.querySelector(".shortcut-dialog:modal"),
      );
      if (el("#guide").open || !guide.querySelector('[data-keys="Space"]'))
        throw Error("Help shortcut");
      guide.querySelector("button").click();
      await until(() => !guide.open);
      const view = (id) => {
        for (const key of ["stack", "separate", "wipe"])
          pressed("#" + key, key === id);
        if (el("#blade").hidden !== (id !== "wipe")) throw Error("View " + id);
      };
      view("stack");
      hit("#stack");
      view("separate");
      hit("#stack");
      hit("#separate");
      view("separate");
      hit("#wipe");
      view("wipe");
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
      hit("#separate");
      view("separate");
      hit("#stack");
      view("stack");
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
          volume.value = "12";
          volume.dispatchEvent(new w.Event("input", { bubbles: true }));
          if (
            el("#clickRead").textContent !== "+12 dB" ||
            volume.getAttribute("aria-valuetext") !== "+12 dB"
          )
            throw Error("Metronome boost unavailable");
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
          // check_audio.py compares against the 48 kHz fixture sample for
          // sample, even on Macs whose current output device runs at 44.1 kHz.
          super({ sampleRate: 48000 });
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
      const clickLevel = el("#clickVolume");
      clickLevel.value = "6";
      clickLevel.dispatchEvent(new w.Event("input", { bubbles: true }));
      await log("mix boost " + ctx.currentTime);
      await wait(900);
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
      if (
        starts !== initial ||
        samples.length === 0 ||
        ctx.state !== "running" ||
        ctx.currentTime < 4 ||
        el("#loop").getAttribute("aria-pressed") !== "true"
      )
        throw Error("audio continuity");
      hit("#toolPlay");
      if (verifyPlayback("재생") !== playPath)
        throw Error("Play icon not restored");
      await log("Playback icons synchronized");
      await until(() => ctx.state === "suspended");
      const pausedAt = ctx.currentTime;
      await wait(120);
      if (ctx.currentTime !== pausedAt)
        throw Error("Paused audio clock advanced");
      tap.onaudioprocess = null;
      tap.disconnect();
      hit("#play");
      await until(() => ctx.state === "running" && ctx.currentTime > pausedAt);
      hit("#play");
      await until(() => ctx.state === "suspended");
      await log("Audio suspended and resumed");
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
    if (home) await invoke("close_probe");
  } catch (e) {
    const frame = document.querySelector(".live iframe");
    const doc = frame?.contentDocument;
    if (frame) {
      await log(
        "Frame " +
          JSON.stringify({
            src: frame.getAttribute("src"),
            ready: doc?.readyState,
            loaded: !!frame.contentWindow?.info,
            mainHidden: doc?.querySelector("main")?.hidden,
            disabled: doc?.querySelector("#done")?.disabled,
            retry: doc?.querySelector("#retry")?.hidden === false,
            text: doc?.body?.innerText.slice(0, 230),
          }),
      );
    }
    await log(
      "ERROR " + e + " " + e.stack + document.body.innerText.slice(0, 350),
    );
  }
})();
