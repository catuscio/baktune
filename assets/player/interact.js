let wiping = false,
  split = 0.5,
  drag = false,
  hovered = null;
const blade = $("#blade"),
  popup = $("#hoverBox"),
  marks = $("#marks");
function clearHover() {
  popup.hidden = true;
  marks.hidden = true;
  hovered = null;
  document.querySelectorAll("#compare .touch").forEach((t) => t.classList.remove("touch"));
}
function handleRatio(value, entering = false) {
  const previous = split;
  split = clamp(value, 0.001, 0.999);
  blade.setAttribute("aria-valuenow", Math.round(split * 100));
  blade.style.left = left + split * (right - left) + "px";
  if (wiping) {
    if (entering) draw();
    else if (previous !== split) moveWipe(previous);
  }
}
function selectView(id) {
  // Keep the existing second-click shortcuts while exposing all three views.
  if (id === "stack" && !wiping && overlay) id = "separate";
  if (id === "wipe" && wiping) id = overlay ? "stack" : "separate";
  wiping = id === "wipe";
  if (!wiping) overlay = id === "stack";
  drag = false;
  clearHover();
  for (const button of document.querySelectorAll(".viewModes button")) {
    button.classList.toggle("on", button.id === id);
    button.setAttribute("aria-pressed", button.id === id);
  }
  blade.hidden = !wiping;
  plot.classList.toggle("wiping", wiping);
  if (wiping) handleRatio(0.5, true);
  else draw();
}
function drawCompare(av, bv, y, height, off, peak, label) {
  const middle = y + height * 0.5,
    boundary = left + (right - left) * split;
  blade.style.left = boundary + "px";
  at(6, middle - 5, label || tr("Dry A"), amber);
  at(6, middle + 11, label ? "A ↔ " + comparison() : tr("Edit") + " " + comparison(), edited);
  line(left, middle, right, middle, barLine);
  for (const [k, clr, a, b] of [
    [av, amber, left, boundary],
    [bv, edited, boundary, right],
  ]) {
    c.save();
    c.beginPath();
    c.rect(a, y, b - a, height);
    c.clip();
    c.fillStyle = clr + "0b";
    c.fillRect(a, y, b - a, height);
    // On fractional display scales a neighbouring column can contribute
    // to the same antialiased device pixel on either side of the clip.
    const guard = Math.ceil(1 / (window.devicePixelRatio || 1));
    const start = Math.max(left, Math.floor(a) - guard);
    const end = Math.min(right, Math.ceil(b) + guard);
    drawWave(k, middle, height, clr, peak, 1, off, start, end);
    c.restore();
  }
}
function emphasis(a, b, top, bottom, html, px) {
  const u = clamp(x(a), left, right),
    v = clamp(x(b), left, right);
  marks.hidden = false;
  [u, v, Math.min(u, v)].forEach((z, i) => {
    const e = marks.children[i];
    e.style.cssText =
      "left:" +
      z +
      "px;top:" +
      top +
      "px;height:" +
      (bottom - top) +
      "px;width:" +
      (i === 2 ? Math.abs(v - u) : 2) +
      "px";
  });
  popup.innerHTML = html;
  popup.hidden = false;
  popup.style.left =
    clamp(
      px + popup.offsetWidth + 16 > w ? px - popup.offsetWidth - 14 : px + 15,
      2,
      w - popup.offsetWidth - 3,
    ) + "px";
  popup.style.top = (top > 100 ? 36 : Math.min(h - popup.offsetHeight - 3, top + 19)) + "px";
}
const escapeText = (v) => {
  const el = document.createElement("span");
  el.textContent = v;
  return el.innerHTML;
};
const moveName = (ms) =>
  ms === 0
    ? tr("Unchanged")
    : ms > 0
      ? ms + " ms " + tr("later") + " →"
      : "← " + -ms + " ms " + tr("earlier");
