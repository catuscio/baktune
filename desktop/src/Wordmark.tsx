import { Button } from "@astryxdesign/core/Button";
import black from "../../assets/brand/symbol-black.svg";
import { orbPalettes, type OrbPalette } from "./orbPalettes";

// Keep the original symbol at rest. Reuse its alpha as a mask for the
// selected palette, without a second animated canvas in the header.
export function Wordmark({
  dark,
  en,
  palette,
  onHome,
}: {
  dark: boolean;
  en: boolean;
  palette: OrbPalette;
  onHome?: () => void;
}) {
  const label = en ? "BakTune home" : "박튠 홈";
  const [base, mid, , accent] = orbPalettes[palette].colors;
  const mask = "url(" + JSON.stringify(black) + ") center / 60px 60px no-repeat";
  const symbol = (
    <span
      className="home-symbol"
      data-palette={palette}
      role="img"
      aria-label="BakTune"
      style={{
        backgroundColor: dark ? "#fff" : "#171717",
        mask,
        WebkitMask: mask,
      }}
    >
      {onHome && (
        <span style={{ background: `linear-gradient(140deg, ${accent} 14%, ${mid} 48%, ${base} 82%)` }} />
      )}
    </span>
  );
  if (!onHome) return symbol;
  // Navigation should never replace the mark with a loading spinner.
  return (
    <Button
      className="home-mark"
      variant="ghost"
      size="lg"
      label={label}
      isIconOnly
      icon={symbol}
      onClick={() => void onHome()}
    />
  );
}
