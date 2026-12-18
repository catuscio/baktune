import { Button } from "@astryxdesign/core/Button";
import { Keyboard, Languages, Moon, Settings, Sun, X } from "lucide-react";
import {
  type ReactNode,
  useId,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { SessionOrb, type OrbMode } from "./SessionOrb";
import { orbBackground, orbPalettes, type OrbPalette } from "./orbPalettes";
import type { useOrbPalette } from "./useOrbPalette";
import "./orb.css";

export type DisplayPreference = "ko" | "en" | "dark" | "light";

export function DisplayOptions({
  dark,
  en,
  disabled,
  onChange,
  feedback,
  onShortcuts,
  colors,
}: {
  dark: boolean;
  en: boolean;
  disabled?: boolean;
  onChange: (value: DisplayPreference) => void;
  feedback: ReactNode;
  onShortcuts: () => void;
  colors?: ReturnType<typeof useOrbPalette>;
}) {
  const light = en ? "Light mode" : "라이트 모드";
  const night = en ? "Dark mode" : "다크 모드";
  const color = colors && orbPalettes[colors.palette][en ? "en" : "ko"];
  const nextColor = en
    ? `Orb color · ${color} · Next color`
    : `오브 색상 · ${color} · 다음 색상`;
  return (
    <div className="preference-actions">
      <div className="display-options">
        <Button
          variant="ghost"
          icon={dark ? <Sun /> : <Moon />}
          label={dark ? light : night}
          isDisabled={disabled}
          clickAction={() => onChange(dark ? "light" : "dark")}
        />
        <Button
          variant="ghost"
          icon={<Languages />}
          label={en ? "한국어" : "English"}
          isDisabled={disabled}
          clickAction={() => onChange(en ? "ko" : "en")}
        />
      </div>
      {colors && (
        <div
          className="cycle-color"
          title={nextColor}
          data-color={colors.palette}
        >
          <Button
            variant="ghost"
            label={nextColor}
            isIconOnly
            icon={
              <span
                className="cycle-swatch"
                aria-hidden="true"
                style={{ background: orbBackground(colors.palette) }}
              />
            }
            clickAction={colors.cycle}
          />
        </div>
      )}
      <Button
        variant="ghost"
        icon={<Keyboard />}
        label={en ? "Shortcuts" : "단축키"}
        aria-haspopup="dialog"
        isDisabled={disabled}
        clickAction={onShortcuts}
      />
      {feedback}
      {colors?.failed && (
        <p role="alert">
          {en
            ? "Couldn’t save the orb color."
            : "오브 색상을 저장하지 못했어요."}
        </p>
      )}
    </div>
  );
}

export type SettingsState = false | "preview" | "pinned";

type Props = {
  label: string;
  closeLabel: string;
  state: SettingsState;
  disabled?: boolean;
  mode?: OrbMode;
  working?: boolean;
  covered?: boolean;
  palette: OrbPalette;
  onChange: (value: SettingsState) => void;
  children: ReactNode;
};

export function OrbSettings({
  label,
  closeLabel,
  state,
  disabled,
  mode = "compact",
  working = false,
  covered,
  palette,
  onChange,
  children,
}: Props) {
  const id = useId();
  const open = !!state;
  const pinned = state === "pinned";
  const hover = useRef<number | undefined>(undefined);
  const cancelHover = () => window.clearTimeout(hover.current);
  // A passing pointer must not obscure the song. Preview on dwell, pin
  // on click or when the user interacts with controls in the bubble.
  useLayoutEffect(() => cancelHover, [state, disabled, covered]);
  function pin() {
    cancelHover();
    if (state === "preview") onChange("pinned");
  }
  const control = useRef<HTMLDivElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const [present, setPresent] = useState(false);
  useLayoutEffect(() => {
    const panel = menu.current;
    if (!panel) return;
    const reduce = matchMedia("(prefers-reduced-motion: reduce)");
    if (reduce.matches || document.hidden) {
      setPresent(open);
      return;
    }
    if (open) setPresent(true);
    // Reverse from the current position even on a quick second click.
    const current = panel.getAnimations()[0];
    if (!open && current?.currentTime === 0) {
      setPresent(false);
      return;
    }
    const motion =
      current ??
      panel.animate(
        [
          { transform: "scale(.06)", opacity: 0 },
          { opacity: 1, offset: 0.55 },
          { transform: "scale(1)", opacity: 1 },
        ],
        {
          duration: 220,
          easing: "cubic-bezier(.19,.9,.29,1.06)",
          // Keep the collapsed frame until React unmounts the closing menu.
          fill: "backwards",
        },
      );
    motion.playbackRate = open ? 1 : -1.45;
    motion.play();
    motion.onfinish = () => setPresent(open);
    const finish = () => motion.finish();
    reduce.addEventListener("change", finish);
    return () => {
      reduce.removeEventListener("change", finish);
      motion.onfinish = null;
    };
  }, [open]);
  useLayoutEffect(() => {
    if (!open || disabled) return;
    const anchor = control.current!;
    const escape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      onChange(false);
      anchor.querySelector("button")?.focus({ preventScroll: true });
    };
    const outside = (event: Event) => {
      if (!anchor.contains(event.target as Node)) onChange(false);
    };
    // A pointer event in the waveform's document never bubbles to its parent.
    const player = document.querySelector("iframe")?.contentDocument;
    document.addEventListener("keydown", escape);
    document.addEventListener("pointerdown", outside, true);
    document.addEventListener("focusin", outside);
    player?.addEventListener("pointerdown", outside, true);
    player?.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("keydown", escape);
      document.removeEventListener("pointerdown", outside, true);
      document.removeEventListener("focusin", outside);
      player?.removeEventListener("pointerdown", outside, true);
      player?.removeEventListener("keydown", escape);
    };
  }, [open, disabled, onChange]);
  return (
    <div
      className="orb-control"
      data-badge={mode === "compact"}
      ref={control}
      onPointerEnter={(event) => {
        cancelHover();
        if (event.pointerType !== "mouse" || event.buttons || disabled || covered || open) return;
        hover.current = window.setTimeout(() => onChange("preview"), 180);
      }}
      onPointerLeave={() => {
        cancelHover();
        if (state === "preview") {
          hover.current = window.setTimeout(() => onChange(false), 210);
        }
      }}
    >
      <SessionOrb
        mode={mode}
        working={working}
        palette={palette}
        covered={covered || (open && mode !== "compact")}
      />
      <Button
        variant="ghost"
        isIconOnly
        size="lg"
        icon={pinned ? <X /> : <Settings />}
        label={pinned ? closeLabel : label}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        aria-haspopup="dialog"
        isDisabled={disabled}
        clickAction={() => {
          cancelHover();
          onChange(pinned ? false : "pinned");
        }}
      />
      {(open || present) && (
        <div
          className="orb-menu"
          id={id}
          role="dialog"
          aria-label={label}
          ref={menu}
          onPointerDownCapture={pin}
          onFocusCapture={pin}
          inert={!open}
        >
          {children}
        </div>
      )}
    </div>
  );
}
