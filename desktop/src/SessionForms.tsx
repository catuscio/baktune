import { choiceLabel } from "./locale";
import { ListenButton } from "./ListenButton";
import type { ReactNode } from "react";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { Heading } from "@astryxdesign/core/Heading";
import { NumberInput } from "@astryxdesign/core/NumberInput";
import { Selector } from "@astryxdesign/core/Selector";
import "./forms.css";

type Obj = Record<string, any>;
import { referenceRoles, type Track, type Section } from "./sessionTypes";
type Common = {
  t: (ko: string, en: string) => string;
  btn: (
    text: string,
    fn: () => unknown,
    primary?: boolean,
    disabled?: boolean,
  ) => ReactNode;
};
type Existing = Common & {
  project: Obj;
  run: (message: string, fn: (job: string) => Promise<void>) => Promise<void>;
  api: (action: string, args: Obj) => Promise<Obj>;
};
type ImportProps = Common & {
  changes: string[];
  setChanges: (v: string[]) => void;
  downbeat: number;
  setDownbeat: (v: number) => void;
  bpm: number;
  setBpm: (v: number) => void;
  reference: string;
  setRef: (v: string) => void;
  embed: boolean;
  setEmbed: (v: boolean) => void;
  tracks: Track[];
  setTracks: (v: Track[]) => void;
  mics: string[];
  setMics: (v: string[]) => void;
  roles: Record<string, string>;
  create: () => unknown;
};
const isReference = (role: string) => referenceRoles.includes(role);
const isMic = (role: string) => !isReference(role) && role !== "skip";
const english: Record<string, string> = {
  kick: "Kick",
  snare: "Snare",
  bottom: "Snare bottom",
  hat: "Hi-hat",
  tom: "Tom",
  oh: "Overhead",
  room: "Room",
  drum: "Other drum mic",
  guitar: "Guitar",
  backing: "Other backing",
  bass: "Bass",
  rhythm: "Rhythm guitar",
  lead: "Lead guitar",
  vocal: "Vocals",
  other: "Unassigned",
  skip: "Exclude",
};

