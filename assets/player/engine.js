const $ = (s) => document.querySelector(s);
const tr = (key) => localeStrings[key] ?? key;
function paintSlider(input) {
  const ratio = (input.valueAsNumber - Number(input.min)) / (Number(input.max) - Number(input.min));
  input.parentElement.style.setProperty("--fill", ratio * 100 + "%");
}
let ko = document.documentElement.lang === "ko";
// Bind labels once while mounting. Reword the existing controls in place so
// switching languages never reopens audio or rewrites a musician's decisions.
const labelUpdates = [];
function onLanguage(update) {
  update();
  if (window.bakDisplay) labelUpdates.push(update);
}
let repaintDisplay = () => {};
const barText = (v) => (ko ? v + "마디" : "Bar " + v);
const barRange = (v) => (/^-?\d+$/.test(v) ? barText(v) : ko ? v + "마디" : "Bars " + v);
const beatText = (v) => (ko ? v + "박" : "beat " + v);
const pad = (i) => String(i).padStart(2, "0");
const n = project.ranges[Number(location.search.slice(1)) - 1]
  ? Number(location.search.slice(1))
  : 1;
const count = project.ranges.length;
const isFinal = project.mode === "final";
const storage = project.storage || "drum-review:" + project.song;
const reviewKey = (i) => storage + ":version:" + i;
const validVersion = (v) => typeof v === "string" && /^[A-Z]$/.test(v);
const approvalText = (v) => (ko ? v + " 승인" : "Approved " + v);
const titleFor = (i) => window.bakDisplay?.section(i)?.title ?? project.titles?.[i] ?? "";
const ranges = (i) => barRange(project.ranges[i - 1]);
const menu = $("#menu");
onLanguage(() => {
  document.title = project.song + " · " + ranges(n) + " · BakTune";
  const instrumentName = { drums: tr("Drums"), guitar: ko ? "기타" : "Guitar", bass: ko ? "베이스" : "Bass" };
  $("#song").textContent = [project.song, instrumentName[project.instrument]].filter(Boolean).join(" · ");
  $("#song").title = $("#song").textContent;
  $("#bars").textContent = ranges(n);
  $("#sectionName").textContent = titleFor(n);
  menu.setAttribute("aria-label", tr("Sections") + " " + pad(n) + " / " + pad(count));
});
$("#bpm").textContent = project.bpm + " BPM";
menu.querySelector("span").textContent = pad(n) + " / " + pad(count);
$("#arrows").hidden = count === 1;
$("#next").href = "?" + ((n % count) + 1);
$("#prev").href = "?" + (n === 1 ? count : n - 1);
$("#source").textContent = project.source || "";
$("#help").onclick = () => window.bakDisplay?.shortcuts
  ? window.bakDisplay.shortcuts()
  : $("#guide").showModal();
$("#mobileHelp").onclick = $("#help").onclick;
$("#retry").onclick = () => location.reload();
$("#reviewHelp").hidden = isFinal;
menu.onclick = () => {
  $("#sections").showModal();
  menu.setAttribute("aria-expanded", "true");
  const current = $("nav .on");
  current?.focus({ preventScroll: true });
  current?.scrollIntoView({ block: "center" });
};
$("#sections").onclose = () => {
  menu.setAttribute("aria-expanded", "false");
  menu.focus({ preventScroll: true });
};
new ResizeObserver(() =>
  document.documentElement.style.setProperty("--head", $("#topbar").offsetHeight + "px"),
).observe($("#topbar"));
for (const dialog of document.querySelectorAll("dialog")) {
  dialog.addEventListener("click", (e) => {
    if (e.target !== dialog || !dialog.matches(":modal")) return;
    const r = dialog.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
      dialog.close();
  });
}

