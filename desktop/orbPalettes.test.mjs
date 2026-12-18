import test from "node:test";
import assert from "node:assert/strict";
import { orbPalettes, waveColors } from "./src/orbPalettes.ts";

function luminance(hex) {
  assert.match(hex, /^#[\da-f]{6}$/i);
  const channels = hex
    .slice(1)
    .match(/../g)
    .map((h) => {
      const v = parseInt(h, 16) / 255;
      return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    });
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

function contrast(a, b) {
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

for (const mode of ["light", "dark"]) {
  test(`All waveform pairs have legible labels and a consistent brightness order in ${mode} mode`, () => {
    // Test the lower-contrast of the two surfaces in each player theme.
    const light = mode === "light";
    const background = luminance(light ? "#f1f1f1" : "#262626");
    const pairs = new Set();
    for (const key of Object.keys(orbPalettes)) {
      const pair = waveColors[key][mode];
      const [a, b] = pair.map(luminance);
      assert.ok(contrast(a, background) >= 4.5, key + " original");
      assert.ok(contrast(b, background) >= 4.5, key + " edit");
      assert.ok(light ? a > b : a < b, key + " brightness order");
      assert.ok(contrast(a, b) >= 1.5, key + " brightness difference");
      pairs.add(pair.join(" "));
    }
    assert.equal(pairs.size, Object.keys(orbPalettes).length);
  });
}
