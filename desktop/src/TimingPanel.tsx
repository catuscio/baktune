import type { ReactNode } from "react";
import { ChartNoAxesColumn } from "lucide-react";
import { Group, Status } from "./Workspace";
import {
  type Timing,
  type Track,
  type Section,
  referenceDelta,
  referenceRoles,
  roleLabel,
  sectionFromCandidate,
} from "./sessionTypes";

type Props = {
  t: (ko: string, en: string) => string;
  btn: (
    label: string,
    fn: () => unknown,
    primary?: boolean,
    disabled?: boolean,
  ) => ReactNode;
  analysis?: Timing;
  selected?: Track;
  busy: string;
  analyze: () => unknown;
  useCandidate: (row: Section, source: string, delta: number) => void;
};

const signed = (value: number) => `${value > 0 ? "+" : ""}${value} ms`;
export default function TimingPanel({
  t,
  btn,
  analysis,
  selected,
  busy,
  analyze,
  useCandidate,
}: Props) {
  const recheck = btn(t("다시 확인", "Recheck"), analyze);
  if (!analysis) return busy ? null : recheck;
  const grid = t("박자 눈금", "Beat grid");
  return (
    <Group
      title={t("타이밍 후보", "Timing candidates")}
      icon={ChartNoAxesColumn}
      action={
        <div className="cluster">
          {analysis.cached && <Status label={t("저장한 분석", "Cached")} />}
          {recheck}
        </div>
      }
      description={t(
        "추정한 음의 시작을 기준과 비교해요. 왼쪽은 빠르게, 오른쪽은 늦게 연주한 음이에요.",
        "These are estimated note starts. Earlier notes appear on the left, later notes on the right.",
      )}
    >
      {!analysis.candidates.length && (
        <p>
          {t(
            "음의 시작을 찾지 못했어요. 선택한 파일과 역할을 확인하세요.",
            "No clear note starts detected. Check the selected files and roles.",
          )}
        </p>
      )}
      {analysis.candidates.map((c, i) => {
        const role = c.source.replace(/\d+$/, "");
        const match = referenceDelta(c, selected);
        const delta = match ?? c.ms;
        const reference = match == null ? grid : selected!.name;
        const close = c.flags?.includes("multiple");
        const facts = referenceRoles.filter(
          (key) => c[key] !== "" && c[key] != null,
        );
        return (
          <div className="hit-row" key={i}>
            <b>
              {t(`${c.bar}마디 ${c.beat}박`, `Bar ${c.bar} · ${c.beat}`)}{" "}
              {c.sub === "1" ? "" : c.sub}
            </b>
            <span title={analysis.sources?.[c.source]}>
              {roleLabel(role, t)} {c.source.slice(role.length)}
            </span>
            <div className="deviation" aria-hidden>
              <i
                style={{ left: Math.max(2, Math.min(98, 50 + delta)) + "%" }}
              />
            </div>
            <strong>{signed(delta)}</strong>
            <div className="hit-meta">
              <small title={reference}>
                {selected && match == null
                  ? t("기준음 없음 · 눈금 사용", "No match · using grid")
                  : match == null
                    ? grid
                    : t("선택한 트랙 기준", "Selected reference")}
              </small>
              {c.flags && (
                <small>
                  {close
                    ? t("여러 음 겹침", "Several nearby notes")
                    : c.flags.includes("cymbal_only")
                      ? t("심벌만 감지", "Cymbal only")
                      : t("직접 확인", "Check by ear")}
                </small>
              )}
              {(match != null ||
                facts.length > 0 ||
                c.hold_ms != null ||
                c.gap_ms != null ||
                c.attack_db_rel != null) && (
                <details>
                  <summary>{t("측정값", "Measurements")}</summary>
                  {match != null && (
                    <small>
                      {grid} {signed(c.ms)}
                    </small>
                  )}
                  {facts.map((key) => (
                    <small key={key}>
                      {roleLabel(key, t)} {signed(Number(c[key]))}
                    </small>
                  ))}
                  {c.hold_ms != null && (
                    <small>
                      {t("지속", "Hold")} {c.hold_ms} ms
                    </small>
                  )}
                  {c.gap_ms != null && (
                    <small>
                      {t("간격", "Gap")} {c.gap_ms} ms
                    </small>
                  )}
                  {c.attack_db_rel != null && (
                    <small>
                      {t("상대 강도", "Relative level")} {c.attack_db_rel} dB
                    </small>
                  )}
                </details>
              )}
            </div>
            {btn(
              t("비교안에 담기", "Use in comparison"),
              () =>
                useCandidate(sectionFromCandidate(c, delta), reference, delta),
              false,
              !Number.isFinite(delta) || delta === 0,
            )}
          </div>
        );
      })}
    </Group>
  );
}