function readSaved(i) {
  try {
    const saved = window.bakHost ? window.bakHost.read(i) : JSON.parse(localStorage.getItem(reviewKey(i)));
    if (
      saved &&
      typeof saved === "object" &&
      !Array.isArray(saved) &&
      (saved.approved == null || validVersion(saved.approved))
    )
      return saved;
    if (saved != null) throw Error("Invalid review");
    return null;
  } catch {
    return { unknown: true, invalid: true };
  }
}
function readReview(i) {
  if (isFinal) return {};
  const saved = readSaved(i);
  if (saved) return saved;
  if (window.bakHost) return { approved: null, unknown: false, flag: false };
  let old;
  try {
    old = JSON.parse(localStorage.getItem(storage))?.[i];
  } catch {}
  const known = project.confirmed?.[i];
  return {
    approved: validVersion(known) ? known : null,
    unknown: old === "done" && !known,
    flag: old === "flag",
  };
}
function snapshot() {
  return {
    schema: 2,
    project: storage,
    mode: project.mode,
    saved: Object.fromEntries(project.ranges.map((_, i) => [i + 1, readSaved(i + 1)])),
    confirmed: project.confirmed || {},
    ...(project.instrument ? { performance: Object.fromEntries(project.ranges.map((_, i) => {
      try { return [i + 1, JSON.parse(localStorage.getItem(storage + ":performance:" + (i + 1)))]; }
      catch { return [i + 1, null]; }
    })) } : {}),
  };
}
let ratings = project.ranges.map((_, i) => readReview(i + 1));
let refreshReview = () => {};
let currentDigests = null;
function changed(r, i) {
  if (!r.approved) return false;
  if (i === n && currentDigests && (info.dryHashes?.[r.approved] ?? null) !== (r.drySha256 ?? null))
    return true;
  const hashes = i === n && currentDigests ? currentDigests : project.hashes?.[i];
  return !!hashes && (!hashes[r.approved] || r.sha256 !== hashes[r.approved]);
}
function statuses() {
  $("nav").replaceChildren();
  project.ranges.forEach((name, i) => {
    const a = document.createElement("a");
    a.href = "?" + (i + 1);
    const number = document.createElement("span"),
      state = document.createElement("small"),
      label = document.createElement("div");
    number.textContent = pad(i + 1);
    const r = ratings[i];
    state.textContent = [
      changed(r, i + 1) || r.unknown ? tr("Check") : r.approved ? approvalText(r.approved) : "",
      r.flag ? tr("Revisit") : "",
    ]
      .filter(Boolean)
      .join(" · ");
    label.textContent = barRange(name);
    if (titleFor(i + 1)) {
      const title = document.createElement("strong");
      title.textContent = titleFor(i + 1);
      label.append(title);
    }
    a.append(number, label, state);
    if (i + 1 === n) a.setAttribute("aria-current", "page");
    a.classList.toggle("on", i + 1 === n);
    $("nav").append(a);
  });
  $("#progress").textContent =
    ratings.filter((r, i) => r.approved && !changed(r, i + 1) && !r.flag && !r.unknown).length +
    " / " +
    count +
    " " +
    tr("approved");
  refreshReview();
}
window.addEventListener("storage", (e) => {
  if (e.key === null || e.key === storage || e.key.startsWith(storage + ":version:")) {
    ratings = project.ranges.map((_, i) => readReview(i + 1));
    statuses();
  }
});
statuses();
window.bakDisplay?.observe((changedLanguage) => {
  if (changedLanguage) {
    ko = document.documentElement.lang === "ko";
    for (const update of labelUpdates) update();
    statuses();
  }
  repaintDisplay(changedLanguage);
});
const script = document.createElement("script");
script.src = pad(n) + "/data.js";
script.onerror = () => {
  $("#loading").hidden = false;
  $("#retry").hidden = false;
  onLanguage(() => {
    $("#loading span").textContent = tr("Cannot load this section. Check the audio files.");
  });
};
script.onload = () =>
  init().catch((err) => {
    script.onerror();
    console.error(err);
  });
