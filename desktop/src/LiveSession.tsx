import { useEffect, useEffectEvent, type ReactNode } from "react";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { AudioLines } from "lucide-react";
import type { Section } from "./sessionTypes";

type Localized = (ko: string, en: string) => string;
type Wave = { source: string; peaks: number[]; markers: number[] };
export type Cue = {
  id: string;
  first: number;
  last: number;
  stage: "measuring" | "measured" | "failed";
  token: string;
  wave?: Wave;
};
export type Suggestion = {
  id: string;
  token: string;
  sections: Section[];
  view?: string;
};

// Watch fixed metadata in Rust. Do not wake the audio worker for idle polls.
// A new subscription reads once, including messages that arrived before mount.
export function useLiveChanges(
  key: string,
  receive: (current: () => boolean, deferred: boolean) => Promise<boolean>,
  unavailable: () => void,
) {
  const deliver = useEffectEvent(receive);
  const lost = useEffectEvent(unavailable);
  useEffect(() => {
    if (!key) return;
    let cancelled = false;
    let seen: string | undefined;
    let deferred: string | undefined;
    let timer: number | undefined;
    let reading = false;
    async function check() {
      if (cancelled || reading || document.hidden) return;
      reading = true;
      window.clearTimeout(timer);
      try {
        const stamp = await window.__TAURI__.core.invoke<string | null>(
          "link_revision",
        );
        if (cancelled) return;
        if (stamp === null) {
          lost();
          cancelled = true;
          return;
        }
        if (stamp !== seen) {
          if (await deliver(() => !cancelled, deferred === stamp)) {
            seen = stamp;
            deferred = undefined;
          } else {
            deferred = stamp;
          }
        }
      } catch {
        if (!cancelled) lost();
      } finally {
        reading = false;
        if (!cancelled && !document.hidden)
          timer = window.setTimeout(check, 600);
      }
    }
    void check();
    document.addEventListener("visibilitychange", check);
    window.addEventListener("focus", check);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", check);
      window.removeEventListener("focus", check);
    };
  }, [key]);
}

function passage(first: number, last: number, t: Localized) {
  const span = first === last ? String(first) : `${first}–${last}`;
  return t(span + "마디", (first === last ? "Bar " : "Bars ") + span);
}

export function suggestionLabel(rows: Section[], t: Localized) {
  const { first, last, ms } = rows[0];
  return `${passage(first, last, t)} · ${ms > 0 ? "+" : ""}${ms}\u00a0ms${rows.length > 1 ? t(` 외 ${rows.length - 1}건`, ` + ${rows.length - 1} more`) : ""}`;
}

export function LiveSession({
  t,
  cue,
  suggestion,
  follow,
  toggle,
  action,
  compact,
  seen,
}: {
  t: Localized;
  cue?: Cue;
  suggestion?: Suggestion;
  follow: boolean;
  toggle: (on: boolean) => void;
  action?: ReactNode;
  compact: boolean;
  seen: boolean;
}) {
  const text = suggestion
    ? t("새 제안", "New proposal") +
      " · " +
      suggestionLabel(suggestion.sections, t)
    : cue
      ? passage(cue.first, cue.last, t) +
        " · " +
        (cue.stage === "measuring"
          ? t("AI가 확인 중", "Assistant measuring")
          : cue.stage === "failed"
            ? t("측정 중단", "Measurement stopped")
            : t("AI가 확인한 구간", "Inspected by assistant"))
      : seen
        ? t("AI가 분석 결과를 확인했어요", "Measurements seen by assistant")
        : t("AI와 공유 중", "Shared with assistant");
  const wave =
    follow && !compact && !suggestion && cue?.stage !== "failed"
      ? cue?.wave
      : undefined;
  return (
    <div className="ai-live">
      <div className="ai-line">
        <AudioLines size={18} aria-hidden />
        <span aria-live="polite">{text}</span>
        {action}
        <CheckboxInput
          label={t("AI 따라가기", "Follow assistant")}
          value={follow}
          onChange={toggle}
        />
      </div>
      {wave && cue && (
        <figure className="ai-focus">
          <figcaption>
            {wave.source} · {passage(cue.first, cue.last, t)}
          </figcaption>
          <svg viewBox="0 0 640 100" preserveAspectRatio="none" aria-hidden>
            <path
              vectorEffect="non-scaling-stroke"
              d={wave.peaks
                .map(
                  (v, i) =>
                    `M${((i + 0.5) * 640) / wave.peaks.length} ${50 - v * 0.48}v${v * 0.96}`,
                )
                .join("")}
            />
            {wave.markers.map((value, i) => (
              <line key={i} x1={value * 640} x2={value * 640} y1="0" y2="100" />
            ))}
          </svg>
        </figure>
      )}
    </div>
  );
}
