import type { OrbPalette } from "./lite-orb/palettes.js";
export {
  orbBackground,
  orbPalettes,
  type OrbPalette,
} from "./lite-orb/palettes.js";

// Original A, then the selected edit. Keep both legible on either player
// surface. The edit is darker in light mode and brighter in dark mode.
export const waveColors = {
  citrus: { light: ["#AC4A00", "#004F50"], dark: ["#FF963B", "#74F2D1"] },
  lilac: { light: ["#AA3778", "#413095"], dark: ["#E878B6", "#C9CCFF"] },
  sorbet: { light: ["#B8373A", "#00543E"], dark: ["#FF8571", "#9EF4CD"] },
  sunset: { light: ["#C32A48", "#663D00"], dark: ["#FF7E8E", "#FFD069"] },
  ocean: { light: ["#3464AA", "#00505B"], dark: ["#70A6FF", "#80F2F4"] },
} as const satisfies Record<
  OrbPalette,
  Record<"light" | "dark", readonly [string, string]>
>;
