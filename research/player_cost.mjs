// Offline synthetic A/B probe. No playback, network, or project files.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { createHash } from "node:crypto";

function source(root) {
  const read = (name) => readFileSync(join(root, name + ".js"), "utf8");
  const part = (file, start, end) => {
    const src = read(file),
      lo = src.indexOf(start),
      hi = src.indexOf(end, lo);
    if (lo < 0 || hi < 0) throw Error(file + " changed");
    return src.slice(lo, hi);
  };
  return [
    read("peaks"),
    part("waves", "const x = (t)", "function detail("),
    part("waves", "function resetCanvas(", "function redraw("),
    part("interact", "let wiping =", "function emphasis("),
  ].join("\n");
}

function fixture(canvas, ratio, pair, width, laneCount, beats = 0) {
  const c = canvas.getContext("2d"),
    plot = { clientWidth: width };
  const window = { devicePixelRatio: ratio, bakDisplay: true };
  const document = { querySelectorAll: () => [] };
  const el = {
    hidden: false,
    style: {},
    classList: { contains: () => false, toggle() {} },
    setAttribute() {},
  };
  const $ = () => el;
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const tr = String,
    barRange = tr,
    barText = tr,
    hitName = tr;
  const requestPaint = () => {},
    overviewDraw = () => {},
    drawPerformance = () => {};
  const beatAt = () => null,
    comparison = () => "B",
    viewPair = () => null;
  const lanes = Array.from({ length: laneCount }, (_, index) => ({
    label: "Guitar",
    short: "G",
    key: String(index),
    index,
  }));
  const rate = 48000,
    span = 2,
    from = 0,
    mounted = true;
  const mapped = beats ? Array.from({length: beats}, (_, i) => [
    i * rate / 2, (i + 1) * rate / 2, Math.floor(i / 4) + 1, i % 4 + 1
  ]) : false,
    first = 1,
    bar = 2,
    beat = 0.5,
    division = 16;
  const isFinal = false,
    mode = "kit",
    overlay = false,
    fades = true;
  const cuts = [
    [0.51, 0.04, 5],
    [1.11, 0.13, 5],
  ];
  const demo = [1, 3].map((n) => [
    n,
    [
      [200, 220],
      [505, 495],
      [720, 710],
      [1330, 1350],
    ],
  ]);
  const pairLabels = ["A", "B", "C", "D"];
  const events = Array.from({ length: 16 }, (_, i) => ({
    a: (i + 0.25) / 8,
    bx: (i + 0.33) / 8,
    shift: 10,
    k: "Kick",
    grid: i / 8,
    other: lanes.map(() => 15),
  }));
  const selection = events[4];
  const muted = "#405165",
    ink = "#31404b",
    amber = "#ad6390",
    edited = "#5689a0";
  const beatLine = "#789abc",
    barLine = "#659bac",
    gridLine = "#667788",
    sides = [amber, edited, ink];
  let buttons,
    w = 0,
    h = 0,
    drawnRatio = 0,
    left = 77,
    right = width - 9;
  const data = new Map();
  function get(k) {
    if (!data.has(k)) {
      let state = k.charCodeAt(0);
      const samples = new Int16Array(6 * rate * 2);
      for (let i = 0; i < samples.length; i++) {
        state = (Math.imul(1664525, state) + 1013904223) >>> 0;
        samples[i] = (((state >>> 16) - 32768) * ((i >>> 8) % 100)) / 100;
      }
      data.set(k, waveformPeaks(samples, rate, 2));
    }
    return data.get(k);
  }
  // SOURCES
  wiping = true;
  draw();
  return { move: handleRatio, draw };
}

