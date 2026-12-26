import { useEffect, useLayoutEffect, useRef } from "react";
import { attachOrb, type OrbMode } from "./lite-orb/orb.js";
import { orbBackground, type OrbPalette } from "./orbPalettes";

export type { OrbMode } from "./lite-orb/orb.js";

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
  const orb = useRef<ReturnType<typeof attachOrb>>(undefined);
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
    const state = { mode, palette, covered, working };
    if (orb.current) {
      orb.current.update(state);
    } else {
      // Leave headroom for audio while adapting within the player’s drawing budget.
      orb.current = attachOrb(canvas.current!, {
        ...state,
        quality: "balanced",
        maxFPS: 30,
        maxResolution: 512,
      });
    }
  }, [mode, palette, covered, working]);
  useEffect(
    () => () => {
      orb.current?.destroy();
      orb.current = undefined;
    },
    [],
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