if (window.bakHost?.data) {
  window.bakHost.data(n).then((part) => {
    // Project files contain JSON values only. Never run a saved project's JS.
    window.info = part.info;
    window.audio = part.audio.slice();
    return init();
  }).catch((err) => { script.onerror(); console.error(err); });
} else document.head.append(script);
async function init() {
  const {
    lo,
    hi,
    first,
    title,
    desc,
    steps = [],
    cues = [],
    tracks,
    frames,
    rate,
    active = [],
  } = info;
  const bar = (60 * project.beats) / project.bpm,
    dur = frames / rate,
    vol = $("#volume");
  // Beat positions are shared by the click, time display and both waveform views.
  const mapped = info.beatMap;
  function beatAt(seconds) {
    if (!mapped) return null;
    const frame = seconds * rate + 1e-6;
    let lo = 0, hi = mapped.length;
    while (lo + 1 < hi) {
      const mid = (lo + hi) >> 1;
      if (mapped[mid][0] <= frame) lo = mid;
      else hi = mid;
    }
    return mapped[lo];
  }
  const versions = new Set(tracks.filter((t) => t.version).map((t) => t.key));
  const playable = [...versions].filter(validVersion).sort();
  if (
    (isFinal
      ? playable.length !== 1 || versions.size !== 1
      : !versions.has("A") || !versions.has("B")) ||
    !frames ||
    !rate ||
    audio.length !== tracks.length ||
    new Set(tracks.map((t) => t.key)).size !== tracks.length ||
    (info.n != null && Number(info.n) !== n)
  )
    throw Error("Invalid section");
  const backing = tracks.filter((t) => !t.version);
  const alternatives = info.alternatives || {};
  function joinWarning(id) {
    const alt = alternatives[id];
    if (!alt?.review) return "";
    if (info.quality?.[id]?.status === "UNKNOWN")
      return ko ? "측정이 어려운 부분이 있어요. 두 연결부를 들어보세요." : "Limited evidence. Listen through both joins.";
    const labels = ko
      ? { attack: "음 시작과 페이드 겹침", repeat: "음 중복 가능성", reused: "같은 원음 반복", skip: "음 누락 가능성", spacing: "좁은 음 간격", tail: "잔향 감소", phase: "모노 합산 변화", decay: "울림 감소", peak: "최대 레벨 초과" }
      : { attack: "Attack in fade", repeat: "Possible repeat", reused: "Repeated audio", skip: "Possible missing note", spacing: "Close attacks", tail: "Tail dip", phase: "Mono sum change", decay: "Decay loss", peak: "Full scale reached" };
    const cues = (alt.warnings || []).map(key => labels[key]).filter(Boolean);
    return [ko ? "접합부 청취 권장" : "Check joins", ...cues].join(" · ");
  }
  function joinReport(id) {
    const report = $("#joinReport");
    if (report.dataset.version === id && report.lang === document.documentElement.lang) return;
    report.dataset.version = id;
    report.lang = document.documentElement.lang;
    report.replaceChildren();
    const facts = info.quality?.[id];
    report.hidden = !facts || isFinal;
    if (report.hidden) return;
    const title = document.createElement("b");
    title.textContent = id === "A"
      ? (ko ? "A · 원본" : "A · Original")
      : id + (ko ? " · 연결부 검사" : " · Join checks");
    report.append(title);
    if (id === "A") return;
    const labels = ko
      ? { PASS:"통과", REVIEW:"청취 권장", UNKNOWN:"근거 부족", "N/A":"해당 없음" }
      : { PASS:"Passed", REVIEW:"Listen again", UNKNOWN:"Limited evidence", "N/A":"Not applicable" };
    const ms = (seconds) => Number((seconds * 1000).toFixed(2)) + " ms";
    function fact(name, value, warn = false) {
      const row = document.createElement("div");
      const text = document.createElement("span");
      row.textContent = name;
      text.textContent = value;
      if (warn) text.className = "amber";
      row.append(text);
      report.append(row);
    }
    if (facts.intent) {
      const { source, destination } = facts.intent;
      fact(ko ? "이동" : "Move", (destination > source ? "+" : "") + ms((destination - source) / rate));
    }
    const cuts = alternatives[id]?.cuts || [];
    if (cuts.length)
      fact(ko ? "크로스페이드" : "Crossfades", cuts.map(([, duration]) => ms(duration)).join(" · "));
    for (const [label, status] of [
      [ko ? "원본 무결성" : "Source integrity", facts.integrity],
      [ko ? "채널 위상" : "Channel phase", facts.phase?.status],
      [ko ? "잔향" : "Decay", facts.decay?.status],
    ]) {
      const known = Object.hasOwn(labels, status) ? status : "UNKNOWN";
      fact(label, labels[known], known === "UNKNOWN" || known === "REVIEW");
    }
  }
  const variants = playable.filter((k) => !["A", "B", "C"].includes(k));
  // Hash, display and play the same decoded WAV bytes for this section.
  const decoded = [];
  function trackBytes(index) {
    if (decoded[index]) return decoded[index];
    if (Uint8Array.fromBase64) decoded[index] = Uint8Array.fromBase64(audio[index]);
    else {
      const binary = atob(audio[index]);
      const out = new Uint8Array(binary.length);
      for (let i = 0; i < out.length; i++) out[i] = binary.charCodeAt(i);
      decoded[index] = out;
    }
    // Keep the bytes shared by verification, drawing and playback. The
    // encoded copy belongs to this section and is no longer needed.
    audio[index] = null;
    return decoded[index];
  }
  if (!isFinal && (globalThis.crypto?.subtle || window.bakHost)) {
    currentDigests = {};
    for (const id of playable) {
      const index = tracks.findIndex((t) => t.key === id);
      const digest = globalThis.crypto?.subtle
        ? await crypto.subtle.digest("SHA-256", trackBytes(index))
        : window.bakHost.digest(trackBytes(index));
      currentDigests[id] = Array.from(new Uint8Array(digest), (b) =>
        b.toString(16).padStart(2, "0"),
      ).join("");
    }
  }
  const legacy = { vox: "vocal", tick: "click" };
  for (const t of backing) {
    t.role =
      t.role ??
      info.roles?.[t.key] ??
      project.roles?.[t.key] ??
      (Object.hasOwn(legacy, t.key) ? legacy[t.key] : "part");
    t.defaultOn = t.enabled ?? t.role !== "click";
  }
  const clicks = backing.filter((t) => t.role === "click");
  const parts = backing.filter((t) => t.role !== "click");
  const clickToggle = $("#clickToggle"), clickVolume = $("#clickVolume");
  const clickKey = storage + ":metronome";
  let clickOn = clicks.some((t) => t.defaultOn);
  try {
    const saved = JSON.parse(localStorage.getItem(clickKey));
    if (typeof saved?.on === "boolean") clickOn = saved.on;
    if (Number.isFinite(saved?.db)) clickVolume.value = saved.db;
  } catch {}
  function changeClick(on) {
    clickOn = on;
    try {
      localStorage.setItem(clickKey, JSON.stringify({ on, db: Number(clickVolume.value) }));
    } catch {}
    mix();
  }
  clickToggle.onclick = () => changeClick(!clickOn);
  clickVolume.oninput = () => changeClick(true);
  const vocals = parts.filter((t) => t.role === "vocal");
  const vox = vocals[0];
  const available = new Map(backing.map((t) => [t.key, t]));
  const defaults = parts
    .filter((t) => !["vocal", "click"].includes(t.role))
    .slice(0, 3)
    .map((t) => ({ key: t.key }));
  const configured = info.lanes ?? project.lanes ?? defaults;
  const catalog = new Map(configured.map((l, index) => [l.key, { ...l, index }]));
  for (const t of backing)
    if (!catalog.has(t.key)) catalog.set(t.key, { key: t.key, visible: false, index: -1 });
  const choices = [...catalog.values()]
    .filter((l) => available.has(l.key))
    .map((l, i) => {
      const label = l.label || available.get(l.key).label;
      return { ...l, label, short: l.short || label, visible: l.visible ?? i < 3 };
    });
  let lanes = choices.filter((l) => l.visible);
  $("#lanePicker").hidden = !choices.length;
  for (const lane of choices) {
    const el = document.createElement("button");
    el.textContent = lane.label;
    function refresh() {
      el.classList.toggle("on", lane.visible);
      el.setAttribute("aria-pressed", lane.visible);
    }
    el.onclick = () => {
      lane.visible = !lane.visible;
      refresh();
      lanes = choices.filter((l) => l.visible);
      scope.paint();
    };
    refresh();
    $("#laneOptions").append(el);
  }
  const legacyPairs = [
    { id: "oh", label: tr("Overheads"), a: "ohA", b: "ohB" },
    { id: "tom", label: tr("Toms"), a: "tomA", b: "tomB" },
  ];
  const pairs = (info.pairs ?? project.pairs ?? legacyPairs).filter(
    (p) => versions.has(p.a) && versions.has(p.b) && p.a !== p.b,
  );
  const groups = new Map();
  const viewPair = () => groups.get(mode);
  const key = "drum-player:" + project.song;
  try {
    vol.value = localStorage.getItem(key) ?? 0;
  } catch {}
  onLanguage(() => {
    const sectionTitle = titleFor(n) || (title && title !== tr("Final") && title !== tr("Approved master") ? title : "");
    const description = window.bakDisplay?.section(n)?.description ?? desc;
    $("#sectionName").textContent = sectionTitle;
    $("#bars").title = [project.song, ranges(n), sectionTitle].filter(Boolean).join(" · ");
    $("#note").textContent = [description, project.notes?.[n]].filter(Boolean).join(" ");
  });
  $("#compactPlay").onclick = $("#toolPlay").onclick = () => $("#play").click();
  $("#note").hidden = !project.notes?.[n] && desc === project.source;
  $("#review").hidden =
    $("#records").hidden =
    $("#ab").hidden =
    $(".viewModes").hidden =
      isFinal;
  $("#stepList").hidden = !steps.length;
  for (const [b, q, d] of steps) {
    const row = document.createElement("div");
    onLanguage(() => {
      row.textContent = barText(b) + " " + beatText(1 + q / 4) + "  " +
        (d ? (d > 0 ? "+" : "") + d + " ms" : tr("Unchanged"));
    });
    $("#steps").append(row);
  }
  const drawer = $("#drawer"),
    compact = matchMedia("(max-width:1079px)");
  let current = null;
  const triggers = [...document.querySelectorAll("[data-panel]")];
  for (const btn of triggers) {
    const tab = document.createElement("button");
    onLanguage(() => {
      tab.textContent = btn.textContent;
      if (current === btn.dataset.panel) $("#panelTitle").textContent = btn.textContent;
    });
    tab.onclick = () => panel(btn.dataset.panel);
    $("#mobileTabs").append(tab);
  }
  function panel(id) {
    const previous = current;
    current = id;
    const trigger = triggers.find((btn) => btn.dataset.panel === id);
    if (trigger) {
      $("#panelTitle").textContent = trigger.textContent;
      if (!drawer.open) {
        if (compact.matches) drawer.showModal();
        else drawer.show();
      }
      if (previous !== id) drawer.scrollTop = 0;
    } else if (drawer.open) {
      drawer.close();
      triggers.find((btn) => btn.dataset.panel === previous)?.focus({ preventScroll: true });
    }
    for (const [i, tab] of [...$("#mobileTabs").children].entries()) {
      tab.classList.toggle("on", triggers[i] === trigger);
      tab.setAttribute("aria-pressed", triggers[i] === trigger);
    }
    document.body.classList.toggle("docked", !!id && !compact.matches);

    for (const btn of document.querySelectorAll("[data-panel]")) {
      const on = btn.dataset.panel === id;
      btn.setAttribute("aria-expanded", on);
      btn.classList.toggle("on", on);
      $("#" + btn.dataset.panel).hidden = !on;
    }
  }
  for (const btn of document.querySelectorAll("[data-panel]")) {
    const id = btn.dataset.panel;
    btn.setAttribute("aria-controls", id);
    btn.onclick = () => panel($("#" + id).hidden ? id : null);
  }
  $("#closePanel").onclick = () => panel(null);
  drawer.onclose = () => {
    if (!drawer.open && current) panel(null);
  };
  compact.onchange = () => {
    if (current) {
      drawer.close();
      panel(current);
    }
  };
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && current && !$("dialog:modal")) panel(null);
  });
  panel(null);
  $("#focus").hidden = !pairs.length && !versions.has("invB");
  $("#solo").hidden = !parts.length;
  $("#edges").hidden = !(info.localCuts ?? timing.cuts).length;
  const playGlyph = $("#play svg").cloneNode(true);
  const playPath = playGlyph.querySelector("path").getAttribute("d");
  function playIcon(on) {
    const label = on ? tr("Pause") : tr("Play");
    for (const btn of document.querySelectorAll(".playToggle")) {
      btn.title = label;
      btn.setAttribute("aria-label", label);
      btn.querySelector("path").setAttribute("d", on ? "M5 5a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1ZM14 5a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-3a1 1 0 0 1-1-1Z" : playPath);
    }
  }
  function cueIcon(el, label, showName = true) {
    el.title = label;
    el.setAttribute("aria-label", label);
    el.replaceChildren(playGlyph.cloneNode(true));
    if (showName) el.append(label);
    else el.classList.add("cueIcon");
    return el;
  }
  function button(parent, id, label, fn) {
    const el = document.createElement("button");
    el.id = id;
    el.textContent = label;
    el.onclick = fn;
    $(parent).append(el);
    return el;
  }
  const preferred =
    !changed(ratings[n - 1], n) && playable.includes(ratings[n - 1].approved)
      ? ratings[n - 1].approved
      : project.preferred?.[n];
  let mode = "kit",
    version = isFinal ? playable[0] : playable.includes(preferred) ? preferred : "B",
    ctx,
    buf,
    src = [],
    gain = [],
    start = 0,
    pos = 0,
    playing = false,
    repeat = true,
    master,
    stereoBus,
    monoBus;
  if (window.bakHost) window.bakHost.isPlaying = () => playing;
  let lastComparison = version === "A" ? "B" : version;
  $("#kit").onclick = () => {
    mode = "kit";
    mix();
  };
  for (const [i, p] of pairs.entries()) {
    const id = ["oh", "tom"].includes(p.id) && !groups.has(p.id) ? p.id : "mic-" + i;
    groups.set(id, p);
    const option = button("#focus", id, p.label, () => {
      mode = mode === id ? "kit" : id;
      if (!["A", "B"].includes(version)) version = "B";
      mix();
    });
    if (legacyPairs.includes(p)) {
      onLanguage(() => { option.textContent = tr(p.id === "oh" ? "Overheads" : "Toms"); });
    }
  }
  if (versions.has("invB"))
    button("#focus", "inv", tr("Flip snare bottom"), () => {
      mode = mode === "inv" ? "kit" : "inv";
      version = "B";
      mix();
    });
  const review = () => ratings[n - 1];
  const done = $("#done"),
    flag = $("#flag"),
    recall = $("#recall");
  async function saveReview(change) {
    if (isFinal) return;
    const previous = readReview(n);
    if (previous.invalid || JSON.stringify(previous) !== JSON.stringify(review())) {
      $("#saveError").hidden = false;
      ratings[n - 1] = previous;
      statuses();
      return;
    }
    const next = { ...previous, ...change };
    const event = {
      at: new Date().toISOString(),
      before: previous.approved ?? null,
      beforeSha256: previous.sha256 ?? null,
      approved: next.approved ?? null,
      sha256: next.sha256 ?? null,
      drySha256: next.drySha256 ?? null,
      flag: !!next.flag,
    };
    next.history = [...(previous.history || []), event];
    try {
      if (window.bakHost) {
        document.body.inert = true;
        await window.bakHost.save(n, next);
      } else localStorage.setItem(reviewKey(n), JSON.stringify(next));
    } catch {
      $("#saveError").hidden = false;
      return;
    } finally {
      if (window.bakHost) document.body.inert = false;
    }
    $("#saveError").hidden = true;
    ratings[n - 1] = window.bakHost ? readReview(n) : next;
    statuses();
  }
  refreshReview = () => {
    const r = review(),
      approved = r.approved,
      stale = changed(r, n);
    const active = approved === version && !stale;
    const badge = $("#decision");
    badge.textContent = isFinal
      ? "✓ " + tr("Final")
      : stale || r.unknown
        ? tr("Check")
        : approved
          ? "✓ " + approvalText(approved)
          : tr("Pending");
    badge.classList.toggle("ready", isFinal || (!!approved && !stale));
    badge.classList.toggle("warn", !!stale || !!r.unknown);
    const listening = tr("Listening") + " " + version;
    $("#audition").setAttribute("aria-label", listening);
    $("#audition").hidden = isFinal;
    $("#audition span").textContent = version;
    $("#audition").classList.toggle("amber", version === "A");
    if (isFinal) return;
    for (const el of $("#ab").children) {
      const chosen = el.id === approved && !stale;
      el.classList.toggle("approved", chosen);
      el.setAttribute("aria-label", el.title + (chosen ? " · " + tr("approved") : ""));
    }
    recall.hidden = !approved || active || stale;
    recall.disabled = !playable.includes(approved);
    recall.textContent = approved ? tr("Hear") + " " + approved : "";
    done.disabled = mode !== "kit" || !currentDigests || !!r.invalid;
    done.classList.toggle("on", active);
    done.setAttribute("aria-pressed", active);
    done.textContent = done.disabled
      ? mode !== "kit"
        ? tr("Return to full kit")
        : tr("Approval unavailable")
      : active
        ? tr("Undo") + " " + version
        : approved && !stale
          ? approved + " → " + version + " " + tr("Approve")
          : tr("Approve") + " " + version;
    done.title = done.textContent;
    flag.classList.toggle("on", !!r.flag);
    flag.setAttribute("aria-pressed", !!r.flag);
    $("#unknown").hidden = !r.unknown && !stale && !!currentDigests;
    $("#unknown").textContent = !currentDigests
      ? tr("Use localhost to verify audio.")
      : stale
        ? tr("Audio changed or unverified. Listen again.")
        : tr("Check the previous approval");
    $("#history").replaceChildren();
    for (const item of [...(r.history || [])].reverse()) {
      const row = document.createElement("li");
      row.textContent =
        new Date(item.at).toLocaleString(document.documentElement.lang) +
        " · " +
        (item.before || "–") +
        " → " +
        (item.approved || "–") +
        (item.flag ? " · " + tr("Revisit") : "");
      row.title = item.sha256 || "";
      $("#history").append(row);
    }
  };
  done.onclick = () => {
    const undo = review().approved === version && !changed(review(), n);
    saveReview({
      approved: undo ? null : version,
      sha256: undo ? null : currentDigests[version],
      drySha256: undo ? null : (info.dryHashes?.[version] ?? null),
      unknown: false,
    });
  };
  flag.onclick = () => saveReview({ flag: !review().flag });
  recall.onclick = () => {
    if (playable.includes(review().approved)) $("#ab #" + review().approved)?.click();
  };
  $("#export").onclick = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(snapshot(), null, 2)], { type: "application/json" }),
    );
    a.download = "snapshot.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  let snapshotMix = null;
  if (!isFinal)
    for (const id of playable) {
      const t = tracks.find((t) => t.version && t.key === id);
      t.el = button("#ab", id, id, () => {
        if (version === id) revealVersion();
        version = id;
        if (mode === "inv" || !["A", "B"].includes(id)) mode = "kit";
        mix();
      });
      const span = document.createElement("span");
      onLanguage(() => {
        const label = window.bakHost
          ? window.bakHost.label(n, id)
          : t.label && t.label !== id
            ? t.label
            : { A: tr("Original"), B: tr("Edit"), C: tr("Previous") }[id] || "";
        span.textContent = label;
        t.el.title = [id + " " + label, joinWarning(id)].filter(Boolean).join(" · ");
      });
      if (span.textContent) t.el.append(span);
      if (alternatives[id]?.review) {
        const tag = document.createElement("span");
        tag.textContent = "⚠";
        t.el.append(tag);
      }
    }
  for (const [i, t] of parts.entries()) {
    t.on = t.defaultOn;
    t.el = button("#parts", "part-" + i, t.label, () => {
      snapshotMix = null;
      t.on = !t.on;
      mix();
    });
  }
  $("#ab").classList.toggle("many", playable.length > 3);
  const mono = button("#parts", "mono", tr("Mono"), () => {
    mono.classList.toggle("on");
    mix();
  });
  for (const [i, [label, sec]] of cues.entries())
    cueIcon(button("#cues", "fill" + (i + 1), "", () => {
      jump(sec);
      if (!playing) run();
    }), label);
  $("#solo").onclick = () => {
    if (parts.some((t) => t.on)) {
      snapshotMix = parts.map((t) => t.on);
      parts.forEach((t) => (t.on = false));
    } else {
      parts.forEach((t, i) => (t.on = snapshotMix?.[i] ?? t.defaultOn));
      snapshotMix = null;
    }
    mix();
  };
  $("#level").hidden = !vox;
  if (vox) vol.max = Math.min(...vocals.map((t) => t.boost ?? 0));
  vol.oninput = () => {
    if (!vocals.some((t) => t.on)) vocals.forEach((t) => (t.on = true));
    snapshotMix = null;
    try {
      localStorage.setItem(key, vol.value);
    } catch {}
    mix();
  };
  const strip = $("#ab");
  let shownVersion;
  function revealVersion() {
    const current = strip.querySelector(".on");
    if (!current || !strip.clientWidth) return;
    const a = current.getBoundingClientRect(), b = strip.getBoundingClientRect();
    if (a.left < b.left + 2 || a.right > b.right - 2)
      strip.scrollLeft += a.left - b.left - (b.width - a.width) / 2;
  }
  if (!isFinal) {
    const resizeStrip = new ResizeObserver(revealVersion);
    resizeStrip.observe(strip);
    window.addEventListener("resize", revealVersion);
  }

  function mixLabels() {
    const focus = viewPair();
    joinReport(version);
    const warning = joinWarning(version);
    $("#joinWarning").textContent = warning;
    $("#joinWarning").hidden = !warning;
    const silent = vox && !vocals.some((t) => t.on);
    $("#monitor").textContent = [
      mode === "kit"
        ? parts.length && parts.every((t) => !t.on)
          ? tr("Drums only")
          : silent
            ? tr("Vocals muted")
            : ""
        : $("#" + mode).textContent,
      mono.classList.contains("on") ? tr("Mono") : "",
    ]
      .filter(Boolean)
      .join(" · ");
    $("#status").textContent = focus
      ? tr("Isolated microphones")
      : mode === "inv"
        ? tr("Snare bottom inverted")
        : "";
    if (vox)
      $("#voice").textContent = focus
        ? ""
        : silent
          ? tr("Vocals muted")
          : vocals.length > 1
            ? tr("Vocals") + " " + vocals.filter((t) => t.on).length + " / " + vocals.length
            : active.length
              ? tr("Underlines mark vocal bars")
              : "";
  }

  function sliderGain(slider, readout) {
    const db = Number(slider.value);
    readout.textContent = (db > 0 ? "+" : "") + db + " dB";
    slider.setAttribute("aria-valuetext", readout.textContent);
    paintSlider(slider);
    return 10 ** (db / 20);
  }
  function mix() {
    refreshReview();
    const vocalGain = sliderGain(vol, $("#read"));
    const metronome = sliderGain(clickVolume, $("#clickRead"));
    const clickGain = clickOn ? metronome : 0;
    const focus = viewPair();
    if (version !== "A") lastComparison = version;
    const selected = focus
      ? version === "A"
        ? focus.a
        : focus.b
      : mode === "inv"
        ? "invB"
        : version;
    for (const el of $("#focus").children) el.classList.toggle("on", mode === el.id);
    mixLabels();
    $("#solo").disabled = vol.disabled = !!focus;
    parts.forEach((t) => (t.el.disabled = !!focus));
    $("#solo").classList.toggle(
      "on",
      parts.every((t) => !t.on),
    );
    for (const el of document.querySelectorAll("#focus button,#mono,#solo"))
      el.setAttribute("aria-pressed", el.classList.contains("on"));
    clickToggle.classList.toggle("on", clickOn);
    clickToggle.setAttribute("aria-pressed", clickOn);
    if (ctx && !clicks.length)
      gain[tracks.length].gain.setTargetAtTime(clickGain, ctx.currentTime, 0.004);
    if (ctx) {
      const fold = mono.classList.contains("on");
      const now = ctx.currentTime;
      stereoBus.gain.setTargetAtTime(fold ? 0 : 1, now, 0.004);
      monoBus.gain.setTargetAtTime(fold ? 0.5 : 0, now, 0.004);
    }
    tracks.forEach((t, i) => {
      const on = t.version ? t.key === selected : t.on && !focus;
      if (t.el) {
        const enabled = t.version ? t.key === version : on;
        t.el.classList.toggle("on", enabled);
        t.el.setAttribute("aria-pressed", enabled);
      }
      if (ctx)
        gain[i].gain.setTargetAtTime(
          t.role === "click" ? clickGain : on ? (t.role === "vocal" ? vocalGain : 1) : 0,
          ctx.currentTime,
          0.004,
        );
    });
    if (version !== shownVersion) {
      shownVersion = version;
      revealVersion();
    }
    // Embedded WebKit can defer animation frames while the window is occluded.
    // A user selection must update the canvas and the inspector immediately.
    scope.syncVersion();
    requestPaint();
  }
  let begin = 0,
    finish = dur;
  function now() {
    if (!playing) return pos;
    const t = Math.max(begin, ctx.currentTime - start);
    return t < finish ? t : begin + ((t - begin) % (finish - begin));
  }
  function suspendIfIdle() {
    if (!playing && ctx?.state === "running") void ctx.suspend();
  }
  function stop() {
    pos = now();
    playing = false;
    src.forEach((s) => s.stop());
    src = [];
    // A seek or loop change restarts synchronously on the same audio clock.
    queueMicrotask(suspendIfIdle);
    window.bakHost?.playback?.(false);
    window.bakHost?.paused?.();
    playIcon(false);
    requestPaint();
  }
  function run() {
    if (window.bakHost?.switching?.()) return;
    if (!ctx) {
      ctx = new AudioContext();
      ctx.onstatechange = suspendIfIdle;
      master = ctx.createGain();
      master.channelCountMode = "explicit";
      master.connect(ctx.destination);
      // Keep the output stereo. Changing its channel count mid-playback
      // can silence the WebKit monitor. Sum L and R at half gain instead.
      const input = ctx.createGain();
      input.channelCountMode = "explicit";
      input.channelCount = 2;
      stereoBus = ctx.createGain();
      monoBus = ctx.createGain();
      const fold = mono.classList.contains("on");
      stereoBus.gain.value = fold ? 0 : 1;
      monoBus.gain.value = fold ? 0.5 : 0;
      input.connect(stereoBus);
      stereoBus.connect(master);
      const split = ctx.createChannelSplitter(2);
      input.connect(split);
      split.connect(monoBus, 0);
      split.connect(monoBus, 1);
      monoBus.connect(master);
      buf = audio.map((_, index) => {
        const pcm = scope.pcm(index),
          channels = pcm.length / frames;
        const x = ctx.createBuffer(channels, frames, rate);
        for (let c = 0; c < channels; c++) {
          const a = x.getChannelData(c);
          for (let i = 0; i < frames; i++) a[i] = pcm[i * channels + c] / 32768;
        }
        const g = ctx.createGain();
        g.gain.value = 0;
        g.connect(input);
        gain.push(g);
        return x;
      });
      // Visible waveforms already own their PCM. Hidden lanes can recover it
      // exactly from the unmodified AudioBuffer on first display.
      if (buf.every((b) => typeof b.copyFromChannel === "function")) decoded.length = 0;
      if (!clicks.length) {
        // Render from absolute beat indices to avoid drift at fractional sample periods.
        const tick = ctx.createBuffer(1, frames, rate);
        const data = tick.getChannelData(0);
        const period = (rate * 60) / project.bpm;
        const count = mapped?.length ?? Math.ceil(frames / period);
        for (let beat = 0; beat < count; beat++) {
          const offset = mapped ? mapped[beat][0] : Math.round(beat * period);
          const downbeat = mapped ? mapped[beat][3] === 1 : beat % project.beats === 0;
          const hz = downbeat ? 1560 : 1040;
          const end = Math.min(frames - offset, Math.round(rate * 0.035));
          for (let j = 0; j < end; j++) {
            const seconds = j / rate;
            data[offset + j] = 0.105 * Math.sin(2 * Math.PI * hz * seconds) * Math.exp(-180 * seconds);
          }
        }
        const node = ctx.createGain();
        node.gain.value = 0;
        node.connect(input);
        gain.push(node);
        buf.push(tick);
      }
    }
    ctx.resume();
    mix();
    if (pos >= dur) pos = 0;
    [begin, finish] = scope.range(pos);
    const at = ctx.currentTime + 0.02;
    start = at - pos;
    src = buf.map((v, i) => {
      const s = ctx.createBufferSource();
      s.buffer = v;
      s.loop = repeat;
      s.loopStart = begin;
      s.loopEnd = finish;
      s.connect(gain[i]);
      if (repeat) s.start(at, pos);
      else s.start(at, pos, finish - pos);
      return s;
    });
    playing = true;
    window.bakHost?.playback?.(true);
    playIcon(true);
    requestPaint();
  }
  function jump(t, focus) {
    const live = playing;
    stop();
    pos = Math.max(0, Math.min(dur, t));
    scope.follow(pos, focus);
    if (live) run();
  }
  window.addEventListener("baktune-pause", () => {
    if (playing) stop();
  });
  $("#play").onclick = () => (playing ? stop() : run());
  $("#reset").onclick = () => jump(0);
  $("#loop").onclick = (e) => {
    repeat = !repeat;
    e.currentTarget.setAttribute("aria-pressed", repeat);
    e.currentTarget.classList.toggle("on", repeat);
    if (playing) {
      stop();
      run();
    }
  };
  document.onkeydown = (e) => {
    if (
      e.repeat ||
      e.metaKey ||
      e.ctrlKey ||
      e.altKey ||
      e.isComposing ||
      $("dialog:modal") ||
      e.target.matches("input,select,textarea,summary,[contenteditable]")
    )
      return;
    if (!e.shiftKey && ["ArrowLeft", "ArrowRight"].includes(e.key) && count > 1) {
      e.preventDefault();
      $(e.key === "ArrowLeft" ? "#prev" : "#next").click();
      return;
    }
    if (e.code === "Space") {
      if (e.target.matches("button:focus-visible")) return;
      e.preventDefault();
      $("#play").click();
      return;
    }
    if (e.key === "?") {
      $("#help").click();
      return;
    }
    const id = e.code.match(/^Key([A-Z])$/)?.[1];
    if (!isFinal && playable.includes(id)) {
      e.preventDefault();
      $("#" + id).click();
      return;
    }
    if (id === "V" && vox && !viewPair()) {
      const on = !vocals.some((t) => t.on);
      vocals.forEach((t) => (t.on = on));
      snapshotMix = null;
      mix();
    }
  };
  // Audio runs on its own clock. Coalesce view changes and stop polling when paused.
  let pending = null;
  function requestPaint() {
    if (pending === null && !document.hidden) pending = requestAnimationFrame(frame);
  }
  document.addEventListener("visibilitychange", requestPaint);
  /* WAVES */
  let last = "";
  const clock = document.createTextNode(""),
    position = document.createElement("span");
  $("#time").append(clock, position);
  function frame() {
    pending = null;
    if (playing && !repeat && ctx.currentTime - start >= finish) {
      stop();
      pos = begin;
    }
    paintClock();
    if (playing) requestPaint();
  }
  function paintClock() {
    const t = now();
    scope.update(t);
    const absolute = t + (info.originSec ?? (first - 1) * bar);
    const ms = Math.round(Math.abs(absolute) * 1000);
    const label =
      (absolute < 0 ? "−" : "") +
      pad(Math.floor(ms / 60000)) +
      ":" +
      pad(Math.floor(ms / 1000) % 60) +
      "." +
      String(ms % 1000).padStart(3, "0");
    if (label !== last) {
      clock.data = last = label;
      const marker = beatAt(t);
      if (marker) {
        const tempo = marker[4] + " BPM · " + marker[5];
        if ($("#bpm").textContent !== tempo) $("#bpm").textContent = tempo;
      }
      const location =
        barText(marker ? marker[2] : first + Math.floor(t / bar)) +
        " · " +
        beatText(marker ? marker[3] : 1 + Math.floor(((t % bar) * project.beats) / bar));
      if (position.textContent !== location) position.textContent = location;
    }
  }
  statuses();
  mix();
  $("#loading").hidden = true;
  $("main").hidden = $("#deck").hidden = false;
  scope.mount();
  repaintDisplay = (changedLanguage) => {
    if (changedLanguage) {
      mono.textContent = tr("Mono");
      if ($("#inv")) $("#inv").textContent = tr("Flip snare bottom");
      playIcon(playing);
      mixLabels();
      revealVersion();
      last = "";
    }
    scope.redraw(changedLanguage);
    paintClock();
  };
  paintClock();
  if (location.hash === "#pair" && !$("#pair").hidden) $("#pair").click();
  requestPaint();
}