export function ImportTracks({
  t,
  bpm,
  setBpm,
  changes,
  setChanges,
  downbeat,
  setDownbeat,
  reference,
  setRef,
  embed,
  setEmbed,
  tracks,
  setTracks,
  mics,
  setMics,
  roles,
  btn,
  create,
}: ImportProps) {
  const roleOptions = Object.entries(roles).map(([value, name]) => ({
    value,
    label: t(name, english[value] || value),
  }));
  const references = tracks
    .filter((x) => isReference(x.role))
    .map((x) => ({ value: x.id, label: x.name }));
  function changeRole(x: Track, role: string) {
    setTracks(tracks.map((y) => (y.id === x.id ? { ...y, role } : y)));
    if (!isMic(role)) setMics(mics.filter((id) => id !== x.id));
    if (!isReference(role) && x.id === reference) setRef("");
  }
  const anchor = tracks.find((x) => x.id === mics[0]);
  const incompatibleSource =
    anchor &&
    tracks.find(
      (x) =>
        x.role !== "skip" &&
        (x.frames !== anchor.frames ||
          x.rate !== anchor.rate ||
          ![1, 2].includes(x.channels)),
    );
  const count = t(
    `드럼 마이크 ${mics.length}개 선택`,
    `${mics.length} drum mics selected`,
  );
  return (
    <div className="session-form">
      <div className="sf-settings">
        <NumberInput
          label={t("템포 (BPM)", "Tempo (BPM)")}
          value={bpm}
          min={changes.length ? 20 : 30}
          max={changes.length ? 400 : 300}
          isDisabled={changes.length > 0}
          isWheelEnabled={false}
          onChange={setBpm}
          width="100%"
        />
        <Selector
          label={t("타이밍 기준", "Timing reference")}
          options={[
            { value: "grid", label: t("박자 눈금", "Beat grid") },
            ...references,
          ]}
          value={reference || "grid"}
          onChange={(v) => setRef(v === "grid" ? "" : v)}
          width="100%"
        />
        <CheckboxInput
          label={t("원본도 프로젝트에 복사", "Copy sources into project")}
          value={embed}
          onChange={setEmbed}
        />
      </div>
      <details className="sf-panel">
        <summary>
          {t(
            "첫 마디 위치 · 템포와 박자 변화",
            "First downbeat · tempo and meter changes",
          )}
        </summary>
        <NumberInput
          width="100%"
          label={t("첫 마디 시작 (초)", "Bar one starts at (seconds)")}
          min={0}
          step={0.01}
          value={downbeat}
          isWheelEnabled={false}
          onChange={setDownbeat}
        />
        {changes.map((item, i) => {
          const [bar, speed, meter] = item.split(":");
          function update(field: number, value: string) {
            const next = item.split(":");
            next[field] = value;
            setChanges(changes.map((v, j) => (j === i ? next.join(":") : v)));
            if (i === 0 && field === 1) setBpm(Number(value));
          }
          return (
            <div className="timing-row" key={i}>
              <NumberInput
                label={t("시작 마디", "From bar")}
                value={+bar}
                min={1}
                isIntegerOnly
                isDisabled={!i}
                isWheelEnabled={false}
                onChange={(v) => update(0, String(v))}
                width="100%"
              />
              <NumberInput
                label="BPM"
                value={+speed}
                min={20}
                max={400}
                isWheelEnabled={false}
                onChange={(v) => update(1, String(v))}
                width="100%"
              />
              <NumberInput
                label={t("박 수", "Beats")}
                value={+meter.split("/")[0]}
                min={1}
                max={32}
                isIntegerOnly
                isWheelEnabled={false}
                onChange={(v) => update(2, v + "/" + meter.split("/")[1])}
                width="100%"
              />
              <Selector
                label={t("음표 단위", "Beat unit")}
                value={meter.split("/")[1]}
                options={["1", "2", "4", "8", "16", "32"].map((v) => ({
                  value: v,
                  label: "1/" + v,
                }))}
                onChange={(v) => update(2, meter.split("/")[0] + "/" + v)}
                width="100%"
              />
              {btn(
                t("삭제", "Remove"),
                () => setChanges(changes.filter((_, j) => j !== i)),
                false,
                !i && changes.length > 1,
              )}
            </div>
          );
        })}
        {btn(t("박자 추가", "Add meter"), () =>
          setChanges([
            ...changes,
            changes.length
              ? changes.at(-1)!.replace(/^\d+/, (v) => String(+v + 1))
              : "1:" + bpm + ":4/4",
          ]),
        )}
      </details>
      <div className="sf-title">
        <Heading level={4} accessibilityLevel={3}>
          {t("드럼 마이크 묶기", "Group drum microphones")}
        </Heading>
        <span role="status">{count}</span>
      </div>
      <p>
        {t(
          "이름으로 추정한 역할을 확인하세요. 같은 연주를 녹음한 드럼 트랙만 체크하세요. 반주는 체크하지 않아도 들려요.",
          "Check the suggested roles. Select only drum tracks from the same take. Leave backing tracks unchecked.",
        )}
      </p>
      <div className="sf-tracks">
        {tracks.map((x) => {
          const checked = mics.includes(x.id);
          const mic = isMic(x.role);
          const incompatible = mic && !x.eligible;
          return (
            <div
              key={x.id}
              className="track sf-track"
              data-picked={checked || undefined}
            >
              <div className="sf-name">
                <CheckboxInput
                  label={x.name}
                  value={checked}
                  isDisabled={!mic || !x.eligible}
                  onChange={(v) =>
                    setMics(
                      v ? [...mics, x.id] : mics.filter((id) => x.id !== id),
                    )
                  }
                />
              </div>
              <span
                className="sf-file"
                data-issue={!!x.error || incompatible || undefined}
              >
                {x.error
                  ? t("WAV를 다시 내보내세요", "Re-export this WAV")
                  : incompatible
                    ? t(
                        "모노·스테레오 PCM24 필요",
                        "Requires mono or stereo PCM24",
                      )
                    : `${x.format.replace("_", " ")} · ${x.rate / 1000} kHz · ${x.channels === 1 ? t("모노", "Mono") : x.channels === 2 ? t("스테레오", "Stereo") : x.channels + "ch"}`}
              </span>
              <Selector
                label={t(x.name + " 역할", "Role for " + x.name)}
                isLabelHidden
                value={x.role}
                options={roleOptions}
                isDisabled={!!x.error}
                onChange={(role) => changeRole(x, role)}
                width="100%"
              />
            </div>
          );
        })}
      </div>
      {incompatibleSource && anchor && (
        <p role="alert">
          {incompatibleSource.name} ·{" "}
          {t(
            "같은 시작과 끝, " +
              anchor.rate +
              "Hz의 모노 또는 스테레오 WAV로 다시 내보내거나 제외하세요.",
            "Use mono or stereo WAVs with the same start and end at " +
              anchor.rate +
              " Hz, or exclude this track.",
          )}
        </p>
      )}
      <div className="sf-actions sf-save">
        <span>
          {embed
            ? t(
                "원본을 복사해 함께 저장해요.",
                "Originals will be copied into the project.",
              )
            : t(
                "원본은 현재 위치에서 불러와요.",
                "Originals stay in their current folder.",
              )}
        </span>
        {btn(
          t("작업 저장", "Save project"),
          create,
          true,
          !mics.length || !!incompatibleSource,
        )}
      </div>
    </div>
  );
}