function hover(px, py) {
  if (px < left || px > right || wiping) {
    clearHover();
    return;
  }
  const t = from + ((px - left) / (right - left)) * span;
  if (pair) {
    const idx = py < 138 ? 0 : 1,
      [b, points] = demo[idx];
    const which = points
      .map(([a, b], i) => [Math.min(Math.abs(a - t * 1000), Math.abs(b - t * 1000)), i])
      .sort((a, b) => a[0] - b[0])[0][1];
    const [a, edit] = points[which],
      off = 23 + idx * 116;
    emphasis(
      a / 1000,
      edit / 1000,
      off + 19,
      off + 108,
      "<b>" +
        escapeText(barText(b) + " · " + pairLabels[which]) +
        '</b><br><span class="amber">' +
        a +
        '</span> → <span class="edited">' +
        edit +
        " ms</span><br>" +
        moveName(edit - a),
      px,
    );
    return;
  }
  let best = Infinity,
    r;
  for (const e of events) {
    if (!between(e.a) && !between(e.bx)) continue;
    const dist = Math.min(Math.abs(e.a - t), Math.abs(e.bx - t));
    if (dist < best) {
      r = e;
      best = dist;
    }
  }
  if (!r || best > Math.min(0.26, span * 0.15)) {
    clearHover();
    return;
  }
  hovered = r;
  const shift = r.shift,
    offset = r.d + r.shift;
  const prefix = isFinal ? "" : '<span class="amber">A ' + signed(r.d) + "</span> → ";
  let html =
    "<b>" +
    escapeText(hitTitle(r)) +
    "</b><br>" +
    prefix +
    '<span class="edited">' +
    (isFinal ? tr("Final") : comparison()) +
    " " +
    signed(offset) +
    " ms</span><br>" +
    moveName(shift);
  if (py >= 156) {
    const i = Math.floor((py - 159) / 31),
      lane = lanes[i];
    if (lane && r.other[lane.index] != null) {
      const label = document.createElement("span");
      label.textContent = lane.short;
      html += "<br>" + label.innerHTML + " Δ " + signed(offset - r.other[lane.index]) + " ms";
    }
  }
  emphasis(r.a, r.bx, 44, h, html, px);
}
function pick(r) {
  if (!r) return;
  clearHover();
  const at = Math.max(0, r.a - Math.min(0.22, span * 0.25));
  jump(at, r);
}
function navigate(dir) {
  let i = events.indexOf(selection);
  for (i += dir; i >= 0 && i < events.length; i += dir)
    if (events[i].shift) {
      pick(events[i]);
      return;
    }
}
function setupInteractive() {
  for (const button of document.querySelectorAll(".viewModes button"))
    button.onclick = () => selectView(button.id);
  blade.onkeydown = (event) => {
    const step = event.shiftKey ? 0.1 : 0.01;
    const values = { ArrowLeft: split - step, ArrowRight: split + step, Home: 0, End: 1 };
    if (!Object.hasOwn(values, event.key)) return;
    event.stopPropagation();
    event.preventDefault();
    handleRatio(values[event.key]);
  };
  $("#prevHit").onclick = () => navigate(-1);
  $("#nextHit").onclick = () => navigate(1);
  $("#zoomHit").onclick = () => {
    if (!selection) return;
    const r = selection;
    const length = beatLength(r.a);
    span = span <= length ? dur : Math.min(length, dur);
    pick(r);
  };
  const xy = (e) => {
    const box = canvas.getBoundingClientRect();
    return [e.clientX - box.left, e.clientY - box.top];
  };
  canvas.onpointermove = (e) => {
    const [px, py] = xy(e);
    if (drag && wiping) {
      handleRatio((px - left) / (right - left));
      return;
    }
    if (!gesture) hover(px, py);
  };
  canvas.onpointerdown = (e) => {
    if (wiping) {
      drag = true;
      canvas.setPointerCapture(e.pointerId);
      handleRatio((xy(e)[0] - left) / (right - left));
    }
  };
  canvas.onpointerup = canvas.onpointercancel = () => {
    drag = false;
  };
  canvas.onpointerleave = clearHover;
  canvas.ondblclick = (e) => {
    if (wiping || pair) return;
    zoom(span / 2, clamp((xy(e)[0] - left) / (right - left), 0, 1));
  };
  document.addEventListener("keydown", (e) => {
    if (
      $("dialog:modal") ||
      pair ||
      e.altKey ||
      e.ctrlKey ||
      e.metaKey ||
      e.target.matches("input,select,textarea")
    )
      return;
    if (e.shiftKey && (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
      e.preventDefault();
      navigate(e.key === "ArrowLeft" ? -1 : 1);
    }
  });
}
