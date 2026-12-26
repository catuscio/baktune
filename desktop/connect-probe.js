// Injected only by the setup probe, with isolated app detection and copy handlers.
(async () => {
  if (window !== top || window.probing) return;
  window.probing = true;
  const initial = window.bakLanguage;
  const root = document.documentElement;
  const get = (selector) => document.querySelector(selector);
  const all = (selector) => Array.from(document.querySelectorAll(selector));
  const labeled = (b, text) =>
    b?.innerText.includes(text) ||
    b?.getAttribute("aria-label")?.includes(text);
  const has = (selector, text) => labeled(get(selector), text);
  const disabled = ':disabled, [aria-disabled="true"], [aria-busy="true"]';
  const check = (condition, reason) => {
    if (!condition) throw Error(reason);
  };

  // Hidden WebKit windows can throttle timers. Bound each transition
  // independently, plus a wall-clock cap for the entire two-surface tour.
  const deadline = performance.now() + 75_000;
  function until(step, ready) {
    const remaining = Math.min(15_000, deadline - performance.now());
    check(remaining > 0, "Timeout at " + step);
    const current = ready();
    if (current) return current;
    return new Promise((resolve, reject) => {
      const observer = new MutationObserver(() => {
        const result = ready();
        if (!result) return;
        observer.disconnect();
        clearTimeout(timer);
        resolve(result);
      });
      const timer = setTimeout(() => {
        observer.disconnect();
        reject(Error("Timeout waiting for " + step));
      }, remaining);
      observer.observe(root, {
        subtree: true,
        attributes: true,
        childList: true,
        characterData: true,
      });
    });
  }
  async function press(selector, label) {
    const button = await until(label, () =>
      all(selector).find((b) => labeled(b, label) && !b.matches(disabled)),
    );
    button.click();
  }
  async function language(lang) {
    if (root.lang === lang) return;
    if (!get('.orb-control > button[aria-expanded="true"]'))
      get(".orb-control > button").click();
    await until("settings", () =>
      get(".orb-menu:not([inert]) .display-options"),
    );
    await press(
      ".display-options button",
      lang === "en" ? "English" : "한국어",
    );
    await until(lang + " locale", () => root.lang === lang);
    get(".orb-control > button").click();
    await until(
      "home",
      () =>
        !get(".start[inert]") &&
        has("blockquote", "BakTune") &&
        get(".clients button:not(:disabled)"),
    );
  }
  function inView(selector, label) {
    const target = label ? selector + " [" + label + "]" : selector;
    const element = label
      ? all(selector).find((button) => labeled(button, label))
      : get(selector);
    check(element, target + " not found");
    const rect = element.getBoundingClientRect();
    check(
      document.body.scrollWidth <= innerWidth &&
        root.scrollWidth <= innerWidth &&
        rect.width > 0 &&
        rect.height > 0 &&
        rect.bottom <= innerHeight,
      target + " outside viewport",
    );
  }

  const capture = async (name) => {
    get(".orb-menu")
      ?.getAnimations()
      .forEach((animation) => animation.finish());
    await new Promise((resolve) => setTimeout(resolve, 250));
    if (get("blockquote")) {
      const lines = all("blockquote > span");
      check(
        lines.length === 2 &&
          lines.every(
            (line) =>
              line.offsetHeight <=
              Math.ceil(parseFloat(getComputedStyle(line).lineHeight)),
          ),
        "Wrap in prompt " + name,
      );
    }
    for (const button of all("main button")) {
      if (button.matches(disabled)) continue;
      const style = getComputedStyle(button);
      check(
        style.color === getComputedStyle(document.body).color,
        "Button inherits wrong theme in " + name + ": " + style.color,
      );
      check(Number(style.opacity) > 0.9, "Button remains dim in " + name);
    }
    await window.__TAURI__.core.invoke("snapshot", { name });
  };
  let message;
  try {
    check(initial === "ko" || initial === "en", "locale");
    await until(
      "setup",
      () =>
        root.lang === initial &&
        has("blockquote", "BakTune") &&
        get(".clients button:not(:disabled)"),
    );
    check(
      all(".clients .client-mark path").length === 2 &&
        !get("input") &&
        !get("textarea"),
      "two branded destinations only",
    );
    check(!get("blockquote").textContent.includes("/Users/"), "private prompt");
    inView(".clients");
    inView(".caption");
    inView(".session-launch");
    const choices = all(".session-launch button");
    check(choices.length === 2, "Both session routes");
    for (const label of initial === "ko"
      ? ["최근 작업 이어하기", "프로젝트 열기"]
      : ["Resume latest", "Open project"]) {
      await press(".session-launch button", label);
      await until("session action complete", () =>
        choices.every((button) => !button.matches(disabled)),
      );
      check(!get(".session-launch + [role=status]"), "Session route " + label);
    }
    inView(".repository button");
    const repository = get(".repository button");
    const mark = get(".repository svg").getBoundingClientRect();
    check(
      labeled(
        repository,
        initial === "ko" ? "GitHub에서 박튠 보기" : "Open BakTune on GitHub",
      ) &&
        Math.abs(mark.left + mark.width / 2 - innerWidth / 2) < 2 &&
        mark.top > get(".caption").getBoundingClientRect().bottom &&
        innerHeight - mark.bottom < 72,
      "Localized repository link, centered at the bottom",
    );
    repository.focus();
    check(
      document.activeElement === repository,
      "Repository button keyboard access",
    );
    repository.click();
    await until("repository opened", () => !repository.matches(disabled));
    check(
      !get(".repository [role=alert]") && !get(".feedback progress"),
      "Repository stays on start screen",
    );
    check(!get("summary") && !get(".terminal"), "no setup disclosure");
    const hero = get(".start").getBoundingClientRect();
    check(
      Math.abs(hero.top + hero.height / 2 - innerHeight / 2) < 3 &&
        getComputedStyle(get("h1")).textAlign === "center",
      "centered hero",
    );
    check(
      !get(".request button").innerText.trim() &&
        !get(".start>p:not(.caption)"),
      "minimal start",
    );
    check(
      all(".orb-control > button").length === 1 &&
        !!get("header .home-mark") &&
        has(
          "header .packs-launch",
          initial === "ko" ? "추가 팩 다운로드" : "Download packs",
        ),
      "single settings icon",
    );
    function checkBadge() {
      const box = (selector) => get(selector).getBoundingClientRect();
      const button = box(".orb-control > button");
      const sphere = box('.session-orb[data-mode="compact"]');
      const gear = box(".orb-control > button svg");
      check(
        button.width >= 40 &&
          sphere.width === 30 &&
          Math.abs(sphere.x + 15 - button.x - button.width / 2) < 1 &&
          gear.width <= 17 &&
          gear.x > sphere.x + 12 &&
          gear.y > sphere.y + 12 &&
          gear.right <= button.right + 1 &&
          gear.bottom <= button.bottom + 1,
        "Settings badge placement " + JSON.stringify([button, sphere, gear]),
      );
    }
    checkBadge();
    const startup = initial === "en" ? "ocean" : "citrus";
    const logo = () => {
      const mark = get("header .home-symbol");
      const style = getComputedStyle(mark);
      check(
        mark.offsetWidth === 40 &&
          mark.offsetHeight === 40 &&
          style.webkitMaskRepeat === "no-repeat" &&
          style.webkitMaskSize === "60px 60px",
        "Single centered logo",
      );
      return style.backgroundColor;
    };
    const initialMark = logo();
    check(
      get(".session-orb").dataset.palette === startup,
      "Orb uses the saved color or default Yuja",
    );
    await capture("home-missing");
    async function inspectPacks(fromSettings) {
      const ko = initial === "ko";
      const trigger = fromSettings ? ".packs-settings button" : ".packs-launch";
      const button = get(trigger);
      check(
        button?.getAttribute("aria-haspopup") === "dialog",
        "Pack dialog control",
      );
      button.focus();
      check(document.activeElement === button, "Pack keyboard access");
      button.click();
      const modal = await until("pack list", () =>
        get(".packs-dialog:modal .pack-body:has([data-pack=drums])"),
      );
      const dialog = modal.closest("dialog");
      dialog.getAnimations().forEach((animation) => animation.finish());
      check(
        !get(".orb-menu:not([inert])"),
        "Pack dialog is the only open surface",
      );
      check(
        all(".pack-row").length === 7 &&
          dialog.innerText.includes(
            ko ? "선택 분석 팩" : "Optional analysis packs",
          ),
        "Localized pack list",
      );
      const published = ["runtime", "small", "full", "guitar"];
      if (get(".pack-row button")) {
        for (const name of published) {
          const buttons = all(`[data-pack="${name}"] button`);
          check(
            buttons.length === 2 &&
              labeled(buttons[0], ko ? "다운로드" : "Download") &&
              labeled(buttons[1], ko ? "가져오기" : "Import"),
            "Per-file choices " + name,
          );
        }
        const drumButtons = all("[data-pack=drums] button");
        check(
          drumButtons.length === 1 &&
            labeled(drumButtons[0], ko ? "가져오기" : "Import"),
          "Only import for unpublished pack",
        );
      } else {
        check(dialog.innerText.includes("Apple"), "Unsupported platform");
      }
      check(
        ["bass", "ensemble"].every((k) =>
          get(`[data-pack="${k}"] button`).matches(disabled),
        ),
        "Modes require files",
      );
      inView(".packs-dialog");
      check(modal.scrollWidth <= modal.clientWidth, "No pack clipping");
      await capture(fromSettings ? "packs-alternate" : "packs");
      modal.scrollTop = modal.scrollHeight;
      inView("[data-pack=bass] button");
      if (!fromSettings) await capture("pack-modes");
      dialog.querySelector(".pack-heading button").click();
      await until("packs closed", () => !get(".packs-dialog:modal"));
      check(
        document.activeElement ===
          get(fromSettings ? ".orb-control > button" : trigger),
        "Return to pack opener",
      );
    }
    await inspectPacks(false);
    get(".orb-control > button").click();
    const theme = await until("preferences", () =>
      get(".display-options button"),
    );
    const palettes =
      initial === "en"
        ? ["Jebikkot", "Bombit", "Noeul", "Yuja", "Bada"]
        : ["제비꽃", "봄빛", "노을", "유자", "바다"];
    const paletteButtons = () =>
      all(".orb-menu:not([inert]) .orb-choices button");
    const selected = () =>
      paletteButtons().find((b) => b.getAttribute("aria-pressed") === "true");
    check(
      all(".orb-choices button").length === palettes.length &&
        palettes.every((label, index) =>
          labeled(all(".orb-choices button")[index], label),
        ) &&
        labeled(selected(), palettes[initial === "en" ? 4 : 3]),
      "Localized orb labels and saved palette",
    );
    async function choose(index) {
      const button = await until("enabled palette " + index, () => {
        const candidate = paletteButtons()[index];
        return candidate && !candidate.matches(disabled) && candidate;
      });
      const originalMark = logo();
      button.focus();
      check(document.activeElement === button, "Palette keyboard focus");
      button.click();
      await until(
        "palette " + index,
        () => selected() && selected() === paletteButtons()[index],
      );
      check(
        logo() === originalMark &&
          get(".session-orb").dataset.palette ===
            ["lilac", "sorbet", "sunset", "citrus", "ocean"][index],
        "Changing the orb preserves the original header logo",
      );
      check(
        all('.orb-choices [aria-pressed="true"]').length === 1,
        "One palette",
      );
    }
    await until("open settings", () =>
      get('.orb-control > button[aria-expanded="true"]'),
    );
    checkBadge();
    await capture("settings");
    inView(".settings-panel button", initial === "en" ? "Remove…" : "제거…");
    const before = root.dataset.theme;
    theme.focus();
    check(document.activeElement === theme, "theme keyboard focus");
    theme.click();
    await until("theme", () => root.dataset.theme !== before);
    check(logo() !== initialMark, "Header logo follows light and dark mode");
    await choose(2);
    await capture("settings-alternate");
    await press(
      ".preference-actions > button",
      initial === "en" ? "Shortcuts" : "단축키",
    );
    const sheet = await until("shortcut dialog", () =>
      get(".shortcut-dialog:modal"),
    );
    check(
      sheet.innerText.includes(
        initial === "en" ? "Save comparison draft" : "비교안 초안 저장",
      ) &&
        sheet.querySelectorAll("kbd").length > 20 &&
        !get(".orb-menu:not([inert])"),
      "Localized keyboard shortcuts",
    );
    // A hidden WKWebView can suspend the first frame of a CSS entrance.
    sheet.getAnimations().forEach((animation) => animation.finish());
    await capture("shortcuts");
    check(
      getComputedStyle(sheet).opacity === "1",
      "Shortcut dialog is visible",
    );
    inView(".shortcut-dialog");
    const body = sheet.querySelector(".shortcut-content");
    check(
      body.scrollWidth <= body.clientWidth &&
        body.scrollHeight <= body.clientHeight,
      "Shortcut sheet fits",
    );
    const expand = sheet.querySelector(".shortcut-more button");
    expand.click();
    await until("editing keys", () =>
      sheet.querySelector(".shortcut-extra [data-keys='meta+Z|shift+meta+Z']"),
    );
    check(
      body.scrollWidth <= body.clientWidth &&
        sheet.innerText.includes(initial === "en" ? "Select all" : "전체 선택"),
      "Localized editing and navigation shortcuts fit",
    );
    await capture("shortcuts-more");
    expand.click();
    await until("editing keys hidden", () => !get(".shortcut-extra"));
    sheet.querySelector("button").click();
    await until("shortcuts closed", () => !get(".shortcut-dialog:modal"));
    get(".orb-control > button").click();
    await until("settings reopened", selected);
    await inspectPacks(true);
    get(".orb-control > button").click();
    await until("settings after packs", selected);
    await choose(0);
    get(".orb-control > button").click();
    await until("home", () => get(".start:not([inert]) .request"));
    await language("en");
    await until("missing app", () =>
      has(".clients", "Download Claude for Mac"),
    );
    await press(".request button", "Copy request");
    await until("copied", () => has(".request button", "Copied"));
    await press(".clients button", "Download Claude");
    await until("download", () =>
      has(".feedback", "Install Claude in Applications"),
    );
    window.dispatchEvent(new Event("focus"));
    await until("redetect", () => has(".clients", "Start with Claude"));
    await new Promise((resolve) => setTimeout(resolve, 120));
    check(
      !has(".feedback", "Applications"),
      "Stale download hint: " +
        get(".feedback").textContent +
        " / " +
        get(".clients").textContent,
    );
    await language(initial);
    await capture("home-alternate");
    get(".orb-control > button").click();
    (await until("settings", () => get(".display-options button"))).click();
    await until("theme restored", () => root.dataset.theme === before);
    get(".orb-control > button").click();
    await until("back", () => get(".start:not([inert]) .request"));
    await capture("home");
    await language("en");
    check(has("blockquote", "suggest next steps"), "English invitation");
    await press(".clients button", "Start with Claude");
    await until("claude", () => has(".feedback", "draft in Claude"));
    check(!has(".feedback", "player is open"), "No false success");
    await language("ko");
    await until("ko", () => has("blockquote", "폴더 선택"));
    check(has("blockquote", "다음 작업을 제안"), "Korean invitation");
    await press(".request button", "요청 복사");
    await until("복사", () => has(".request button", "복사됨"));
    await press(".clients button", "ChatGPT로 시작");
    await until("handoff", () => has(".feedback", "ChatGPT에서"));
    inView(".feedback");
    await press(".orb-control > button", "설정");
    await until(
      "settings",
      () =>
        has(".settings-panel h2", "설정") &&
        get(".settings-panel .terminal button"),
    );
    await press(".terminal button", "Claude Code");
    await until("terminal", () => has(".feedback", "새 세션"));
    await press("header button", "돌아가기");
    await until(
      "leaving settings",
      () => get(".request") && !get(".display-options"),
    );
    await language(initial);
    await until("back", () => has("blockquote", "BakTune"));
    inView(".request");
    async function stage(name) {
      await window.__TAURI__.core.invoke("setup_report", {
        message: "STAGE " + name,
      });
      window.dispatchEvent(new Event("focus"));
      if (name === "finish") return;
      if (name === "disconnect") {
        await until(
          "disconnected",
          () => get(".request") && !get(".conversation"),
        );
        return;
      }
      await until(name, () => get(".conversation")?.dataset.stage === name);
      check(!get(".repository"), "Repository link only on start");
      const index = {
        tempo: 0,
        recordings: 1,
        setup: 2,
        player: 2,
        analyzing: 3,
        interrupted: 3,
        measured: 3,
        shared: 3,
        proposed: 4,
        preparing: 4,
        preview: 4,
        comparison_stopped: 4,
        comparison: 4,
      }[name];
      const steps = all(".conversation li");
      check(
        steps.length === 5 &&
          steps[index]?.getAttribute("aria-current") === "step" &&
          all('.conversation [aria-current="step"]').length === 1,
        "Current stage " + name,
      );
      const orb = get('.session-orb[aria-hidden="true"]');
      orb.getAnimations().forEach((animation) => animation.finish());
      get(".start")
        .getAnimations()
        .forEach((animation) => animation.finish());
      const box = orb.getBoundingClientRect();
      check(
        Math.abs(box.top + box.height / 2 - innerHeight / 2) < 2 &&
          Math.abs(box.left + box.width / 2 - innerWidth / 2) < 2 &&
          Math.abs(box.width - box.height) < 1,
        "Centered orb " + name,
      );
      check(
        orb.dataset.mode ===
          (["interrupted", "comparison_stopped"].includes(name)
            ? "interrupted"
            : "ready") &&
          orb.dataset.pace ===
            (["tempo", "analyzing", "preparing"].includes(name)
              ? "working"
              : "idle"),
        "Orb placement and pace " + name,
      );
      check(
        get(".session-hint").getBoundingClientRect().bottom <=
          get(".conversation ol").getBoundingClientRect().top,
        "No hint overlap",
      );
      check(
        !get(".conversation").innerText.match(
          /AI와 작업 중|Working with your assistant/,
        ),
        "Only the stage heading",
      );
      check(get('.conversation [role="status"]')?.innerText, "Live status");
      check(
        !get(".request") && !get("main").innerText.includes("private song"),
        "Private activity",
      );
      inView(".conversation button");
    }
    // CI WebViews may lack a GPU. On a capable machine a shader failure must
    // still fail this probe, even when the CSS fallback is visible.
    const gpu = Boolean(document.createElement("canvas").getContext("webgl2"));
    const orbSelector = gpu
      ? 'canvas[data-renderer="webgl2"]'
      : "canvas + span";
    // A hidden WKWebView skips painting. Exercise the visible path without
    // bringing the automated window to the front.
    function paintOrb() {
      if (!document.hidden) return;
      Object.defineProperty(document, "hidden", {
        configurable: true,
        value: false,
      });
      document.dispatchEvent(new Event("visibilitychange"));
    }
    paintOrb();
    const compact = get(".session-orb canvas");
    await stage("tempo");
    await until("Orb renderer", () => get(".session-orb " + orbSelector));
    Reflect.deleteProperty(document, "hidden");
    document.dispatchEvent(new Event("visibilitychange"));
    const canvas = get(".session-orb canvas");
    check(compact === canvas, "Preserve the orb when expanding");
    await capture("tempo");
    await stage("recordings");
    check(
      canvas === get(".session-orb canvas"),
      "Reuse renderer across stages",
    );
    await capture("recordings");
    const back = get(".conversation button");
    back.focus();
    check(document.activeElement === back, "Progress keyboard focus");
    back.click();
    const resume = await until("resume", () => get(".start > button"));
    get(".session-orb")
      .getAnimations()
      .forEach((animation) => animation.finish());
    check(canvas === get(".session-orb canvas"), "Preserve the orb on return");
    checkBadge();
    resume.click();
    await until("recordings restored", () => get(".conversation"));
    get(".orb-control > button").click();
    await until("fallback settings", selected);
    const gl = canvas.getContext("webgl2");
    const program = gl?.getParameter(gl.CURRENT_PROGRAM);
    await choose(1);
    get(".orb-control > button").click();
    await until("fallback session", () => get(".conversation"));
    check(
      !gl || (program && gl.getParameter(gl.CURRENT_PROGRAM) === program),
      "Palette switches should reuse the shader",
    );
    const loss = gl?.getExtension("WEBGL_lose_context");
    if (loss) loss.loseContext();
    else if (gl)
      canvas.dispatchEvent(new Event("webglcontextlost", { cancelable: true }));
    await until("WebGL fallback", () => !canvas.dataset.renderer);
    const fallback = get(".session-orb > span");
    check(
      fallback.offsetWidth > 0 &&
        getComputedStyle(fallback).backgroundImage.includes("gradient"),
      "No WebGL fallback",
    );
    await capture("fallback");
    paintOrb();
    if (loss) loss.restoreContext();
    else if (gl) canvas.dispatchEvent(new Event("webglcontextrestored"));
    await until("Orb restored", () => get(".session-orb " + orbSelector));
    Reflect.deleteProperty(document, "hidden");
    document.dispatchEvent(new Event("visibilitychange"));
    async function switchPalette(index, key) {
      get(".orb-control > button").click();
      await until("session settings", selected);
      await choose(index);
      get(".orb-control > button").click();
      await until("session palette " + key, () =>
        get(`.session-orb[data-palette="${key}"] ${orbSelector}`),
      );
    }
    await switchPalette(0, "lilac");
    await stage("setup");
    await capture("setup");
    await stage("player");
    await capture("player");
    await stage("analyzing");
    await capture("analyzing");
    for (const [index, key] of [
      "sorbet",
      "sunset",
      "citrus",
      "ocean",
    ].entries()) {
      await switchPalette(index + 1, key);
      await capture("orb-" + key);
    }
    await stage("interrupted");
    await capture("interrupted");
    await stage("measured");
    await capture("measured");
    await stage("shared");
    await capture("shared");
    for (const step of [
      "proposed",
      "preparing",
      "comparison_stopped",
      "preview",
    ]) {
      await stage(step);
      await capture(step.replace("_", "-"));
    }
    await stage("comparison");
    await capture("comparison");
    get("header .home-mark").click();
    await until("logo opens home", () => get(".clients"));
    await press(
      ".start > button",
      initial === "en" ? "View session progress" : "작업 현황 보기",
    );
    await until("session restored", () => get(".conversation"));
    await press("header button", initial === "en" ? "Settings" : "설정");
    (
      await until("theme during session", () => get(".display-options button"))
    ).click();
    await until("session theme", () => root.dataset.theme !== before);
    get(".orb-control > button").click();
    await until("comparison restored", () => get(".conversation"));
    await capture("comparison-alternate");
    await stage("disconnect");
    await stage("finish");
    message = `PASS ${initial} ${innerWidth}x${innerHeight} setup, five stages, centered ${gpu ? "WebGL" : "CSS"} orb, fallback and palettes`;
  } catch (error) {
    const reason = error instanceof Error ? error.message : String(error);
    message = "FAIL " + initial + " " + reason;
    if (reason.includes("Timeout"))
      message +=
        " in " +
        get("h1")?.innerText +
        " · " +
        get(".orb-control > button")?.getAttribute("aria-label") +
        " · " +
        get(".feedback")?.innerText;
  }
  await window.__TAURI__.core.invoke("setup_report", { message });
})();
