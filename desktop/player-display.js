// Runs once inside the trusted desktop player, before any song content is added.
// Retain only template text and attribute nodes. Never scan user text on a switch.
let localeStrings;
window.bakDisplay = (() => {
  const host = parent.document.documentElement;
  const root = document.documentElement;
  // Audio decoding can outlast iframe load. Stop as soon as playback is
  // ready or a retry is offered, even if the user switches sections early.
  const busy = window.bakHost?.loading;
  if (busy) {
    const loading = document.getElementById("loading");
    const retry = document.getElementById("retry");
    const observer = new MutationObserver(() => {
      if (loading.hidden || !retry.hidden) finish();
    });
    function finish() {
      observer.disconnect();
      window.removeEventListener("pagehide", finish);
      busy(false);
    }
    busy(true);
    observer.observe(loading, { attributeFilter: ["hidden"], subtree: true });
    window.addEventListener("pagehide", finish);
  }
  const bindings = [];
  function bind(node) {
    const match = node.nodeValue.match(/^\{\{([^}]+)\}\}$/);
    if (match) bindings.push([node, match[1]]);
  }
  const text = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (text.nextNode()) {
    if (text.currentNode.parentElement.tagName !== "SCRIPT")
      bind(text.currentNode);
  }
  for (const el of document.querySelectorAll("[aria-label], [title]")) {
    for (const name of ["aria-label", "title"]) {
      const attr = el.getAttributeNode(name);
      if (attr) bind(attr);
    }
  }
  function sync() {
    const lang = host.lang === "ko" ? "ko" : "en";
    const changed = root.lang !== lang;
    root.dataset.theme = host.dataset.theme === "light" ? "light" : "dark";
    const pair = host.dataset.waveColors;
    if (/^#[\da-f]{6} #[\da-f]{6}$/i.test(pair)) {
      const [original, edit] = pair.split(" ");
      root.style.setProperty("--original", original);
      root.style.setProperty("--edit", edit);
    }
    if (changed) {
      root.lang = lang;
      localeStrings = languages[lang];
      for (const [node, key] of bindings)
        node.nodeValue = localeStrings[key] ?? key;
    }
    return changed;
  }
  sync();
  return {
    shortcuts: () => parent.dispatchEvent(new Event("baktune-shortcuts")),
    section: (id) => exampleLabels[root.lang]?.[id],
    observe(update) {
      const observer = new MutationObserver(() => update(sync()));
      observer.observe(host, {
        attributeFilter: ["lang", "data-theme", "data-wave-colors"],
      });
      window.addEventListener("pagehide", () => observer.disconnect(), {
        once: true,
      });
    },
  };
})();
