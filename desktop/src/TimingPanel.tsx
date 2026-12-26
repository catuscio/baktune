import { useState, type ReactNode } from "react";
import { ChartNoAxesColumn } from "lucide-react";
import { Group, Status } from "./Workspace";
import {
  type Timing,
  type Track,
  type Section,
  bassListeningTimes,
  candidateEvidence,
  fallbackMessage,
  modelOutcomes,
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
  const [limit, setLimit] = useState(8);
  const recheck = btn(t("다시 확인", "Recheck"), analyze);
  if (!analysis) return busy ? null : recheck;
  const fallback = fallbackMessage(analysis.model_evidence, t);
  const times = bassListeningTimes(analysis);
  const guitar = analysis.model_evidence?.guitar;
  const grid = t("박자 눈금", "Beat grid");
  return (
    <Group
      title={t("먼저 들어볼 구간", "Where to listen first")}
      icon={ChartNoAxesColumn}
      action={
        <div className="cluster">
          {analysis.cached && <Status label={t("저장한 분석", "Cached")} />}
          {recheck}
        </div>
      }
      description={t(
        `곡 전체에서 음의 시작 ${analysis.count.toLocaleString()}개를 찾았어요. ${analysis.bars}개 마디에서 기준과 차이가 큰 음부터 보여줘요. −는 빠르게, +는 늦게 연주한 음이에요.`,
        `Measured ${analysis.count.toLocaleString()} note starts across the song. The largest differences in ${analysis.bars} bars come first. − is early, + is late.`,
      )}
    >
      {modelOutcomes(analysis.model_evidence)?.drums?.status === "evidence" && (
        <p>
          {t(
            "Drum Bleed로 일반 목록을 걸렀어요. 실제 약한 타격도 빠질 수 있어요. 상세 정보와 편집 보호는 유지돼요.",
            "Drum Bleed filtered the main list. Some real soft hits may be hidden. Details and edit protection are unchanged.",
          )}
        </p>
      )}
      {times.length > 0 && (
        <p>
          {t(
            `Basic Pitch가 베이스에서 추가로 찾은 곳을 들어보세요. 곡 시작 기준 ${times.join("초, ")}초입니다. 이동 제안에는 쓰지 않았어요.`,
            `Listen for possible bass notes at ${times.join("s, ")}s from the start. These Basic Pitch cues stay out of timing proposals.`,
          )}
        </p>
      )}
      {guitar?.pack === "guitar" &&
        guitar.status === "evidence" &&
        typeof guitar.sustained === "number" &&
        typeof guitar.corroborated === "number" &&
        guitar.corroborated > 0 && (
          <p>
            {t(
              `기본 분석과 Basic Pitch가 함께 찾은 기타 음 ${guitar.corroborated}개 중 ${guitar.sustained}개에서 같은 음높이가 이어졌어요.`,
              `Of ${guitar.corroborated} guitar starts that matched Basic Pitch, ${guitar.sustained} also had evidence of a sustained pitch.`,
            )}
          </p>
        )}
      {fallback && <p role="status">{fallback}</p>}
      {!analysis.candidates.length && (
        <p>
          {t(
            "음의 시작을 찾지 못했어요. 선택한 파일과 역할을 확인하세요.",
            "No clear note starts detected. Check the selected files and roles.",
          )}
        </p>
      )}
      {analysis.candidates.slice(0, limit).map((c, i) => {
        const role = c.source.replace(/\d+$/, "");
        const match = referenceDelta(c, selected);
        const delta = match ?? c.ms;
        const reference = match == null ? grid : selected!.name;
        const close = c.flags?.includes("multiple");
        const evidence = candidateEvidence(c, t);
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
                c.local_ms != null ||
                facts.length > 0 ||
                evidence.length > 0 ||
                c.hold_ms != null ||
                c.gap_ms != null ||
                c.attack_db_rel != null) && (
                <details>
                  <summary>{t("측정값", "Measurements")}</summary>
                  {evidence.map((line) => (
                    <small key={line}>{line}</small>
                  ))}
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
                  {c.local_ms != null && (
                    <small>
                      {t(
                        "직전 최대 4마디의 같은 트랙 중앙값과 차이",
                        "Difference from the recent median on this track (up to 4 bars)",
                      )}{" "}
                      {signed(c.local_ms)}
                    </small>
                  )}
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
      {limit < analysis.candidates.length && (
        <div className="cluster">
          {btn(t("후보 더 보기", "More candidates"), () =>
            setLimit((value) => value + 24),
          )}
        </div>
      )}
    </Group>
  );
}
