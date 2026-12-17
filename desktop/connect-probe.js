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

  // WebKit can suspend animation frames in a hidden window. Observe React's
  // commits directly and share one deadline across every step of the probe.
  const deadline = performance.now() + 20_000;
  function until(step, ready) {
    const remaining = deadline - performance.now();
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
    if (!get(".preferences")) get("header button").click();
    await until("settings", () => get(".preferences"));
    await press(".preferences button", lang === "en" ? "English" : "한국어");
    await until(lang + " locale", () => root.lang === lang);
    get("header button").click();
    await until(
      "home",
      () =>
        has("blockquote", "BakTune") && get(".clients button:not(:disabled)"),
    );
  }
  function inView(selector) {
    const rect = get(selector).getBoundingClientRect();
    check(
      document.body.scrollWidth <= innerWidth &&
        root.scrollWidth <= innerWidth &&
        rect.width > 0 &&
        rect.height > 0 &&
        rect.bottom <= innerHeight,
      selector + " outside viewport",
    );
  }

  const capture = async (name) => {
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
      all("header button").length === 1 && !get("header").innerText.trim(),
      "single settings icon",
    );
    await capture("home-missing");
    get("header button").click();
    const theme = await until("preferences", () => get(".preferences button"));
    await capture("settings");
    const before = root.dataset.theme;
    theme.focus();
    check(document.activeElement === theme, "theme keyboard focus");
    theme.click();
    await until("theme", () => root.dataset.theme !== before);
    await capture("settings-alternate");
    get("header button").click();
    await until("home", () => get(".request"));
    await language("en");
    await until("missing app", () =>
      has(".clients", "Download Claude for Mac"),
    );
    await press(".request button", "Copy request");
    await until("copied", () => has(".request button", "Copied"));
    await press(".clients button", "Download Claude");
    await until("download", () => has(".feedback", "Applications"));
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
    get("header button").click();
    (await until("settings", () => get(".preferences button"))).click();
    await until("theme restored", () => root.dataset.theme === before);
    get("header button").click();
    await until("back", () => get(".request"));
    await capture("home");
    await language("en");
    await press(".clients button", "Start with Claude");
    await until("claude", () => has(".feedback", "draft in Claude"));
    check(!has(".feedback", "player is open"), "No false success");
    await language("ko");
    await until("ko", () => has("blockquote", "폴더 선택"));
    await press(".request button", "요청 복사");
    await until("복사", () => has(".request button", "복사됨"));
    await press(".clients button", "ChatGPT로 시작");
    await until("handoff", () => has(".feedback", "ChatGPT에서"));
    inView(".feedback");
    await press("header button", "설정");
    await until(
      "settings",
      () => has("h1", "설정") && all(".manage-row").length === 4,
    );
    await press(".terminal button", "Claude Code");
    await until("terminal", () => has(".feedback", "새 세션"));
    await press("header button", "돌아가기");
    await language(initial);
    await until("back", () => has("blockquote", "BakTune"));
    inView(".request");
    message = `PASS ${initial} ${innerWidth}x${innerHeight} logos, prompt, copy, download, focus detection, terminal and settings`;
  } catch (error) {
    message = "FAIL " + initial + " " + error.message;
  }
  await window.__TAURI__.core.invoke("setup_report", { message });
})();
