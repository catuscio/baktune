// Only injected into the visible setup probe with a disposable test home.
// Use the same status reader and real React view as the automated probe.
window.addEventListener("keydown", async (event) => {
  if (
    event.repeat ||
    event.metaKey ||
    event.ctrlKey ||
    event.altKey ||
    document.querySelector(".orb-menu,dialog:modal")
  )
    return;
  const space = event.code === "Space" && !event.target.closest("button");
  if (space) {
    event.preventDefault();
    const toggle = document.querySelector(
      ".conversation button, .start > button",
    );
    if (toggle) {
      toggle.click();
      return;
    }
  }
  const stage = space
    ? "analyzing"
    : ["tempo", "recordings", "setup", "analyzing", "comparison"][
        Number(event.key) - 1
      ];
  if (!stage) return;
  await window.__TAURI__.core.invoke("setup_report", {
    message: "STAGE " + stage,
  });
  window.dispatchEvent(new Event("focus"));
  document.querySelector(".start > button")?.click();
});
