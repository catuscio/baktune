import { useEffect, useRef, useState } from "react";
import { orbPalettes, type OrbPalette } from "./orbPalettes";

export const paletteOrder = Object.keys(orbPalettes) as OrbPalette[];

function readOrWrite(value?: OrbPalette) {
  return window.__TAURI__.core.invoke<OrbPalette | null>("orb_palette", {
    value,
  });
}

// Both windows read the same preference on focus. An older read must never
// replace a choice made while that read was in flight.
export function useOrbPalette() {
  const [palette, display] = useState<OrbPalette>(
    window.bakOrbPalette ?? "citrus",
  );
  const [failed, fail] = useState(false);
  const [saving, setSaving] = useState(false);
  const sync = useRef({
    version: 0,
    saved: palette,
    selected: palette,
    writing: false,
  });
  useEffect(() => {
    const state = sync.current;
    async function refresh() {
      if (state.writing) return;
      const version = ++state.version;
      try {
        const value =
          (await readOrWrite()) ??
          (localStorage.getItem("bak.orb") as OrbPalette | null);
        if (
          version !== state.version ||
          !value ||
          !Object.hasOwn(orbPalettes, value)
        )
          return;
        state.saved = state.selected = value;
        display(value);
      } catch {
        // Keep the currently displayed color when a preference read fails.
      }
    }
    if (!window.bakOrbPalette) void refresh();
    window.addEventListener("focus", refresh);
    return () => {
      ++state.version;
      window.removeEventListener("focus", refresh);
    };
  }, []);

  async function choose(next: OrbPalette) {
    const state = sync.current;
    if (state.selected === next) return;
    ++state.version;
    state.selected = next;
    display(next);
    fail(false);
    // Advance instantly on every press and serialize writes. Rapid presses
    // only need to persist the last color after the pending write finishes.
    if (state.writing) return;
    state.writing = true;
    setSaving(true);
    try {
      while (state.selected !== state.saved) {
        const value = state.selected;
        try {
          if ((await readOrWrite(value)) === null)
            localStorage.setItem("bak.orb", value);
          state.saved = value;
        } catch {
          if (state.selected !== value) continue;
          state.selected = state.saved;
          display(state.saved);
          fail(true);
        }
      }
    } finally {
      setSaving(false);
      state.writing = false;
    }
  }

  function cycle() {
    const i = paletteOrder.indexOf(sync.current.selected);
    void choose(paletteOrder[(i + 1) % paletteOrder.length]);
  }
  return { palette, choose, cycle, saving, failed };
}