type RelinkProps = Existing & {
  pick: (kind: string) => Promise<string | null>;
  load: (p: Obj) => Promise<void>;
};
export function RelinkTracks({
  t,
  project,
  btn,
  run,
  pick,
  load,
  api,
}: RelinkProps) {
  const missing: Track[] = project.tracks.filter(
    (x: Track) => x.status !== "ok",
  );
  return (
    <div className="session-form">
      <Heading level={4} accessibilityLevel={3}>
        {t("원본 다시 연결", "Reconnect sources")}
      </Heading>
      <p>
        {t(
          "기존 선택은 그대로 보관돼요. 처음 불러온 파일과 내용이 같아야 다시 연결할 수 있어요.",
          "Your choices are preserved. Locate files with the same content as the originals.",
        )}
      </p>
      {missing.map((x) => (
        <div key={x.id} className="sf-item">
          <strong>{x.name}</strong>
          <span data-issue>
            {x.status === "changed"
              ? t("내용이 달라요", "Content changed")
              : t("파일을 찾을 수 없어요", "Missing file")}
          </span>
          <div role="group" aria-label={x.name}>
            {btn(t("원본 위치 찾기", "Locate original"), () =>
              run(t("원본 대조 중", "Matching original"), async () => {
                const file = await pick("wav");
                if (file)
                  await load(
                    await api("relink", {
                      project: project.project,
                      id: x.id,
                      path: file,
                      revision: project.revision,
                    }),
                  );
              }),
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

type CompareProps = Existing & {
  review?: Obj;
  setReview: (v: Obj) => void;
  openTake: (review: Obj, n: number) => unknown;
  chart: string;
  rows: Section[];
  setRows: (v: Section[]) => void;
  defaults: Section;
  compare: () => unknown;
};
export function ComparePanel({
  t,
  project,
  review,
  setReview,
  btn,
  run,
  api,
  openTake,
  chart,
  rows,
  setRows,
  defaults,
  compare,
}: CompareProps) {
  const saved = Object.entries<Obj | null>(review?.saved ?? {});
  const done = saved.filter(([, r]) => r?.approved && !r.flag).length;
  const fields: [keyof Section, string][] = [
    ["first", t("첫 마디", "Start bar")],
    ["last", t("끝 마디", "End bar")],
    ["bar", t("대상 마디", "Hit bar")],
    ["beat", t("박", "Beat")],
    ["ms", t("이동 (ms)", "Shift (ms)")],
  ];
  function issue(row: Section, i: number) {
    if (row.first > row.last || row.bar < row.first || row.bar > row.last)
      return t(
        "대상 마디가 구간 안에 있어야 해요.",
        "The hit must fall within the range.",
      );
    if (i > 0 && rows[i - 1].last >= row.first)
      return t(
        "앞 구간이 끝난 다음 마디부터 지정하세요.",
        "Start after the previous range ends.",
      );
    const track = project.tracks[0];
    if (
      !project.tempoChanges &&
      !project.downbeatFrame &&
      track &&
      (row.last * 240 * track.rate) / project.bpm > track.frames + 0.5
    )
      return t(
        "구간 끝이 녹음 길이를 넘어요.",
        "This range extends past the recording.",
      );
    const pad =
      row.first > 1 &&
      row.bar === row.first &&
      row.beat <
        1 +
          (Math.max(0.2, 0.091 + (2 * Math.abs(row.ms)) / 1000) * project.bpm) /
            60
        ? 1
        : 0;
    if (
      !project.tempoChanges &&
      ((row.last - row.first + 1 + pad) * 240) / project.bpm > 20
    )
      return t(
        "구간을 20초 이내로 줄여 주세요.",
        "Shorten this range to 20 seconds.",
      );
    if (!project.tempoChanges && (row.beat < 1 || row.beat >= 5))
      return t(
        "박은 1 이상 5 미만으로 입력하세요.",
        "Enter a beat from 1 up to but excluding 5.",
      );
    if (!row.ms || !Number.isFinite(row.ms))
      return t("0이 아닌 이동량을 입력하세요.", "Enter a nonzero shift.");
    return "";
  }
  const errors = rows.map(issue);
  return (
    <div className="session-form">
      {review && (
        <div className="panel sf-panel">
          <div className="sf-actions">
            <Heading level={4} accessibilityLevel={3}>
              {t(
                `선택 완료 ${done} / ${saved.length}`,
                `${done} of ${saved.length} chosen`,
              )}
            </Heading>
            <ListenButton
              primary
              label={t("이어서 듣기", "Resume")}
              open={() => openTake(review, review.last)}
            />
            <Selector
              label={t("비교 버전", "Comparison version")}
              isLabelHidden
              width={144}
              value={review.review}
              options={project.versions.map((v: string, i: number) => ({
                value: v,
                label: t(`버전 ${i + 1}`, `Version ${i + 1}`),
              }))}
              onChange={(v) =>
                void run(t("버전 확인 중", "Opening version"), async () =>
                  setReview(
                    await api("song_open", {
                      project: project.project,
                      review: v,
                    }),
                  ),
                )
              }
            />
          </div>
          {saved.map(([i, r]) => {
            const range = t(
              review.player.ranges[+i - 1] + "마디",
              "Bars " + review.player.ranges[+i - 1],
            );
            return (
              <div className="sf-item" key={i}>
                <strong>{range}</strong>
                <span
                  data-choice={
                    r?.flag ? "revisit" : r?.approved ? "chosen" : "pending"
                  }
                >
                  {r?.flag
                    ? t("다시 듣기", "Revisit")
                    : r?.approved
                      ? `✓ ${r.approved}  ${choiceLabel(review.labels?.[i]?.[r.approved] ?? "")}`
                      : t("미선택", "Pending")}
                </span>
                <div role="group" aria-label={range}>
                  <ListenButton
                    label={range + " · " + t("듣기", "Listen")}
                    open={() => openTake(review, +i)}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
      <Heading level={4} accessibilityLevel={3}>
        {t("새 비교안", "New comparison")}
      </Heading>
      <p>
        {t(
          "구간마다 한 타격을 골라 원본과 전체·절반 이동을 비교해요. 음수는 앞당기고 양수는 늦춰요.",
          "Choose one hit per range. Compare the original, full and half shifts. Negative shifts play earlier.",
        )}
      </p>
      {chart && (
        <details>
          <summary>
            {t("AI가 제안한 원래 이동량", "AI proposal · original shifts")}
          </summary>
          <iframe
            sandbox=""
            referrerPolicy="no-referrer"
            title={t("이동량 설명", "Proposed shifts")}
            srcDoc={chart}
          />
        </details>
      )}
      {rows.map((row, i) => (
        <div
          className="sf-range"
          key={i}
          role="group"
          aria-label={t(`구간 ${i + 1}`, `Range ${i + 1}`)}
        >
          <div className="sf-fields">
            {fields.map(([k, label]) => (
              <NumberInput
                key={k}
                label={label}
                value={row[k]}
                isIntegerOnly={k !== "beat" && k !== "ms"}
                step={k === "beat" ? 0.25 : 1}
                isWheelEnabled={false}
                min={k === "ms" ? undefined : 1}
                width="100%"
                onChange={(value) =>
                  setRows(
                    rows.map((r, n) => (n === i ? { ...r, [k]: value } : r)),
                  )
                }
              />
            ))}
            {btn(
              t("빼기", "Remove"),
              () => setRows(rows.filter((_, index) => index !== i)),
              false,
              rows.length === 1,
            )}
          </div>
          {errors[i] && <p role="alert">{errors[i]}</p>}
        </div>
      ))}
      <div className="sf-actions">
        {btn(
          t("+ 구간 추가", "+ Add range"),
          () => {
            const first = rows[rows.length - 1].last + 1;
            setRows([
              ...rows,
              { ...defaults, first, last: first + 1, bar: first },
            ]);
          },
          false,
          rows.length >= 100,
        )}
        {btn(
          t("비교본 만들기", "Prepare takes"),
          compare,
          true,
          errors.some(Boolean),
        )}
      </div>
    </div>
  );
}
