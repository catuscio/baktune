// Injected only by the setup probe, with isolated folder and copy handlers.
(async () => {
  if (window !== top || window.probing) return;
  window.probing = true;
  const initial = window.bakLanguage;
  const root = document.documentElement;
  const get = (selector) => document.querySelector(selector);
  const all = (selector) => Array.from(document.querySelectorAll(selector));
  const has = (selector, text) => get(selector)?.innerText.includes(text);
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
      all(selector).find(
        (b) => b.innerText.includes(label) && !b.matches(disabled),
      ),
    );
    button.click();
  }
  async function language(lang) {
    if (root.lang !== lang)
      await press("header button", lang === "en" ? "English" : "한국어");
    await until(lang + " locale", () => root.lang === lang);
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

  let message;
  try {
    check(initial === "ko" || initial === "en", "Missing startup locale");
    await until(
      initial + " setup",
      () =>
        root.lang === initial &&
        root.dataset.theme &&
        has(
          "h1",
          initial === "en" ? "Which AI do you use?" : "어떤 AI와 작업할까요?",
        ),
    );
    await language("ko");
    const clients = 'input[type="checkbox"]';
    const selected = () => get('input[type="radio"]:checked')?.value;
    check(
      has("h1", "어떤 AI와 작업할까요?") &&
        all('input[type="radio"]').length === 2 &&
        selected() === "folder" &&
        all(clients).length === 3 &&
        !get(clients + ":checked") &&
        get("footer button").matches(disabled),
      "Korean setup defaults",
    );
    const dark = root.dataset.theme === "dark";
    await press("header button", dark ? "밝게" : "어둡게");
    await until(
      "theme toggle",
      () => root.dataset.theme === (dark ? "light" : "dark"),
    );
    await language("en");
    check(has("h1", "Which AI do you use?"), "English setup");
    get(clients).click();
    await until(
      "client selection",
      () => !get("footer button").matches(disabled),
    );
    inView("footer button");
    const primary = getComputedStyle(get("footer button"));
    check(
      primary.color !== primary.backgroundColor &&
        primary.backgroundColor !== "rgba(0, 0, 0, 0)",
      "Invisible primary action",
    );

    await press("footer button", "Select folder");
    await until(
      "empty folder retry",
      () =>
        has('footer [role="alert"]', "No WAV files found") &&
        has("footer button", "Choose another folder"),
    );
    check(all(clients + ":checked").length === 1, "Lost client on retry");
    for (const box of all(clients + ":not(:checked)")) box.click();
    await until("all clients", () => all(clients + ":checked").length === 3);
    await press("footer button", "Select folder");
    await until("recording handoff", () => get(".result .request"));
    check(
      has(".selection bdi", "Paper Lanterns") &&
        has(".selection span", "WAV files · 3") &&
        has(".warning", "24-bit") &&
        has(".terminal", "/mcp") &&
        all(".result dt").length === 3 &&
        has("blockquote", "Wait before editing."),
      "Recording details",
    );
    inView(".result > button");
    await press(".request button", "Copy request");
    await until("English copy", () => has(".request button", "Copied"));
    await language("ko");
    check(has("blockquote", "아직 편집하지 마."), "Korean request");
    await press(".request button", "요청 복사");
    await until("Korean copy", () => has(".request button", "복사됨"));
    get(".selection bdi").textContent = "한글로된긴곡이름".repeat(24);
    inView(".request button");

    await language("en");
    await press(".result > button", "Back to setup");
    await until(
      "retained clients",
      () => all(clients + ":checked").length === 3,
    );
    for (const box of all(clients).slice(1)) box.click();
    await until("one client", () => all(clients + ":checked").length === 1);

    // Inspect both management choices without submitting either one.
    await press("header button", "Manage");
    await until("manage", () => has("h1", "Manage BakTune"));
    check(
      selected() === "update" && has("footer button", "Continue"),
      "Update",
    );
    get('input[value="remove"]').click();
    await until("removal review", () => has("footer button", "Review removal"));
    await press("header button", "Connect");
    await until("return to setup", () => selected() === "folder");
    get('input[value="demo"]').click();
    await press("footer button", "Connect example");
    await until("example handoff", () => get(".result .request"));
    check(
      has("h1", "Settings saved") &&
        !has(".result", "Player connection verified") &&
        has("blockquote", "Open the BakTune example") &&
        all(".result dt").length === 1 &&
        !get(".warning"),
      "Unverified example connection",
    );
    await press(".result > button", "Back to setup");
    await until("example selection", () => selected() === "demo");
    get('input[value="folder"]').click();
    await until("folder selection", () =>
      has("footer button", "Select folder"),
    );
    await language(initial);
    inView("footer");
    message = `PASS ${initial} ${innerWidth}x${innerHeight} theme, clients, folder retry, 3 WAVs, EN/KO copy, management, unverified example`;
  } catch (error) {
    message = "FAIL " + initial + " " + error.message;
  }
  await window.__TAURI__.core.invoke("setup_report", { message });
})();
