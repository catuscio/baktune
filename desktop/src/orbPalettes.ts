// Each palette uses the same four roles so the lighting and motion stay consistent.
// The colours run from shadow to midtone to light, followed by a contrasting tint.
export const orbPalettes = {
  lilac: {
    ko: "제비꽃",
    en: "Jebikkot",
    colors: ["#5644D8", "#8A7FFF", "#FFDCFF", "#AFC9FF"],
  },
  sorbet: {
    ko: "봄빛",
    en: "Bombit",
    colors: ["#E65747", "#F5C46B", "#FAEB95", "#90DCCA"],
  },
  sunset: {
    ko: "노을",
    en: "Noeul",
    colors: ["#E35252", "#EC5F4A", "#FC9E42", "#FB7B52"],
  },
  citrus: {
    ko: "유자",
    en: "Yuja",
    colors: ["#FE8504", "#FED41A", "#F8EFE3", "#39AC00"],
  },
  ocean: {
    ko: "바다",
    en: "Bada",
    colors: ["#304B8E", "#4688BD", "#F0EFE0", "#83D7EA"],
  },
} as const;

export type OrbPalette = keyof typeof orbPalettes;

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

// Share a static rendering between the settings swatches and WebGL fallback.
export function orbBackground(key: OrbPalette) {
  const [shadow, mid, light, tint] = orbPalettes[key].colors;
  return [
    "radial-gradient(circle at 42% 38%, transparent 44%, #10072d38 82%)",
    `radial-gradient(ellipse at 25% 14%, ${light} 4%, transparent 38%)`,
    `radial-gradient(ellipse at 48% 90%, ${shadow} 10%, transparent 55%)`,
    `radial-gradient(ellipse at 75% 30%, ${tint} 12%, transparent 60%)`,
    mid,
  ].join(", ");
}
