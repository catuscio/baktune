// Mounted inside the waveform scope. Annotations never change rendered audio.
const evidence = info.evidence;
const division = evidence?.division ?? 16;
const annotationKey = (i) => storage + ":performance:" + i;
function setupPerformance() {
  if (!evidence) return;
  const pane = $("#performance");
  pane.hidden = false;
  const wording = (en, kr) => ko ? kr : en;
  const legend = document.createElement("small");
  legend.textContent = [
    evidence.phrase,
    wording("Candidates ", "자동 후보 ") + evidence.candidates.length,
    (evidence.reviewed ? wording("Marked ", "지정 표식 ") : wording("Estimated ", "추정 표식 ")) + evidence.notes.length,
  ].filter(Boolean).join(" · ");
  pane.append(legend);
  const controls = {};
  let saved;
  try { saved = JSON.parse(localStorage.getItem(annotationKey(n))); } catch {}
  for (const [id, name] of [
    ["style", wording("Technique", "주법")],
    ["expected", wording("Notes", "음표 수")],
    ["accents", wording("Accents", "강세 수")],
  ]) {
    const label = document.createElement("label");
    label.textContent = name;
    const field = document.createElement("input");
    field.id = "performance-" + id;
    field.type = id === "style" ? "text" : "number";
    if (field.type === "number") { field.min = 0; field.max = 999; }
    field.value = saved ? saved[id] ?? "" : evidence[id] ?? "";
    label.append(field);
    pane.append(label);
    controls[id] = field;
  }
  const status = document.createElement("small");
  status.setAttribute("role", "status");
  function persist() {
    const data = {};
    for (const [id, field] of Object.entries(controls)) {
      if (!field.validity.valid) return;
      data[id] = field.type === "number" ? field.value === "" ? null : field.valueAsNumber : field.value.trim();
    }
    try {
      localStorage.setItem(annotationKey(n), JSON.stringify(data));
      status.textContent = wording("Saved for the next review", "다음 검토용으로 저장됨");
    } catch { status.textContent = wording("Could not save", "저장 실패"); }
  }
  pane.addEventListener("input", persist);
  pane.append(status);
  for (const [id, text] of [
    ["showPitch", wording("Pitch · A", "음높이 · A")],
    ["showRaw", wording("Candidates · A", "자동 후보 · A")],
    ["showEnds", wording("Releases · A", "음 종료 · A")],
  ]) {
    const btn = button("#performance", id, text, () => {
      btn.setAttribute("aria-pressed", btn.classList.toggle("on"));
      paint();
    });
    btn.setAttribute("aria-pressed", "false");
    if (id === "showPitch") btn.hidden = !evidence.pitch.length;
  }
}
function drawPerformance() {
  if (!evidence) return;
  if ($("#showRaw").classList.contains("on"))
    for (const sample of evidence.candidates) {
      const px = x(sample / rate);
      if (between(sample / rate)) line(px, 142, px, 156, muted, 2);
    }
  if ($("#showEnds").classList.contains("on"))
    for (const note of evidence.notes) {
      if (note.release == null || !between(note.release / rate)) continue;
      const px = x(note.release / rate);
      line(px, 125, px, 155, amber, 2);
      line(px - 6, 125, px, 125, amber, 2);
    }
  if ($("#showPitch").classList.contains("on")) {
    let last = null;
    for (const [time, hz] of evidence.pitch) {
      if (!between(time)) continue;
      const px = x(time), py = 152 - 16 * Math.log2(hz / 28);
      if (last && time - last[0] < .016) line(last[1], last[2], px, py, "#ffffff", 1.5);
      last = [time, px, py];
    }
  }
}
