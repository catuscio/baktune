// Reuse the exact trusted synthetic fixture, without running its batch benchmark.
import { readFileSync } from "node:fs";
import { join } from "node:path";
const body = readFileSync(new URL("player_cost.mjs", import.meta.url), "utf8");
const start = body.indexOf("function source("),
  end = body.indexOf("function probe(");
if (start < 0 || end <= start) throw Error("fixture changed");
const generate = Function(
  "readFileSync",
  "join",
  body.slice(start, end) +
    'return root => fixture.toString().replace("// SOURCES", () => source(root))',
)(readFileSync, join);

function run(before, after, beats) {
  document.documentElement.style.margin = "0";
  const root = document.createElement("div");
  document.documentElement.appendChild(root);
  const make = (factory) => {
    const canvas = document.createElement("canvas");
    root.appendChild(canvas);
    canvas.style.cssText =
      "position:absolute;top:0;left:0;height:259px;width:735px";
    Object.defineProperty(canvas, "clientHeight", { value: 259 });
    return { canvas, ...factory(canvas, 2, false, 735, 3, beats) };
  };
  const a = make(before),
    b = make(after);
  globalThis.step = (label, i) => {
    const current = label === "B" ? b : a;
    if (!i) {
      for (const side of [a, b]) side.canvas.hidden = side !== current;
      current.move(0.9);
    } else if (label !== "I") {
      current.move(0.1 + 0.8 * Math.abs(1 - (((i - 1) % 120) + 1) / 60));
    }
  };
}

import { spawn, execFileSync } from "node:child_process";
import { createInterface } from "node:readline";
const [a, b] = process.argv.slice(2, 4).map(generate);
const order = process.argv.includes("--smoke") ? "" : "IABIBAIBAIABI";
const proc = spawn(process.argv[4], ["AB" + order], {
  stdio: ["pipe", "pipe", "inherit"],
});
const beats = process.argv.includes("--mapped") ? 3600 : 0;
proc.stdin.end(`(${run})(${a},${b},${beats})`);
const gpu = ["Renderer", "Tiler", "Device"];
let active,
  samples = [],
  done = false;
const timeout = setTimeout(() => proc.kill("SIGKILL"), order ? 155000 : 9500);
const timer = setInterval(() => {
  if (!active || performance.now() - active.time < 1200) return;
  const line = execFileSync(
    "/usr/sbin/ioreg",
    ["-r", "-d", "1", "-c", "AGXAccelerator", "-w0"],
    { encoding: "utf8", maxBuffer: 8 * 1024 * 1024 },
  )
    .split("\n")
    .filter((s) => s.includes('"PerformanceStatistics"'));
  if (line.length !== 1) return;
  const v = gpu.map((k) =>
    Number(
      line[0].match(new RegExp('"' + k + ' Utilization %"=([0-9]+)'))?.[1],
    ),
  );
  if (v.every((x) => x >= 0 && x <= 100)) samples.push(v);
}, 250);
proc.on("close", (code) => {
  clearTimeout(timeout);
  clearInterval(timer);
  if (code !== 0 || !done) process.exitCode = 1;
});
for await (const line of createInterface({ input: proc.stdout })) {
  const row = JSON.parse(line);
  if (row.error) console.error(row.error);
  if (row.start) {
    active = { ...row, time: performance.now() };
    samples = [];
  } else if (row.end) {
    if (active?.start !== row.end) throw Error("unpaired");
    row.hostCPUms -= active.hostCPUms;
    console.log(JSON.stringify({ ...row, samples }));
    active = undefined;
  } else done = row.done && !row.error;
}
