"""Static checks for the standalone player. Run browser checks for behavior."""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).parent


class InterfaceTests(unittest.TestCase):
    def test_style_contract(self):
        css = "\n".join(
            (ROOT / name).read_text()
            for name in ("theme.css", "studio.css", "waves.css")
        )
        self.assertNotRegex(
            css, r"letter-spacing:|gradient\(|\b100vh\b|transition:\s*all"
        )
        self.assertIn("tabular-nums", css)
        self.assertIn("safe-area-inset-bottom", css)
        for layer in re.findall(r"z-index:\s*([^;]+);", css):
            self.assertRegex(layer, r"^var\(--z-[a-z-]+\)$")
            self.assertIn(layer[4:-1] + ":", css)
        waves = (ROOT / "waves.js").read_text()
        for token in re.findall(r'\bcolor\("([a-z0-9-]+)"\)', waves):
            self.assertRegex(css, rf"--{token}:\s*#[a-fA-F0-9]{{6}};")

    def test_semantic_tokens(self):
        theme = (ROOT / "theme.css").read_text()
        for role in (
            "card",
            "popover",
            "primary",
            "secondary",
            "muted",
            "accent",
            "sidebar",
        ):
            self.assertIn(f"--{role}:", theme)
            self.assertIn(f"--{role}-foreground:", theme)
        sheets = [
            theme,
            (ROOT / "studio.css").read_text(),
            (ROOT / "waves.css").read_text(),
        ]
        css = "\n".join(sheets)
        declared = set(re.findall(r"(--[a-z0-9-]+):", css))
        used = set(re.findall(r"var\((--[a-z0-9-]+)\)", css))
        self.assertEqual(used - declared, set())

    def test_playheads(self):
        waves = (ROOT / "waves.js").read_text()
        for name in ("needle", "miniHead"):
            self.assertIn(f"{name}.style.transform", waves)
            self.assertNotIn(f"{name}.style.left", waves)

    @unittest.skipUnless(shutil.which("node"), "Node required for JS regression")
    def test_single_paint_for_navigation_and_initial_resize(self):
        def part(name, start, end):
            source = (ROOT / name).read_text()
            return source[source.index(start) : source.index(end, source.index(start))]

        subprocess.run(
            [
                "node",
                "-e",
                """
            const assert = require("node:assert/strict");
            const dur = 10, minSpan = 0.18, pair = false, mounted = true;
            const events = [{a: 3.78, bx: 3.78}, {a: 4, bx: 4}];
            let pos = 0, span = 2, from = 0, playing = true, detached = true;
            let selection, loopActive = false, paints = 0, restarts = 0;
            const paint = () => paints++, clearHover = () => {};
            const stop = () => playing = false;
            function run() { playing = true; restarts++; }
            const clamp = (v, lo, hi) => Math.max(lo, Math.min(v, hi));
            """
                + part("engine.js", "function jump(", "window.addEventListener")
                + part("interact.js", "function pick(", "function navigate(")
                + part("waves.js", "function center(", "function resetCanvas(")
                + part("waves.js", "function between(", "const signed")
                + part("waves.js", "const nearest =", "function exitPair(")
                + part("waves.js", "function follow(", "function update(")
                + part("waves.js", "function view(", "function zoom(")
                + """
            const scope = { follow };
            pick(events[1]);
            assert.equal(pos, 3.78);
            assert.equal(selection, events[1]);
            assert.equal(from, 3.2);
            assert.equal(detached, false);
            assert.equal(restarts, 1);
            assert.equal(paints, 1);
            stop();
            jump(pos);
            assert.equal(selection, events[0]);
            assert.equal(restarts, 1);
            assert.equal(paints, 2);
            view(3, 1.1, 4);
            assert.equal(selection, events[1]);
            assert.equal(paints, 3);
            let resize;
            const w = 900, h = 259, drawnRatio = 2, overviewWidth = 888;
            const canvas = {clientHeight:h}, window = {devicePixelRatio:2};
            const plot = {clientWidth:w}, overview = {clientWidth:overviewWidth};
            const draw = paint;
            class ResizeObserver { constructor(fn) { resize = fn; } observe() {} }
            """
                + part("waves.js", "new ResizeObserver(", "new MutationObserver(")
                + """
            resize();
            assert.equal(paints, 3);
            plot.clientWidth++;
            resize();
            assert.equal(paints, 4);
            plot.clientWidth--;
            window.devicePixelRatio = 1;
            resize();
            assert.equal(paints, 5);
            """,
            ],
            check=True,
        )

    @unittest.skipUnless(shutil.which("node"), "Node required for JS regression")
    def test_shared_audio_bytes_and_idle_clock(self):
        engine = (ROOT / "engine.js").read_text()
        decode = engine[
            engine.index("  const decoded = []") : engine.index(
                "  if (!isFinal && (globalThis.crypto"
            )
        ]
        stop = engine[
            engine.index("  function suspendIfIdle()") : engine.index(
                "  function run()"
            )
        ]
        subprocess.run(
            [
                "node",
                "-e",
                """
            const assert = require("node:assert/strict");
            const audio = ["AQID", "BAUG"];
            const window = {}, now = () => 0.4, playIcon = () => {}, requestPaint = () => {};
            let pos, playing = true, src = [], suspensions = 0;
            const ctx = { state: "running", suspend() { suspensions++; this.state = "suspended"; } };
            """
                + decode
                + stop
                + """
            (async () => {
              const wav = trackBytes(0);
              assert.deepEqual(Array.from(wav), [1, 2, 3]);
              assert.deepEqual(audio, [null, "BAUG"]);
              assert.equal(trackBytes(0), wav);
              stop();
              playing = true; // synchronous restart on a seek
              await Promise.resolve();
              assert.equal(suspensions, 0);
              stop();
              await Promise.resolve();
              assert.equal(pos, 0.4);
              assert.equal(suspensions, 1);
              stop();
              await Promise.resolve();
              assert.equal(suspensions, 1);
            })().catch(e => { console.error(e); process.exitCode = 1; });
            """,
            ],
            check=True,
        )

    @unittest.skipUnless(shutil.which("node"), "Node required for JS regression")
    def test_waveform_extrema_match_pcm_at_arbitrary_zoom(self):
        subprocess.run(
            [
                "node",
                "-e",
                (ROOT / "peaks.js").read_text()
                + """
            const assert = require("node:assert/strict");
            for (const rate of [44100, 48000, 192000]) {
              for (const ch of [1, 2]) {
                const frames = rate + 37;
                const samples = Int16Array.from({length:frames*ch}, (_,i) =>
                  Math.round(13000 * Math.sin(i * .067) + 3000 * Math.cos(i * .011)));
                samples[127] = -32768;
                samples[128] = 32767;
                samples[samples.length-1] = 31500;
                const peaks = waveformPeaks(samples, rate, ch);
                assert.equal(peaks.peak, 32768);
                function compare(bins, width, index) {
                  assert.equal(bins.length, width * 2);
                  for (let x=0; x<width; ++x) {
                    let low=0, high=0;
                    for(let i=Math.max(0,index(x)); i<Math.min(samples.length,index(x+1)); i++) {
                      low = Math.min(low, samples[i]);
                      high = Math.max(high, samples[i]);
                    }
                    assert.equal(bins[2*x], low);
                    assert.equal(bins[2*x+1], high);
                  }
                }
                const one = peaks.forView(0,.1,801);
                const two = peaks.forView(.7,.1,801);
                assert.equal(peaks.forView(0,.1,801), one);
                assert.equal(peaks.forView(.7,.1,801), two);
                peaks.forView(.5,.1,801);
                assert.notEqual(peaks.forView(0,.1,801), one);
                const overview = x => Math.floor(x * frames / 697) * ch;
                compare(peaks.columns(697, overview), 697, overview);
                for (const [start, span, width] of [
                  [0,frames/rate,1], [0,frames/rate,1031], [-.15,1.4,530],
                  [0, .003, 651], [0,128/rate,128], [.123,.18,327], [.997,.21,1079],
                ]) {
                  const bins = peaks.forView(start,span,width);
                  assert.equal(peaks.forView(start,span,width), bins);
                  compare(bins,width,x=>Math.floor((start+x*span/width)*rate)*ch);
                }
              }
            }
            assert.equal(waveformPeaks(new Int16Array(551),44100,1).peak, 1);
            """,
            ],
            check=True,
        )

    @unittest.skipUnless(shutil.which("node"), "Node required for JS regression")
    def test_wipe_stroke_bounds(self):
        waves = (ROOT / "waves.js").read_text()
        line = waves[waves.index("function line(") : waves.index("function between(")]
        subprocess.run(
            [
                "node",
                "-e",
                line
                + """
                const assert = require("node:assert/strict");
                let strip = {start: 40, end: 60}, calls = 0;
                const c = {beginPath(){}, moveTo(){}, lineTo(){}, stroke(){calls++}};
                line(37, 0, 20, 9, "red");
                line(80, 0, 63, 9, "red");
                assert.equal(calls, 0);
                line(37, 0, 37, 9, "red", 2);
                line(62, 0, 80, 9, "red");
                line(80, 0, 20, 9, "red");
                line(20, 0, 80, 9, "red");
                assert.equal(calls, 4);
                strip = null;
                line(80, 0, 63, 9, "red");
                assert.equal(calls, 5);
                """,
            ],
            check=True,
        )

    @unittest.skipUnless(shutil.which("node"), "Node required for JS regression")
    def test_wipe_damage_and_fractional_fallback(self):
        waves = (ROOT / "waves.js").read_text()
        move = waves[
            waves.index("function moveWipe(") : waves.index("function drawScene(")
        ]
        subprocess.run(
            [
                "node",
                "-e",
                """
            const assert = require("node:assert/strict");
            const pair=false, w=1000, h=259, plot={clientWidth:w}, mounted=true, left=77, right=991;
            const canvas={clientHeight:h,height:h*2}, window={devicePixelRatio:2};
            let split=.501, drawnRatio=2, strip=null, buttons=[], depth=0, full=0, partial=0;
            const clearHover=()=>{}, draw=()=>full++;
            const c={
              save(){depth++}, restore(){depth--}, scale(){}, setTransform(){},
              beginPath(){}, rect(){}, clip(){},
              clearRect(x,y,width,height) {
                assert.ok(Number.isInteger(x) && Number.isInteger(width));
                assert.ok(x<1068 && x+width>1070 && width<10);
              },
            };
            function drawScene() {
              assert.ok(strip.start<=533 && strip.end>=536);
              partial++;
            }
            """
                + move
                + """
            moveWipe(.5);
            assert.equal(partial,1);
            assert.equal(strip,null);
            assert.equal(depth,0);
            drawnRatio=window.devicePixelRatio=1.25;
            moveWipe(.5);
            drawnRatio=window.devicePixelRatio=2;
            plot.clientWidth=990;
            moveWipe(.5);
            assert.equal(full,2);
            assert.equal(partial,1);
            """,
            ],
            check=True,
        )

    @unittest.skipUnless(shutil.which("node"), "Node required for JS regression")
    def test_dormant_lanes_are_lossless_after_playback(self):
        waves = (ROOT / "waves.js").read_text()
        pcm = waves[waves.index("function pcm(") : waves.index("function get(k)")]
        subprocess.run(
            [
                "node",
                "-e",
                """
            const assert = require("node:assert/strict");
            const decoded=[], frames=65539, buf=[];
            """
                + pcm
                + """
            for(const ch of [1,2]) {
              const input = Int16Array.from({length:frames*ch}, (_,i)=>i*79);
              buf[0]={numberOfChannels:ch, copyFromChannel(out,c,i){
                assert.ok(out.length<=8192);
                for(let j=0;j<out.length && i+j<frames;j++)
                  out[j]=input[(i+j)*ch+c]/32768;
              }};
              assert.deepEqual(pcm(0),input);
            }
            """,
            ],
            check=True,
        )

    def test_astryx_token_parity(self):
        theme = (ROOT / "theme.css").read_text()
        light = theme.split(':root[data-theme="light"] {')[1].split("}")[0]
        dark = theme.split(":root {")[1].split("}")[0]
        self.assertEqual(
            set(re.findall(r"--([a-z0-9-]+):", light)),
            set(re.findall(r"--([a-z0-9-]+):", dark)),
        )
        self.assertIn("--color-accent: #1b1b1b;", light)
        self.assertIn("--color-accent: #f1f1f1;", dark)
        self.assertNotIn("@import", theme)

    @unittest.skipUnless(shutil.which("node"), "Node required for JS regression")
    def test_deferred_frame_comparison(self):
        # Run the actual selection reducer without any animation frame callbacks.
        waves = (ROOT / "waves.js").read_text()
        sync = waves[
            waves.index("  function syncVersion()") : waves.index("  function mount()")
        ]
        self.assertIn("scope.syncVersion();", (ROOT / "engine.js").read_text())
        subprocess.run(
            [
                "node",
                "-e",
                """
            const assert=require("node:assert/strict");
            const mounted=true, mode="kit", viewPair=()=>null, isFinal=false;
            const info={}, steps=[], originalDemo=[], supported=false;
            const baselineCuts=[[1.39,0.04,-26],[1.61,0.04,0]];
            const alternatives={C:{cuts:[[1.39,0.04,-13],[1.61,0.04,0]]}};
            const events=[{a:1.526,d:26,shift:-26}], $=()=>({});
            let demo,cuts,focusKey="",version="B",lastComparison="B",renders=[];
            function paint(){renders.push([comparison(),events[0].shift,cuts[0][2]])}
        """
                + sync
                + """
            syncVersion();
            version=lastComparison="C";
            syncVersion();
            assert.equal(events[0].d + events[0].shift, 13);
            version="A";
            syncVersion();
            assert.equal(comparison(),"C");
            version=lastComparison="B";
            syncVersion();
            assert.deepEqual(renders,[["B",-26,-26],["C",-13,-13],["B",-26,-26]]);
        """,
            ],
            check=True,
        )
