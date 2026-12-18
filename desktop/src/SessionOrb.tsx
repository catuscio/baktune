import { useEffect, useLayoutEffect, useRef } from "react";
import { orbBackground, orbPalettes, type OrbPalette } from "./orbPalettes";
import fragment from "./sessionOrb.frag?raw";

export type OrbMode = "compact" | "ready" | "interrupted";
// Size and drawing budget are independent of the two shader clock rates.
const idleSpeed = 1.02;
const workSpeed = 1.8;

// One oversized triangle covers the square without a vertex buffer.
const vertex = `#version 300 es
out vec2 vPosition;
void main() {
    vPosition = vec2(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0);
    gl_Position = vec4(vPosition, 0.0, 1.0);
}`;

function compile(gl: WebGL2RenderingContext) {
  const program = gl.createProgram();
  if (!program) return;
  for (const [type, source] of [
    [gl.VERTEX_SHADER, vertex],
    [gl.FRAGMENT_SHADER, fragment],
  ] as const) {
    const shader = gl.createShader(type);
    if (!shader) {
      gl.deleteProgram(program);
      return;
    }
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
    gl.deleteShader(shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    gl.deleteProgram(program);
    return;
  }
  gl.useProgram(program);
  const colors = gl.getUniformLocation(program, "uPalette[0]");
  const clock = gl.getUniformLocation(program, "uTime");
  const energy = gl.getUniformLocation(program, "uEnergy");
  const stopped = gl.getUniformLocation(program, "uStopped");
  let lastRipple = 0;
  let wasStopped = false;
  return {
    setPalette(key: OrbPalette) {
      const rgb = orbPalettes[key].colors.flatMap((hex) =>
        [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255),
      );
      gl.uniform3fv(colors, rgb);
    },
    draw(time: number, mode: OrbMode, ripple: number) {
      gl.uniform1f(clock, time);
      if (lastRipple !== ripple) {
        gl.uniform1f(energy, ripple);
        lastRipple = ripple;
      }
      const isStopped = mode === "interrupted";
      if (wasStopped !== isStopped) {
        gl.uniform1f(stopped, Number(isStopped));
        wasStopped = isStopped;
      }
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    dispose() {
      gl.useProgram(null);
      gl.deleteProgram(program);
    },
  };
}

function setViewport(gl: WebGL2RenderingContext, width: number, height: number) {
  gl.viewport(0, 0, width, height);
  // At depth 4 and ray scale 0.275 the projected diameter is 93.89%.
  // Leave a pixel for antialiasing. Never crop or rescale the viewport.
  const inset = Math.max(0, Math.floor(Math.min(width, height) * 0.03) - 1);
  gl.enable(gl.SCISSOR_TEST);
  gl.scissor(inset, inset, width - 2 * inset, height - 2 * inset);
}

function attach(canvas: HTMLCanvasElement) {
  const gl = canvas.getContext("webgl2", {
    antialias: false,
    depth: false,
    powerPreference: "low-power",
  });
  if (!gl) return;
  let renderer = compile(gl);
  if (!renderer) return;
  let palette: OrbPalette | undefined;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let mode: OrbMode = "ready";
  let working = false;
  let frame = 0;
  let timer = 0;
  let inView = true;
  let covered = false;
  let phase = 0;
  let ripple = 0;
  let last = 0;
  let due = 0;
  function pause() {
    clearTimeout(timer);
    cancelAnimationFrame(frame);
  }
  function requestFrame() {
    frame = requestAnimationFrame(tick);
  }
  // Wake near the next draw instead of polling at the display refresh rate.
  // Skip missed deadlines under load. Colour and wave speed follow elapsed time.
  function schedule(now: number) {
    const fps = mode === "compact" ? 20 : working || ripple ? 30 : 12;
    const interval = 1000 / fps;
    due = now - due >= interval ? now + interval : due + interval;
    timer = window.setTimeout(requestFrame, due - performance.now());
  }
  function tick() {
    const now = performance.now();
    const seconds = Math.min(now - last, 150) / 1000;
    // Ease light and speed together, including a reversal during a short load.
    const target = Number(working);
    ripple += (target - ripple) * (1 - Math.exp(-seconds * 9));
    if (Math.abs(target - ripple) < 0.005) ripple = target;
    phase += seconds * (idleSpeed + (workSpeed - idleSpeed) * ripple);
    renderer?.draw(phase, mode, ripple);
    last = now;
    schedule(now);
  }

  // Draw the first frame even when WebKit suspends the window's animation clock.
  function refresh() {
    pause();
    if (!renderer || !palette || !inView || document.hidden) return;
    if (reduced.matches) ripple = 0;
    renderer.draw(phase, mode, ripple);
    canvas.dataset.renderer = "webgl2";
    if (covered || reduced.matches) return;
    last = due = performance.now();
    schedule(last);
  }
  function visibility() {
    if (document.hidden || !inView) pause();
    else refresh();
  }

  // Limit both pixel density and total work, including on high-DPI displays.
  function resize() {
    const size = Math.min(
      512,
      Math.round(canvas.clientWidth * Math.min(2, devicePixelRatio)),
    );
    if (!size || (size === canvas.width && size === canvas.height)) return;
    // Keep the full-size texture until the return trip has finished.
    const flight = canvas.parentElement?.getAnimations()[0];
    if (size < canvas.width && flight?.playState === "running") {
      void flight.finished.then(resize, () => {});
      return;
    }
    canvas.width = canvas.height = size;
    setViewport(gl!, size, size);
    refresh();
  }
  function lost(event: Event) {
    event.preventDefault();
    pause();
    renderer = undefined;
    delete canvas.dataset.renderer;
  }
  function restored() {
    renderer = compile(gl!);
    if (palette) renderer?.setPalette(palette);
    setViewport(gl!, canvas.width, canvas.height);
    refresh();
  }

  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  const intersection = new IntersectionObserver((entries) => {
    const visible = entries[entries.length - 1].isIntersecting;
    if (inView === visible) return;
    inView = visible;
    visibility();
  });
  intersection.observe(canvas);
  resize();
  canvas.addEventListener("webglcontextlost", lost);
  canvas.addEventListener("webglcontextrestored", restored);
  document.addEventListener("visibilitychange", visibility);
  window.addEventListener("resize", resize);
  reduced.addEventListener("change", refresh);
  return {
    update(
      next: OrbMode,
      colors: OrbPalette,
      obscured: boolean,
      busy: boolean,
    ) {
      if (palette !== colors) {
        palette = colors;
        renderer?.setPalette(palette);
      }
      mode = next;
      working = busy;
      covered = obscured;
      refresh();
    },
    detach() {
      observer.disconnect();
      intersection.disconnect();
      pause();
      renderer?.dispose();
      renderer = undefined;
      reduced.removeEventListener("change", refresh);
      document.removeEventListener("visibilitychange", visibility);
      window.removeEventListener("resize", resize);
      canvas.removeEventListener("webglcontextrestored", restored);
      canvas.removeEventListener("webglcontextlost", lost);
      delete canvas.dataset.renderer;
    },
  };
}

export function SessionOrb({
  mode,
  palette,
  covered,
  working,
}: {
  mode: OrbMode;
  palette: OrbPalette;
  covered: boolean;
  working: boolean;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const orb = useRef<ReturnType<typeof attach>>(undefined);
  const compact = mode === "compact";
  const wasCompact = useRef(compact);
  useLayoutEffect(() => {
    if (wasCompact.current === compact) return;
    wasCompact.current = compact;
    const sphere = canvas.current?.parentElement;
    if (
      !sphere ||
      document.hidden ||
      matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      return;

    // The same WebGL canvas moves between the button and the center of the
    // window. The destination is laid out first, so resizing stays responsive.
    const button = sphere.parentElement!.getBoundingClientRect();
    const box = sphere.getBoundingClientRect();
    const direction = compact ? -1 : 1;
    const x = direction * (button.left + button.width / 2 - innerWidth / 2);
    const y = direction * (button.top + button.height / 2 - innerHeight / 2);
    const other = compact
      ? Math.min(288, Math.max(168, innerHeight * 0.37))
      : 30;
    const scale = other / box.width;
    const flight = sphere.animate(
      [
        { transform: `translate(${x}px, ${y}px) scale(${scale})` },
        {
          transform: `translate(${x / 2}px, ${y / 2 + 36}px) scale(${(1 + scale) / 2})`,
        },
        { transform: "none" },
      ],
      { duration: compact ? 465 : 545, easing: "cubic-bezier(.34, 0, .1, 1)" },
    );
    // Let the sphere clear the heading before the text becomes visible.
    const title = sphere.closest(".setup")?.querySelector(".start");
    const reveal = title?.animate([{ opacity: 0 }, { opacity: 1 }], {
      delay: compact ? 195 : 285,
      duration: 195,
      fill: "backwards",
    });
    const finish = () => {
      flight.finish();
      reveal?.finish();
    };
    const preference = matchMedia("(prefers-reduced-motion: reduce)");
    preference.addEventListener("change", finish);
    window.addEventListener("resize", finish);
    return () => {
      preference.removeEventListener("change", finish);
      window.removeEventListener("resize", finish);
      flight.cancel();
      reveal?.cancel();
    };
  }, [compact]);
  useEffect(() => {
    orb.current = attach(canvas.current!);
    return () => orb.current?.detach();
  }, []);
  useEffect(
    () => orb.current?.update(mode, palette, covered, working),
    [mode, palette, covered, working],
  );
  return (
    <div
      className="session-orb"
      aria-hidden="true"
      data-mode={mode}
      data-pace={working ? "working" : "idle"}
      data-palette={palette}
    >
      <canvas ref={canvas} />
      <span style={{ background: orbBackground(palette) }} />
    </div>
  );
}
