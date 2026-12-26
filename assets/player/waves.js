const scope = (() => {
  const canvas = $("#waves"),
    c = canvas.getContext("2d"),
    plot = $("#plot"),
    needle = $("#needle"),
    scale = $("#scale");
  let amber, edited, muted, ink, gridLine, beatLine, barLine, sides, blend;
  function readColors() {
    const styles = getComputedStyle(document.documentElement);
    const color = (name) => styles.getPropertyValue("--" + name).trim();
    blend = styles.colorScheme === "light" ? "multiply" : "lighter";
    amber = color("original");
    edited = color("edit");
    muted = color("wave-label");
    ink = color("wave-ink");
    gridLine = color("grid");
    beatLine = color("beat");
    barLine = color("bar");
    sides = [color("lane1"), color("lane2"), color("lane3")];
  }
  readColors();
  const beat = bar / project.beats,
    origin = info.originSec ?? (first - 1) * bar,
    clamp = (t, a, b) => Math.max(a, Math.min(t, b));
  const bars = mapped?.filter((row) => row[3] === 1);
  function beatLength(seconds) {
    const row = beatAt(seconds);
    return row ? (row[1] - row[0]) / rate : beat;
  }
  function hitGrid(b, q) {
    if (!mapped) return (b - first) * bar + (q * beat) / 4;
    const number = Math.floor(q / 4) + 1;
    let lo = 0, hi = mapped.length;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1, r = mapped[mid];
      if (r[2] < b || (r[2] === b && r[3] < number)) lo = mid + 1;
      else hi = mid;
    }
    const row = mapped[lo]?.[2] === b && mapped[lo][3] === number ? mapped[lo] : null;
    if (row) return (row[0] + (row[1] - row[0]) * (q % 4) / 4) / rate;
    // An early attack may quantize to the downbeat immediately after this loop.
    const end = mapped.at(-1);
    return end && q === 0 && b === end[2] + 1 ? end[1] / rate : NaN;
  }
  /* PERFORMANCE */
  const baselineCuts =
    info.localCuts ??
    timing.cuts
      .map(([t, len, d, type]) => [t - origin, len, d, type])
      .filter((a) => a[0] >= 0 && a[0] < dur);
  let cuts = baselineCuts;
  const rolls = project.rollPeaks?.[n];
  // Rendered edits are ordered. Keep the original last-match rule for
  // legacy lists whose crossfade midpoints are out of order.
  const midpoint = (cut) => cut[0] + cut[1] / 2;
  const orderedCuts = info.localCuts?.every(
    (cut, i, list) => !i || midpoint(list[i - 1]) <= midpoint(cut),
  );
  function shiftAt(time) {
    const list = info.localCuts;
    let lo = 0, hi = list.length;
    if (!orderedCuts) {
      while (hi && !(time >= midpoint(list[hi - 1]))) hi--;
      lo = hi;
    } else {
      while (lo < hi) {
        const mid = (lo + hi) >>> 1;
        if (time >= midpoint(list[mid])) lo = mid + 1;
        else hi = mid;
      }
    }
    return lo ? list[lo - 1][2] : (info.initialShift ?? 0);
  }
  const events = (info.localRows ?? timing.rows)
    .map(([b, q, k, d, shift, ...other]) => {
      const grid = hitGrid(b, q),
        a = grid + d / 1000;
      if (info.localCuts) shift = shiftAt(a);
      return { b, q, k, d, shift, other, grid, a, bx: a + shift / 1000 };
    })
    .filter((h) => h.a >= 0 && h.bx >= 0 && h.bx < dur && h.a < dur);
  /* PEAKS */
  const data = new Map();
  function pcm(index) {
    // PCM16 / 32768 is exactly representable as Float32. Read dormant
    // lanes in small chunks without retaining a duplicate channel array.
    if (buf?.[index] && !decoded[index]) {
      const buffer = buf[index], channels = buffer.numberOfChannels;
      const samples = new Int16Array(frames * channels);
      const chunk = new Float32Array(Math.min(frames, 8192));
      for (let channel = 0; channel < channels; channel++) {
        for (let i = 0; i < frames; i += chunk.length) {
          buffer.copyFromChannel(chunk, channel, i);
          const count = Math.min(frames - i, chunk.length);
          for (let j = 0; j < count; j++)
            samples[(i + j) * channels + channel] = chunk[j] * 32768;
        }
      }
      return samples;
    }
    const bytes = trackBytes(index);
    const view = new DataView(bytes.buffer);
    if (
      view.byteLength < 44 ||
      view.getUint32(0) !== 0x52494646 ||
      view.getUint32(8) !== 0x57415645 ||
      view.getUint32(12) !== 0x666d7420 ||
      view.getUint32(16, true) !== 16 ||
      view.getUint16(20, true) !== 1 ||
      ![1, 2].includes(view.getUint16(22, true)) ||
      view.getUint32(24, true) !== rate ||
      view.getUint16(34, true) !== 16 ||
      view.getUint32(36) !== 0x64617461 ||
      view.getUint32(40, true) !== frames * view.getUint16(22, true) * 2 ||
      bytes.length !== 44 + view.getUint32(40, true)
    )
      throw Error("Expected canonical PCM16 WAV");
    return new Int16Array(bytes.buffer, 44);
  }
  function get(k) {
    if (!data.has(k)) {
      const samples = pcm(tracks.findIndex((t) => t.key === k)),
        ch = samples.length / frames;
      data.set(k, { ch, ...waveformPeaks(samples, rate, ch) });
    }
    return data.get(k);
  }
  let w = 0,
    h = 0,
    drawnRatio = 0,
    left = 77,
    right = 0,
    span = dur,
    from = 0,
    overlay = true,
    fades = false,
    pair = false,
    selection = null,
    focusKey = "",
    buttons = [],
    mounted = false;
  const originalDemo = isFinal || mapped
    ? []
    : timing.demo.filter(([b]) => b >= first && b < first + frames / rate / bar);
  let demo = originalDemo;
  const supported =
    demo.length === 2 &&
    n === project.pair?.section &&
    demo.every(([, points]) => points.length === 4);
  const hitName = (k) =>
    tr(
      {
        G: "Pick (est.)",
        BASS: "Attack",
        K: "Kick",
        C1: "Crash 1",
        C2: "Crash 2 + kick",
        S: "Snare",
        H: "Hat (est.)",
        R: "Ride (est.)",
        T: "Tom",
        F: "Floor tom",
      }[k] || "Hit",
    );
  let pairLabels;
  onLanguage(() => {
    pairLabels = (project.pair?.labels ?? ["Tom", "Kick", "Tom", "Snare"]).map(tr);
  });
  const hitTitle = (r) =>
    barText(r.b) +
    " · " +
    (r.roll != null
      ? tr("Snare") + " " + (r.roll + 1) + (r.estimated ? " " + tr("(est.)") : "")
      : beatText(1 + Math.floor(r.q / 4)) +
        (division === 16 ? ["", " e", " &", " a"][r.q % 4] : " · " + (1 + Math.round(r.q * division / 16) % (division / 4)) + "/" + (division / 4)) +
        " · " +
        hitName(r.k));
  if (rolls) {
    for (const [id, data] of Object.entries(rolls)) {
      if (!id.endsWith("-A")) continue;
      const next = Number(id.split("-")[0]),
        grid = (next - first) * bar;
      for (let i = events.length - 1; i >= 0; i--) {
        const e = events[i];
        if (e.k === "S" && e.a >= grid + data.hits[0] / 1000 - 0.005 && e.a < grid)
          events.splice(i, 1);
      }
      data.hits.slice(0, -1).forEach((d, index) => {
        const a = grid + d / 1000;
        events.push({
          a,
          bx: a,
          b: next - 1,
          grid,
          d,
          k: "S",
          roll: index,
          estimated: index < data.estimated,
          shift: 0,
          other: [],
        });
      });
    }
  }
  events.sort((a, b) => a.a - b.a);
  const primary = info.loopWindow,
    reference = project.referenceLoops?.[n];
  let windowSpec = primary;
  let loopActive = false,
    windowButton;
  function insideWindow(t) {
    return t >= windowSpec.start && t < windowSpec.end;
  }
  function setWindow(on) {
    loopActive = on;
    windowButton.classList.toggle("on", on);
    windowButton.setAttribute("aria-pressed", on);
  }
  function range(time) {
    if (loopActive && insideWindow(time)) return [windowSpec.start, windowSpec.end];
    if (pair)
      for (const [b] of demo) {
        const lo = (b - first) * bar + from;
        if (time >= lo - 0.00001 && time < lo + span) return [lo, lo + span];
      }
    return [0, dur];
  }
  const x = (t) => left + ((t - from) / span) * (right - left);
  const at = (t, y, text, color, align = "left", font = 11) => {
    c.fillStyle = color;
    c.textAlign = align;
    c.font = "500 " + font + "px system-ui";
    c.fillText(text, t, y);
  };
  function line(x1, y1, x2, y2, color, width = 1) {
    // A wipe clips to device pixels. Keep a full stroke plus antialiasing at each edge.
    if (strip && (Math.max(x1, x2) < strip.start - width - 1 ||
                  Math.min(x1, x2) > strip.end + width + 1)) return;
    c.beginPath();
    c.moveTo(x1, y1);
    c.lineTo(x2, y2);
    c.strokeStyle = color;
    c.lineWidth = width;
    c.stroke();
  }
  function between(t) {
    return t >= from - 0.000001 && t < from + span;
  }
  const signed = (d) => (d > 0 ? "+" : "") + Number(d.toFixed(1));
  let strip = null;
  function drawWave(k, y, height, color, peak, alpha, offset = 0, loX = left, hiX = right) {
    if (strip) {
      loX = Math.max(loX, strip.start);
      hiX = Math.min(hiX, strip.end);
      if (hiX <= loX) return;
    }
    const track = get(k);
    const values = track.forView(from + offset, span, right - left);
    const factor = (height * 0.48) / peak;
    c.globalAlpha = alpha;
    c.fillStyle = color;
    for (let i = loX; i < hiX; i++) {
      const j = 2 * (i - left);
      const lo = values[j], hi = values[j + 1];
      if (hi !== lo) c.fillRect(i, y - hi * factor, 1, Math.max(1, (hi - lo) * factor));
    }
    c.globalAlpha = 1;
  }
  function detail() {
    $("#hitActions").hidden = pair;
    $("#zoomHit").textContent = span <= beatLength(selection?.a ?? from) ? tr("Entire section") : tr("Zoom to hit");
    const t = $("#hit");
    t.replaceChildren();
    if (pair) {
      t.textContent = tr("Comparing intervals between peaks.");
      return;
    }
    const current = events.indexOf(selection);
    $("#prevHit").disabled = !events.slice(0, Math.max(current, 0)).some((r) => r.shift);
    $("#nextHit").disabled = !events.slice(current + 1).some((r) => r.shift);
    $("#zoomHit").disabled = !selection;
    if (!selection) {
      t.textContent = events.some(e => between(e.bx)) && window.bakHost?.proposal?.[n - 1]
        ? (ko ? "이동한 음의 시작을 찾지 못했어요. 연결부를 들어 보세요." : "No shifted attack detected here. Listen through the joins.")
        : tr("No hit markers in this view. Click the waveform to seek.");
      return;
    }
    const r = selection;
    function add(label, cls = "", type = "span") {
      const el = document.createElement(type);
      el.textContent = label;
      el.className = cls;
      t.append(el);
    }
    add((isFinal ? "" : "A → " + comparison() + " · ") + hitTitle(r), "", "b");
    if (evidence) {
      const note = evidence.notes[current];
      if (note?.release != null) add((ko ? "길이 추정 " : "Duration est. ") + Math.round((note.release - note.sample) * 1000 / rate) + " ms");
      if (note?.gap_ms != null) add((ko ? "쉼 " : "Gap ") + note.gap_ms + " ms");
      if (note?.delta != null) add(evidence.reference + " · A " + signed(note.delta) + " ms");
    }
    add(
      (r.roll != null ? tr("From downbeat") : tr("From grid")) +
        " " +
        signed(r.d) +
        " → " +
        signed(r.d + r.shift) +
        " ms",
    );
    if (r.k === "R" && alternatives[comparison()]?.rideGain)
      add(tr("Highs") + " +" + alternatives[comparison()].rideGain + " dB", "edited", "b");
    add(moveName(r.shift), "edited", "b");
    const names = lanes.map((l) => l.short);
    lanes.forEach(({ index }, i) => {
      const d = r.other[index];
      if (d != null) add(names[i] + " Δ " + signed(r.d + r.shift - d) + " ms");
    });
    cueIcon(button("#hit", "hear", "", () => {
      jump(Math.max(0, selection.a - Math.min(0.45, span * 0.34)), selection);
      if (!playing) run();
    }), tr("Hear lead-in"), false);
  }
  function center(t) {
    from = clamp(t - span * 0.4, 0, Math.max(0, dur - span));
  }
  function resetCanvas(ctx, width, height, ratio) {
    const surface = ctx.canvas;
    if (surface.width === width && surface.height === height) {
      // Preserve the backing store on a pan, zoom, or comparison change.
      if (ctx.reset) ctx.reset();
      else surface.width = width;
    } else {
      if (surface.width !== width) surface.width = width;
      if (surface.height !== height) surface.height = height;
    }
    ctx.scale(ratio, ratio);
  }
  function draw() {
    if (!mounted || plot.clientWidth < 96) {
      drawnRatio = 0; // Retry changes made while the plot was hidden.
      return;
    }
    requestPaint();
    clearHover();
    for (const id of ["pair", "edges"]) {
      const el = $("#" + id);
      el.setAttribute("aria-pressed", el.classList.contains("on"));
    }
    canvas.style.height = (pair ? 259 : 166 + 31 * lanes.length) + "px";
    overviewDraw();
    buttons = [];
    w = plot.clientWidth;
    h = canvas.clientHeight;
    left = w < 490 ? 55 : 77;
    right = w - 9;
    const ratio = window.devicePixelRatio || 1;
    drawnRatio = ratio;
    resetCanvas(c, Math.round(w * ratio), Math.round(h * ratio), ratio);
    drawScene();
  }
  function moveWipe(previous) {
    const ratio = window.devicePixelRatio || 1;
    // At fractional scales WebKit can rasterize a clipped column differently.
    if (!mounted || !drawnRatio || !Number.isInteger(ratio) || ratio !== drawnRatio ||
        w !== plot.clientWidth || h !== canvas.clientHeight) return draw();
    // Only the region traversed by the blade changes. Redraw all layers
    // there in their original order, with an integer device-pixel clip.
    const a = Math.floor((left + Math.min(previous, split) * (right - left)) * ratio) - 1;
    const b = Math.ceil((left + Math.max(previous, split) * (right - left)) * ratio) + 1;
    clearHover();
    buttons = [];
    c.save();
    try {
      c.setTransform(1, 0, 0, 1, 0, 0);
      c.beginPath();
      // In the regular view the blade ends just above the backing lanes.
      const bottom = pair ? canvas.height : 156 * ratio;
      c.rect(a, 0, b - a, bottom);
      c.clip();
      c.clearRect(a, 0, b - a, bottom);
      c.scale(ratio, ratio);
      strip = { start: Math.floor((a - 1) / ratio), end: Math.ceil((b + 1) / ratio) };
      drawScene();
    } finally {
      strip = null;
      c.restore();
    }
  }
  function drawScene() {
    const narrow = w < 490,
      step = span / (right - left),
      tick = bar / division;
    if (mapped) {
      if (!strip) $("#axis").textContent = tr("Grid") + " · " + tr("1 beat");
      let nextLabel = left;
      let lo = 0, hi = mapped.length;
      while (lo < hi) {
        const mid = (lo + hi) >>> 1;
        if (mapped[mid][1] / rate <= from) lo = mid + 1;
        else hi = mid;
      }
      for (let i = lo; i < mapped.length; i++) {
        const [a, end, measure, number] = mapped[i];
        if (a / rate >= from + span) break;
        const t = a / rate;
        const width = (end - a) / rate / step;
        if (between(t)) {
          const px = x(t);
          if (number === 1 || width >= 6)
            line(px, 21, px, h, number === 1 ? barLine : beatLine);
          if (px >= nextLabel && right - px > 20 && (number === 1 || width >= 50)) {
            const label = width >= 50 ? measure + "." + number : String(measure);
            at(px + 3, 15, label, muted);
            nextLabel = px + 12 + label.length * 7;
          }
        }
        if (width >= 92) {
          for (let q = 1; q < 4; q++) {
            const sub = (a + q * (end - a) / 4) / rate;
            if (between(sub)) line(x(sub), 21, x(sub), h, gridLine);
          }
        }
      }
    } else {
      const unit = tick / step < 6 ? bar : tick / step < 23 ? beat : tick;
      if (!strip) $("#axis").textContent =
        tr("Grid") + " · " + (unit === bar ? tr("1 bar") : unit === beat ? tr("1 beat") : "1/" + division);
      const gridFrom = from;
      for (let i = Math.ceil(gridFrom / unit - 1e-6); i * unit < from + span - 0.000001; i++) {
        const t = unit * i;
        if (!between(t)) continue;
        const bi = Math.round(t / tick),
          major = bi % (division / 4) === 0,
          px = x(t);
        line(px, 21, px, h, bi % division === 0 ? barLine : major ? beatLine : gridLine);
        if (!pair && (span > bar * 2 || beat / step < 42)) {
          if (bi % division === 0 && right - px > 20) at(px + 3, 15, String(first + bi / division), muted);
        } else if (major && right - px > 24)
          at(
            px + 3,
            15,
            (pair ? "" : first + Math.floor(bi / division) + ".") + (1 + (Math.floor(bi * 4 / division) % 4)) + "",
            muted,
          );
        else if (division === 16 && unit === tick && tick / step > 32)
          at(px + 3, 15, ["", "e", "&", "a"][bi % 4], muted);
      }
    }
    const av = isFinal ? version : (viewPair()?.a ?? "A");
    const bv = viewPair()?.b ?? (mode === "inv" ? "invB" : comparison());
    const peak = Math.max(get(av).peak, get(bv).peak);
    const base = bv === "invB" ? "B Ø" : comparison();
    if (!strip) {
      const offsets = [...new Set(cuts.map((cut) => cut[2]).filter(Boolean))];
      const offset = offsets.length === 1 ? " · " + signed(offsets[0]) + " ms" : "";
      $("#legend .edited").textContent = isFinal ? tr("Drums") : "A ↔ " + base + offset;
    }
    function tracksAt(y, height, off, label) {
      if (fades)
        for (const [t, len] of cuts) {
          const a = clamp(x(t - off), left, right),
            b = clamp(x(t - off + len), left, right);
          if (b <= a || (strip && (b < strip.start - 2 || a > strip.end + 2))) continue;
          c.fillStyle = muted + "38";
          c.fillRect(a, y, b - a, height);
          for (let j = a; j < b; j += 4) line(j, y, Math.min(j + 3, b), y + height, muted + "88");
        }
      const half = height / 2;
      if (isFinal) {
        at(7, y + half, label || tr("Drums"), edited);
        line(left, y + half, right, y + half, barLine);
        drawWave(bv, y + half, height, edited, peak, 0.88, off);
        return;
      }
      if (wiping) {
        drawCompare(av, bv, y, height, off, peak, label);
        return;
      }
      if (overlay) {
        at(7, y + half - 5, label || tr("Dry A"), amber);
        at(7, y + half + 12, label ? "A / " + base : tr("Edit") + " " + base, edited);
        line(left, y + half, right, y + half, barLine);
        // Only the pixels mix. Dark uses additive blending, light uses multiply.
        c.globalCompositeOperation = blend;
        drawWave(av, y + half, height, amber, peak, 0.56, off);
        drawWave(bv, y + half, height, edited, peak, 0.64, off);
        c.globalCompositeOperation = "source-over";
      } else {
        for (const [a, k, clr] of [
          [0, av, amber],
          [1, bv, edited],
        ]) {
          const cy = y + half * (a + 0.5);
          at(7, cy + 4, (label || "") + " " + (a ? base : "A"), clr);
          line(left, cy, right, cy, barLine);
          drawWave(k, cy, half, clr, peak, 1, off);
        }
      }
    }
    if (pair) {
      if (!strip) $("#windowTitle").textContent = barRange(demo.map((d) => d[0]).join(" · "));
      for (let a = 0; a < 2; a++) {
        const [b, points] = demo[a],
          off = (b - first) * bar,
          y = 23 + a * 116;
        tracksAt(y + 20, 90, off, barText(b));
        points.forEach(([old, edit], j) => {
          const u = x(old / 1000),
            v = x(edit / 1000);
          line(u, y + 23, u, y + 104, amber + "ab");
          line(v, y + 23, v, y + 104, edited + "c9");
          if (v < right - 12) at(v, y + 14, pairLabels[j], edited, "center");
        });
      }
      return;
    }
    const beginBar = beatAt(from)?.[2] ?? first + Math.floor((from + 0.000001) / bar),
      lastBar = beatAt(from + span - 0.000001)?.[2] ?? first + Math.floor((from + span - 0.000001) / bar);
    if (!strip) $("#windowTitle").textContent =
      (beginBar === lastBar ? barText(beginBar) : barRange(beginBar + "–" + lastBar)) +
      " · " +
      span.toFixed(2) +
      " s";
    tracksAt(48, 108, 0, "");
    drawPerformance();
    if (!strip) for (const [i, lane] of lanes.entries()) {
      const k = lane.key;
      const cy = 175 + 31 * i;
      c.save();
      c.beginPath();
      c.rect(0, cy - 14, left - 3, 28);
      c.clip();
      const name = [...(narrow ? lane.short : lane.label)];
      c.font = "500 11px system-ui";
      let label = name.join("");
      while (name.length && c.measureText(label).width > left - 12) {
        name.pop();
        label = name.join("") + "…";
      }
      at(7, cy + 4, label, sides[i % sides.length]);
      c.restore();
      line(left, cy, right, cy, beatLine);
      drawWave(k, cy, 28, sides[i % sides.length], get(k).peak, 0.7);
    }
    const inspecting = !$("#inspector").hidden;
    if ((mapped ? lastBar - beginBar >= 2 : span > bar * 2) && !inspecting) return;
    const labelX = (px) => clamp(px, left + 46, right - 46);
    const selectedX = selection && between(selection.bx) ? labelX(x(selection.bx)) : -Infinity;
    let end = -Infinity;
    for (const r of events) {
      const ax = x(r.a),
        bx = x(r.bx);
      if (Math.max(ax, bx) < left || Math.min(ax, bx) > right) continue;
      const selected = selection === r;
      if (!selected && !r.shift && !inspecting) continue;
      if (selected) {
        c.fillStyle = edited + "10";
        c.fillRect(Math.min(ax, bx), 21, Math.max(2, Math.abs(bx - ax)), h - 21);
      }
      if (bx >= left && bx <= right) {
        line(
          bx,
          47,
          bx,
          selected ? h : 155,
          selected ? edited : edited + "75",
          selected ? 1.6 : 1,
        );
        buttons.push([bx, 35, r]);
        // Reserve space for the selected label, including at the viewport edges.
        const centerX = labelX(bx);
        if (selected || (centerX > end && Math.abs(centerX - selectedX) > 100)) {
          const hit = r.roll != null ? "S" + (r.roll + 1) : hitName(r.k);
          const name = hit + " " + signed(r.shift) + " ms";
          at(centerX, 37, name, selected ? ink : edited, "center", selected ? 12 : 11);
          end = centerX + 96;
        }
      }
      if (!isFinal && ax >= left && ax <= right) {
        // The original hit is dashed, the comparison stays solid. Leave
        // both PCM envelopes intact, including coincident peaks.
        if (window.bakDisplay) c.setLineDash([3, 3]);
        line(ax, 48, ax, 155, selected ? amber : amber + "66");
        if (window.bakDisplay) c.setLineDash([]);
        if (Math.abs(bx - ax) > 5) {
          const z = clamp(bx, left, right),
            dir = Math.sign(bx - ax);
          line(ax, 45, z, 45, amber);
          line(z, 45, z - 4 * dir, 42, edited);
          line(z, 45, z - 4 * dir, 48, edited);
        }
      }
      if (!strip) lanes.forEach(({ index }, i) => {
        const d = r.other[index];
        if (d == null) return;
        const xx = x(r.grid + d / 1000),
          cy = 175 + i * 31;
        if (xx >= left && xx < right)
          line(xx, cy - 12, xx, cy + 12, sides[i % sides.length], selected ? 2 : 1);
      });
    }
  }
  function redraw(changedLanguage) {
    readColors();
    miniKey = "";
    if (changedLanguage && supported) refreshVersion();
    paint();
  }
  function paint() {
    clearHover();
    draw();
    detail();
  }
  const nearest = (t, movedOnly = false) =>
    events
      .filter((e) => between(e.bx) && (!movedOnly || e.shift !== 0))
      .sort((a, b) => Math.abs(a.bx - t) - Math.abs(b.bx - t))[0] || null;
  function exitPair() {
    if (playing) stop();
    pair = false;
    $("#pair").classList.remove("on");
    $("#compare").hidden = true;
    ({ span, from, selection, pos, detached } = savedView);
  }
  function follow(t, focus) {
    if (loopActive && !insideWindow(t)) setWindow(false);
    detached = false;
    if (!mounted) return;
    if (
      pair &&
      demo.some(([b]) => t >= (b - first) * bar + from && t < (b - first) * bar + from + span)
    )
      return;
    if (pair) {
      exitPair();
      pos = t;
    }
    // A lead-in seeks earlier than its selected hit. Draw only the final view.
    if (focus) center(focus.a);
    else if (!between(t)) center(t);
    selection = focus ?? nearest(t);
    paint();
  }
  function update(t) {
    if (pair)
      for (const [b] of demo) {
        const e = $("#listen" + b);
        e?.classList.toggle(
          "on",
          t >= (b - first) * bar + from && t < (b - first) * bar + from + span,
        );
      }
    if (!mounted) return;
    syncVersion();
    if (!pair) miniHead.style.transform = "translateX(" + (overviewWidth * t) / dur + "px)";
    if (!pair && !gesture && !detached && playing && !between(t)) {
      center(t);
      selection = nearest(t);
      paint();
    }
    let posX = x(t),
      top = 0,
      bottom = 0;
    if (pair) {
      const row = demo.findIndex(
        ([b]) => t >= (b - first) * bar + from && t < (b - first) * bar + from + span,
      );
      if (row < 0) posX = -1;
      else {
        posX = x(t - (demo[row][0] - first) * bar);
        top = 23 + row * 116;
        bottom = h - top - 110;
      }
    }
    needle.style.display = posX >= left && posX <= right ? "block" : "none";
    needle.style.transform = "translateX(" + posX + "px)";
    needle.style.top = top + "px";
    needle.style.bottom = bottom + "px";
  }
  function syncVersion() {
    if (!mounted) return;
    const key = mode + ":" + comparison();
    if (key === focusKey) return;
    focusKey = key;
    refreshVersion();
    paint();
  }
  function comparison() {
    return viewPair() || mode === "inv"
      ? "B"
      : version === "A" && !isFinal
        ? lastComparison
        : version;
  }
  function refreshVersion() {
    const alt = alternatives[comparison()];
    cuts = alt?.cuts ?? (comparison() === "B" || isFinal ? baselineCuts : []);
    $("#edges").hidden = !cuts.length;
    for (const e of events) {
      e.defaultShift ??= e.shift;
      const shiftFromCuts = alt?.cuts?.reduce(
        (v, [t, len, d]) => (e.a >= t + len / 2 ? d : v),
        info.initialShift ?? 0,
      );
      const fallback = comparison() === "B" || isFinal ? e.defaultShift : 0;
      e.shift = alt?.shifts?.[e.b + ":" + e.q] ?? shiftFromCuts ?? fallback;
      if (e.roll != null)
        e.shift = (rolls[e.b + 1 + "-" + comparison()]?.hits?.[e.roll] ?? e.d) - e.d;
      e.bx = e.a + e.shift / 1000;
    }
    $("#stepList").hidden = !steps.length || (comparison() !== "B" && !isFinal);
    demo = originalDemo.map(([b, points]) => [
      b,
      points.map(([a, t], i) => [a, alt?.points?.[b]?.[i] ?? t]),
    ]);
    if (supported) {
      $("#compare").innerHTML =
        '<div class="row"><b>A → ' +
        comparison() +
        " (ms)</b><span>" +
        pairLabels
          .slice(1)
          .map((v, i) => escapeText(pairLabels[i] + " → " + v))
          .join("</span><span>") +
        "</span></div>";
      for (const [b, points] of demo) {
        const row = document.createElement("div");
        row.className = "row";
        const el = document.createElement("button");
        cueIcon(el, barText(b));
        el.id = "listen" + b;
        el.onclick = () => {
          jump((b - first) * bar + from);
          if (!playing) run();
        };
        row.append(el);
        for (let i = 1; i < points.length; i++) {
          const cell = document.createElement("span");
          cell.innerHTML =
            '<i class="amber">' +
            (points[i][0] - points[i - 1][0]) +
            '</i> → <b class="edited">' +
            (points[i][1] - points[i - 1][1]) +
            "</b>";
          const delta = points[i][1] - points[i - 1][1] - points[i][0] + points[i - 1][0];
          cell.innerHTML += "<em>" + signed(delta) + " ms</em>";
          cell.title = tr("Highlight and listen");
          cell.onclick = () => {
            el.click();
            document
              .querySelectorAll("#compare .touch")
              .forEach((e) => e.classList.remove("touch"));
            cell.classList.add("touch");
          };
          row.append(cell);
        }
        $("#compare").append(row);
      }
    }
  }
  function mount() {
    setupPerformance();
    setupInteractive();
    timelineSetup();
    // Restore the saved version before choosing the first shifted hit.
    refreshVersion();
    focusKey = mode + ":" + comparison();
    mounted = true;
    pos = 0;
    selection = events.find((e) => e.shift !== 0 && e.b >= lo) || events[0];

    if (primary) {
      function addWindow(spec, id) {
        const btn = button("#tools", id, "", () => {
          if (pair) exitPair();
          const live = playing,
            turnOff = loopActive && windowButton === btn;
          if (live) stop();
          if (windowButton) setWindow(false);
          windowSpec = spec;
          windowButton = btn;
          setWindow(!turnOff);
          if (loopActive) {
            pos = spec.start;
            view(pos, spec.end - pos, spec.anchor);
          } else view(0, dur);
          if (live) run();
        });
        btn.setAttribute("aria-pressed", "false");
        onLanguage(() => {
          const name = window.bakDisplay?.section(n)?.loop ?? spec.label;
          btn.textContent = name + " · " + tr("Loop");
        });
        $("#pair").before(btn);
        return btn;
      }
      if (reference) addWindow(reference, "referenceLoop");
      const extra = info.extraLoop && addWindow(info.extraLoop, "extraLoop");
      const main = addWindow(primary, "windowLoop");
      if (location.hash === "#transition") main.click();
      const requested = location.hash.match(/^#compare([D-Z])(?:-alt)?$/)?.[1];
      if (requested && variants.includes(requested)) {
        $("#" + requested).click();
        if (reference && reference.versions?.includes(requested)) $("#referenceLoop").click();
        else if (
          extra &&
          (location.hash.endsWith("-alt") || info.extraLoop.versions?.includes(requested))
        )
          extra.click();
        else main.click();
      }
    }
    $("#pair").hidden = !supported;
    $("#pair").textContent = demo.map((d) => d[0]).join(" ↔ ");
    $("#pair").onclick = () => {
      if (!supported) return;
      if (pair) exitPair();
      else {
        if (playing) stop();
        if (loopActive) setWindow(false);
        mode = "kit";
        mix();
        savedView = { span, from, selection, pos, detached };
        pair = true;
        $("#pair").classList.add("on");
        $("#compare").hidden = false;
        from = project.pair.start;
        span = project.pair.length;
        pos = (demo[0][0] - first) * bar + from;
      }
      paint();
    };
    $("#edges").onclick = () => {
      fades = !fades;
      $("#edges").classList.toggle("on", fades);
      draw();
    };
    canvas.onclick = (e) => {
      if (skipClick || wiping) return;
      const rect = canvas.getBoundingClientRect(),
        px = e.clientX - rect.left,
        py = e.clientY - rect.top;
      if (px < left || px > right) return;
      let t = from + ((px - left) / (right - left)) * span;
      if (pair) {
        jump(t + (demo[py < 138 ? 0 : 1][0] - first) * bar);
        return;
      }
      const mark = buttons.slice().sort((a, b) => Math.abs(a[0] - px) - Math.abs(b[0] - px))[0];
      if (py < 48 && mark && Math.abs(mark[0] - px) < 23) {
        panel("inspector");
        const r = mark[2];
        jump(Math.max(0, r.a - 0.18), r);
      } else {
        jump(Math.min(t, dur - 1 / rate));
        if (
          !compact.matches &&
          py < 156 &&
          selection &&
          Math.abs(selection.bx - t) < Math.min(0.1, span * 0.04)
        )
          panel("inspector");
      }
    };
    // Focus the bound, rendered edit, never an assistant-supplied timestamp.
    const target = info.quality?.[comparison()]?.intent;
    if (window.bakHost?.proposal?.[n - 1] && target && !isFinal) {
      const centerTime = ((target.source + target.destination) / 2 - info.sourceStart) / rate;
      const motion = Math.abs(target.destination - target.source) / rate;
      if (centerTime >= 0 && centerTime < dur) {
        fades = true;
        $("#edges").classList.add("on");
        span = clamp(Math.max(beatLength(centerTime) * 3, motion * 2 + 0.4), minSpan, dur);
        center(centerTime);
        pos = from;
        // A requested grid position can fall in a rest. Never label a
        // neighboring unchanged onset as the subject of this move.
        selection = nearest((target.destination - info.sourceStart) / rate, true);
      }
    }
    // The initial observation and our own height changes follow a synchronous draw.
    new ResizeObserver(() => {
      if (
        plot.clientWidth !== w ||
        canvas.clientHeight !== h ||
        (window.devicePixelRatio || 1) !== drawnRatio ||
        (!pair && overview.clientWidth !== overviewWidth)
      ) draw();
    }).observe(plot);
    new MutationObserver(draw).observe($("#inspector"), {
      attributes: true,
      attributeFilter: ["hidden"],
    });
    paint();
  }
  let overviewWidth = 0;
  const mini = $("#mini"),
    miniHead = $("#miniHead"),
    overview = $("#overview"),
    viewport = $("#viewport"),
    box = $("#boxZoom");
  const minSpan = Math.min(0.18, dur),
    logRange = Math.log(dur / minSpan);
  let savedView,
    gesture = null,
    skipClick = false,
    miniKey = "",
    detached = false;
  function overviewDraw() {
    $("#timeline").hidden = $("#zoomTools").hidden = pair;
    if (pair) return;
    const width = overview.clientWidth,
      dpr = devicePixelRatio || 1;
    overviewWidth = width;
    const z = dur / span;
    scale.value = logRange ? (1000 * Math.log(z)) / logRange : 0;
    paintSlider(scale);
    $("#factor").textContent = z.toFixed(1) + "×";
    scale.setAttribute("aria-valuetext", z.toFixed(1) + "×");
    $("#minus").disabled = span >= dur;
    $("#plus").disabled = span <= minSpan;
    canvas.classList.toggle("pan", span < dur);
    viewport.style.left = (100 * from) / dur + "%";
    viewport.style.width = (100 * span) / dur + "%";
    if (miniKey === width + "-" + dpr + comparison()) return;
    miniKey = width + "-" + dpr + comparison();
    const ctx = mini.getContext("2d"),
      { columns, peak, ch } = get(comparison());
    const values = columns(width, (x) => Math.floor((x * frames) / width) * ch);
    resetCanvas(ctx, Math.floor(width * dpr), Math.floor(52 * dpr), dpr);
    ctx.fillStyle = (window.bakDisplay ? edited : sides[0]) + "b0";
    for (let i = 0; i < width; i++) {
      const amp = Math.max(-values[2 * i], values[2 * i + 1]);
      const height = (amp / peak) * 16;
      ctx.fillRect(i, 31 - height, 1, 2 * height);
    }
    ctx.font = "11px system-ui";
    if (bars) {
      let nextLabel = 0;
      for (const [i, [start, , number]] of bars.entries()) {
        const px = width * start / frames;
        const end = width * (bars[i + 1]?.[0] ?? frames) / frames;
        ctx.fillStyle = barLine;
        ctx.fillRect(px, 0, 1, 48);
        if (px >= nextLabel) {
          ctx.fillStyle = muted;
          ctx.fillText(number, px + 5, 13);
          nextLabel = px + 12 + String(number).length * 7;
        }
        if (active.includes(number)) {
          ctx.fillStyle = amber;
          ctx.fillRect(px + 2, 48, Math.max(1, end - px - 4), 2);
        }
      }
      return;
    }
    const dx = (width * bar) / dur;
    for (let i = 0; i * bar < dur - 0.001; i++) {
      ctx.fillStyle = barLine;
      ctx.fillRect(i * dx, 0, 1, 48);
      if (i % Math.ceil(29 / dx) === 0) {
        ctx.fillStyle = muted;
        ctx.fillText(first + i, i * dx + 5, 13);
      }
      if (active.includes(first + i)) {
        ctx.fillStyle = amber;
        ctx.fillRect(i * dx + 2, 48, dx - 4, 2);
      }
    }
  }
  function view(start, length, anchor) {
    span = clamp(length, minSpan, dur);
    from = clamp(start, 0, dur - span);
    detached = playing && span < dur;
    if (!playing && !between(pos)) pos = from;
    if (anchor != null) selection = nearest(anchor);
    else if (!selection || !between(selection.bx)) selection = nearest(from + span / 2);
    paint();
  }
  function zoom(length, fraction) {
    if (fraction == null) {
      const t = playing ? now() : (selection?.bx ?? now());
      fraction = between(t) ? (t - from) / span : 0.5;
    }
    view(from + (span - clamp(length, minSpan, dur)) * fraction, length);
  }
  function timelineSetup() {
    $("#resetView").onclick = () => (loopActive ? windowButton.click() : view(0, dur));
    $("#minus").onclick = () => zoom(span * 2);
    $("#plus").onclick = () => zoom(span / 2);
    scale.oninput = () =>
      zoom(+scale.value === 1000 ? minSpan : dur * Math.exp((-logRange * scale.value) / 1000));
    canvas.addEventListener(
      "wheel",
      (e) => {
        if (pair || gesture) return;
        e.preventDefault();
        const u = clamp(
          (e.clientX - canvas.getBoundingClientRect().left - left) / (right - left),
          0,
          1,
        );
        if (Math.abs(e.deltaX) > Math.abs(e.deltaY))
          view(from + (span * e.deltaX) / (right - left), span);
        else
          zoom(
            span *
              Math.exp(
                clamp(e.deltaY * (e.deltaMode ? 16 : 1) * (e.ctrlKey ? 0.012 : 0.003), -0.8, 0.8),
              ),
            u,
          );
      },
      { passive: false },
    );
    for (const node of [overview, canvas]) {
      const miniMode = node === overview;
      const local = (e) => e.clientX - node.getBoundingClientRect().left - (miniMode ? 0 : left);
      const width = () => (miniMode ? node.clientWidth : right - left);
      function action(px) {
        if (!miniMode) return span === dur ? "select" : "pan";
        const a = (from / dur) * width(),
          b = ((from + span) / dur) * width();
        const edge = Math.min(9, (b - a) / 3);
        if (Math.abs(px - a) < edge) return "start";
        if (Math.abs(px - b) < edge) return "end";
        return px > a && px < b && span < dur ? "move" : "select";
      }
      node.addEventListener("pointerdown", (e) => {
        if (!miniMode) skipClick = false;
        if (pair || (!miniMode && wiping) || e.button !== 0 || gesture) return;
        const px = local(e);
        if (px < 0 || px > width()) return;
        gesture = { node, id: e.pointerId, px, from, span, type: action(px), moved: false };
        if (e.isTrusted) node.setPointerCapture(e.pointerId);
      });
      node.addEventListener("pointermove", (e) => {
        const g = gesture,
          px = clamp(local(e), 0, width());
        if (!g) {
          if (miniMode)
            node.style.cursor =
              { start: "ew-resize", end: "ew-resize", move: "grab" }[action(px)] || "crosshair";
          return;
        }
        if (g.node !== node || g.id !== e.pointerId) return;
        if (!g.moved && Math.abs(px - g.px) < 4) return;
        g.moved = true;
        clearHover();
        const dt = ((px - g.px) / width()) * (miniMode ? dur : g.span);
        if (g.type === "pan" || g.type === "move") view(g.from + (miniMode ? dt : -dt), g.span);
        if (g.type === "start") {
          const a = clamp(g.from + dt, 0, g.from + g.span - minSpan);
          view(a, g.from + g.span - a);
        }
        if (g.type === "end") view(g.from, Math.min(dur - g.from, g.span + dt));
        if (g.type === "select") {
          const a = Math.min(g.px, px),
            size = Math.abs(px - g.px);
          if (miniMode) view((a / width()) * dur, (size / width()) * dur);
          else {
            box.hidden = false;
            box.style.left = left + a + "px";
            box.style.width = size + "px";
          }
        }
      });
      function finish(e) {
        const g = gesture;
        if (!g || g.node !== node || g.id !== e.pointerId) return;
        gesture = null;
        box.hidden = true;
        if (e.type === "pointercancel") return;
        const px = clamp(local(e), 0, width());
        if (!miniMode) {
          skipClick = g.moved;
          if (g.moved && g.type === "select")
            view((Math.min(g.px, px) / width()) * dur, (Math.abs(g.px - px) / width()) * dur);
        } else if (!g.moved) jump(Math.min(dur - 1 / rate, (px / width()) * dur));
      }
      node.addEventListener("pointerup", finish);
      node.addEventListener("pointercancel", finish);
    }
  }
  /* INTERACTIVE */
  return { mount, pcm, update, follow, range, paint, redraw, syncVersion };
})();
