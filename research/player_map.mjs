// Compare identical synthetic mapped sessions without playback.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import assert from "node:assert/strict";
import { performance } from "node:perf_hooks";

function loader(root) {
  const text = readFileSync(join(root, "waves.js"), "utf8");
  const start = text.indexOf("function hitGrid(");
  const end = text.indexOf("/* PEAKS */");
  assert(start > 0 && end > start);
  return new Function(
    "mapped",
    "info",
    `
    const rate=48000, dur=1e6, project={}, timing={cuts:[]}, first=1, bar=2, beat=.5;
    ${text.slice(start, end)}
    return events;
  `,
  );
}
const [oldRoot, newRoot] = process.argv.slice(2);
const runs = [loader(oldRoot), loader(newRoot)];
function fixture(count) {
  const map = [],
    localCuts = [],
    localRows = [];
  let t = 0;
  for (let b = 1; b <= count; b++) {
    const beats = b % 2 ? 3 : 5;
    for (let k = 1; k <= beats; k++) {
      const next = t + 23000 + (b % 2000);
      map.push([t, next, b, k]);
      if (!(map.length % 8))
        localCuts.push([t / 48000, 0.012, map.length % 31]);
      for (let q = 0; q < 4; q++)
        localRows.push([b, 4 * (k - 1) + q, "S", q - 1, 0]);
      t = next;
    }
  }
  localRows.push([count + 1, 0, "K", -12, 0], [count + 1, 4, "H", 0, 0]);
  return [map, { localCuts, localRows, initialShift: -4 }];
}
for (const size of [4, 450, 900]) {
  const args = fixture(size);
  assert.deepEqual(runs[0](...args), runs[1](...args));
  const times = [[], []],
    cpu = [[], []];
  for (let i = 0; i < 14; i++)
    for (const j of i % 2 ? [1, 0] : [0, 1]) {
      const base = process.cpuUsage(),
        t = performance.now();
      runs[j](...args);
      const ms = performance.now() - t,
        cost = process.cpuUsage(base);
      if (i >= 3) {
        times[j].push(ms);
        cpu[j].push((cost.user + cost.system) / 1000);
      }
    }
  const median = (v) => v.sort((a, b) => a - b)[5];
  console.log(size, times.map(median), cpu.map(median));
}
// Equal midpoints, missing beats, an unmapped grid, and out-of-order edits.
for (const [map, info] of [fixture(4), fixture(16)]) {
  const cuts = [
    [0, 0, 6],
    [0.25, 0, -5],
    [0.25, 0, 2],
    [0.5, 0, -2],
  ];
  for (const localCuts of [cuts, [...cuts].reverse(), [], undefined]) {
    for (const grid of [map, map.filter((_, i) => i % 5 !== 0), undefined]) {
      const input = {
        ...info,
        localCuts,
        localRows: [...info.localRows, [1, 0, "S", 0, 0], [1, 2, "H", 0, 0]],
      };
      assert.deepEqual(runs[0](grid, input), runs[1](grid, input));
    }
  }
}