function probe(before, after, real) {
  const build = (text) => Function("return (" + text + ")")();
  const factories = [build(before), build(after)];
  const results = [];
  for (const pair of [false, true]) {
    for (const ratio of real ? [1, 1.25, 1.5, 2, 3] : [2]) {
      const width = real ? 735 : 1440;
      const lanes = pair ? 0 : 3;
      const runs = factories.map((factory) => {
        let count = 0, strokes = 0;
        const noop = () => {};
        const fake = { style: {}, clientHeight: 259, getContext: () => ctx };
        const ctx = new Proxy(
          {
            canvas: fake,
            measureText: () => ({ width: 20 }),
            stroke() {
              strokes++;
            },
            fillRect() {
              count++;
            },
          },
          { get: (o, k) => o[k] ?? noop },
        );
        const canvas = real ? document.createElement("canvas") : fake;
        if (real) Object.defineProperty(canvas, "clientHeight", { value: 259 });
        return {
          ...factory(canvas, ratio, pair, width, lanes),
          canvas,
          reset: () => (count = strokes = 0),
          strokes: () => strokes,
          count: () => count,
        };
      });
      if (real) {
        let changed = 0,
          max = 0,
          frames = 0;
        const pixels = ({ canvas }) =>
          canvas
            .getContext("2d")
            .getImageData(0, 0, canvas.width, canvas.height).data;
        for (const x of [
          0.5, 0.513, 0.51, 0.505, 0.2, 0.001, 0.999, 0.68, 0.67, 0.601, 0.556,
          0.55, 0.5,
        ]) {
          for (const run of runs) run.move(x);
          const [a, b] = runs.map(pixels);
          if (a.length !== b.length) throw Error("size mismatch");
          frames++;
          for (let i = 0; i < a.length; i++)
            if (a[i] !== b[i]) {
              changed++;
              max = Math.max(max, Math.abs(a[i] - b[i]));
            }
        }
        results.push({ pair, ratio, frames, changed, max });
        if (changed) throw Error(JSON.stringify(results.at(-1)));
      }
      if (!real || ratio === 2) {
        const costs = [[], []],
          counts = [0, 0];
        for (let round = 0; round < 10; round++) {
          for (const i of round % 2 ? [1, 0] : [0, 1]) {
            const run = runs[i];
            run.reset();
            const start = performance.now();
            for (let j = 0; j < 120; j++)
              run.move(0.1 + 0.8 * Math.abs(1 - (j + 1) / 60));
            if (real) run.canvas.getContext("2d").getImageData(0, 0, 1, 1);
            if (round >= 3) costs[i].push(performance.now() - start);
            counts[i] = run.count();
          }
        }
        results.push({
          pair,
          counts: real ? undefined : counts,
          strokes: real ? undefined : runs.map((r) => r.strokes()),
          medianMs: costs.map((a) => a.sort((x, y) => x - y)[3]),
        });
      }
    }
  }
  return results;
}
function playback() {
  const frames = 65539,
    rate = 48000;
  const ctx = new OfflineAudioContext(2, frames, rate);
  const input = ctx.createGain(),
    gain = [],
    decoded = [],
    audio = [];
  const trackBytes = (i) => decoded[i];
  for (let k = 0; k < 12; k++) {
    const ch = (k % 2) + 1,
      bytes = new Uint8Array(44 + frames * ch * 2);
    const v = new DataView(bytes.buffer);
    v.setUint32(0, 0x52494646);
    v.setUint32(4, bytes.length - 8, true);
    v.setUint32(8, 0x57415645);
    v.setUint32(12, 0x666d7420);
    v.setUint32(16, 16, true);
    v.setUint16(20, 1, true);
    v.setUint16(22, ch, true);
    v.setUint32(24, rate, true);
    v.setUint32(28, rate * ch * 2, true);
    v.setUint16(32, ch * 2, true);
    v.setUint16(34, 16, true);
    v.setUint32(36, 0x64617461);
    v.setUint32(40, bytes.length - 44, true);
    for (let j = 0; j < frames * ch; j++)
      v.setInt16(44 + j * 2, j * 79 + k, true);
    decoded.push(bytes);
    audio.push(null);
  }
  let buf;
  const scope = { pcm };
  const visible = [pcm(0), pcm(1)];
  // AUDIO
  for (const b of buf) {
    const src = ctx.createBufferSource();
    src.buffer = b;
    src.connect(input);
    src.start();
  }
  const held = new Set([...decoded, ...visible].map((v) => v.buffer));
  let checked = 0;
  for (let k = 0; k < buf.length; k++) {
    const ch = (k % 2) + 1;
    const p = visible[k] ?? pcm(k);
    for (let j = 0; j < frames * ch; j++) {
      if (p[j] !== ((j * 79 + k) << 16) >> 16) throw Error("PCM mismatch");
      checked++;
    }
    for (let i = 0; i < ch; i++) {
      const a = buf[k].getChannelData(i);
      for (let j = 0; j < frames; j++)
        if (a[j] !== p[j * ch + i] / 32768) throw Error("audio mismatch");
    }
  }
  return {
    checked,
    retainedWavBytes: Array.from(held).reduce((n, b) => n + b.byteLength, 0),
  };
}
function playbackCode(root) {
  const wav = readFileSync(join(root, "waves.js"), "utf8");
  const engine = readFileSync(join(root, "engine.js"), "utf8");
  const code =
    wav.slice(wav.indexOf("function pcm("), wav.indexOf("function get(k)")) +
    engine.slice(
      engine.indexOf("buf = audio.map("),
      engine.indexOf(
        "if (!clicks.length) {",
        engine.indexOf("buf = audio.map("),
      ),
    );
  return "(" + playback.toString().replace("// AUDIO", () => code) + ")()";
}

const [before, after] = process.argv
  .slice(2, 4)
  .map((root) => fixture.toString().replace("// SOURCES", () => source(root)));
if (process.argv.includes("--webkit")) {
  console.log(
    `[(${probe})(${JSON.stringify(before)},${JSON.stringify(after)},true),${process.argv.slice(2, 4).map(playbackCode).join(",")}]`,
  );
} else {
  console.log(
    [before, after].map((s) => createHash("sha256").update(s).digest("hex")),
  );
  console.table(probe(before, after, false));
}
