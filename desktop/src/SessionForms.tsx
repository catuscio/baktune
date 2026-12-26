import { choiceLabel } from "./locale";
import { ListenButton } from "./ListenButton";
import { useState, type ReactNode } from "react";
import { RadioList, RadioListItem } from "@astryxdesign/core/RadioList";
import { Group } from "./Workspace";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { Heading } from "@astryxdesign/core/Heading";
import { NumberInput } from "@astryxdesign/core/NumberInput";
import { Selector } from "@astryxdesign/core/Selector";
import "./forms.css";

type Obj = Record<string, any>;
import {
  adjustSection,
  canLink,
  canReference,
  checkLabel,
  instruments,
  instrumentLabel,
  layoutFor,
  mainTrack,
  type Instrument,
  type Performance,
  techniques,
  techniqueLabel,
  roleLabel,
  roleNames,
  selectedCheck,
  type Track,
  type Section,
} from "./sessionTypes";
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
export type SetupHint = {
  id: string;
  instrument: Instrument;
  microphones: string[];
  roles: Record<string, string>;
  reference: string;
  bpm: number;
  estimated?: boolean;
  style: string;
};
type ImportProps = Common & {
  hint?: SetupHint;
  connected: boolean;
  changes: string[];
  setChanges: (v: string[]) => void;
  downbeat: number;
  setDownbeat: (v: number) => void;
  bpm: number;
  estimateId?: string;
  expired: boolean;
  setBpm: (v: number, source?: string) => void;
  tracks: Track[];
  setTracks: (v: Track[]) => void;
  create: (selection: ImportSelection) => unknown;
};

export type ImportSelection = Performance & {
  roles: Record<string, string>;
  microphones: string[];
  reference: string | null;
  embed: boolean;
};

export function ImportTracks({
  hint,
  connected,
  t,
  bpm,
  estimateId,
  expired,
  setBpm,
  changes,
  setChanges,
  downbeat,
  setDownbeat,
  tracks,
  setTracks,
  btn,
  create,
}: ImportProps) {
  const [instrument, choose] = useState<Instrument | undefined>(
    hint?.instrument,
  );
  const [style, setStyle] = useState(hint?.style ?? "");
  const [mics, setMics] = useState<string[]>(hint?.microphones ?? []);
  const [reference, setRef] = useState(hint?.reference ?? "");
  const [embed, setEmbed] = useState(false);
  const [confirmed, confirm] = useState(false);

  const [applied, setApplied] = useState(hint?.id ?? "");
  const [manualTempo, setManualTempo] = useState(!!hint && !hint.estimated);
  const keepTempo = manualTempo || changes.length > 0;
  function enterTempo(value: number) {
    setManualTempo(true);
    setBpm(value);
  }
  function apply(h: SetupHint) {
    choose(h.instrument);
    setStyle(h.style);
    setTracks(
      tracks.map((track) => ({
        ...track,
        role: h.roles[track.id] ?? track.role,
      })),
    );
    setMics(h.microphones);
    setRef(h.reference);
    // A new grouping for this folder carries no downbeat or meter map.
    // Keep the origin ID too if a map still depends on an old estimate.
    if (!keepTempo) {
      setManualTempo(!h.estimated);
      setBpm(h.bpm, h.estimated ? h.id : undefined);
    }
    confirm(false);
    setApplied(h.id);
  }
  const hintCard = hint && hint.id !== applied && (
    <Group
      title={t("대화에서 정한 구성", "Setup from your conversation")}
      action={btn(t("구성 확인하기", "Review setup"), () => apply(hint), true)}
    >
      <p>
        {instrumentLabel(hint.instrument, t)} · {hint.bpm} BPM
        {hint.estimated && t(" (자동 추정)", " (estimated)")} ·{" "}
        {t("기준", "Reference")}{" "}
        {tracks.find((x) => x.id === hint.reference)?.name ??
          t("박자 눈금", "Beat grid")}
      </p>
      <p>
        {hint.microphones
          .map((id) => tracks.find((x) => x.id === id)?.name)
          .join(" · ")}
      </p>
      {keepTempo && (
        <p>
          {t(
            `현재 ${bpm} BPM과 첫 박, 템포·박자 변경을 유지해요.`,
            `Your current ${bpm} BPM, first downbeat, tempo and meter changes will stay in place.`,
          )}
        </p>
      )}
    </Group>
  );
  const question = instrument
    ? t("작업할 악기", "Instrument")
    : t(
        "어떤 악기의 타이밍을 맞출까요?",
        "Which instrument do you want to adjust?",
      );
  const picker = (
    <Group title={question}>
      <RadioList
        label={question}
        isLabelHidden
        orientation="horizontal"
        controlClassName="sf-instruments"
        value={instrument || ""}
        onChange={(id) => {
          const value = instruments.find((i) => i === id);
          if (!value || value === instrument) return;
          choose(value);
          setApplied("");
          setStyle(value === "drums" ? "" : techniques[value][0]);
          setMics([]);
          setRef("");
          confirm(false);
        }}
      >
        {instruments.map((value) => (
          <RadioListItem
            key={value}
            value={value}
            label={instrumentLabel(value, t)}
          />
        ))}
      </RadioList>
      {!instrument && (
        <p>
          {t(
            "연주마다 승인과 출력을 따로 저장해요. 파일이 헷갈리면 AI에게 “박튠 녹음 목록을 같이 봐 줘”라고 말하세요.",
            "Each performance has its own choices and exports. Unsure which files to pick? Ask your assistant to check the BakTune recording list with you.",
          )}
        </p>
      )}
    </Group>
  );
  if (!instrument)
    return (
      <div className="session-form">
        {hintCard}
        {hintCard ? (
          <details className="manual">
            <summary>{t("직접 선택하기", "Choose manually")}</summary>
            {picker}
          </details>
        ) : (
          picker
        )}
        <Group
          title={t("파일명으로 추정한 역할", "Suggested roles from filenames")}
        >
          <div className="sf-roles">
            {Object.keys(roleNames).map((role) => {
              const files = tracks.filter((x) => x.role === role);
              if (!files.length) return null;
              return (
                <div
                  key={role}
                  data-issue={role === "other" || role === "skip" || undefined}
                >
                  <strong>
                    {roleLabel(role, t)} · {files.length}
                  </strong>
                  <span>{files.map((x) => x.name).join(" · ")}</span>
                </div>
              );
            })}
          </div>
        </Group>
        {tracks.some((x) => x.error) && (
          <details className="track-summary">
            <summary>{t("다시 확인할 파일", "Files to check")}</summary>
            {tracks
              .filter((x) => x.error)
              .map((x) => (
                <div key={x.id} className="recent">
                  <b>{x.name}</b>
                  <span data-issue={!!x.error || undefined}>
                    {x.error
                      ? t("다시 내보내기", "Re-export")
                      : roleLabel(x.role, t)}
                  </span>
                </div>
              ))}
          </details>
        )}
      </div>
    );
  const roleOptions = Object.keys(roleNames).map((value) => ({
    value,
    label: roleLabel(value, t),
  }));
  const {
    anchor,
    backing,
    roles,
    incompatible: incompatibleSource,
    differentEnds,
  } = layoutFor(instrument, tracks, mics);
  const references = backing.map((x) => ({ value: x.id, label: x.name }));
  const candidates = tracks.filter((x) => canLink(instrument, x.role));
  const otherFiles = tracks.filter((x) => !canLink(instrument, x.role));

  const changeRole = (x: Track, role: string) => {
    setTracks(tracks.map((y) => (y.id === x.id ? { ...y, role } : y)));
    confirm(false);
    if (mics.includes(x.id) && !canLink(instrument, role))
      setMics(mics.filter((id) => id !== x.id));
    if (x.id === reference && !canReference(instrument, role)) setRef("");
  };
  const row = (x: Track) => {
    const checked = mics.includes(x.id);
    const candidate = canLink(instrument, x.role);
    const incompatible = candidate && !x.eligible;
    const main = x.id === mics[0] && instrument !== "drums";
    return (
      <div
        key={x.id}
        className="track sf-track"
        data-picked={checked || undefined}
      >
        <div className="sf-name">
          {candidate ? (
            <CheckboxInput
              label={x.name}
              value={checked}
              isDisabled={!x.eligible}
              onChange={(v) => {
                setMics(v ? [...mics, x.id] : mics.filter((id) => x.id !== id));
                if (v && x.id === reference) setRef("");
                confirm(false);
              }}
            />
          ) : (
            x.name
          )}
        </div>
        <span
          className="sf-file"
          data-issue={
            !!x.error || incompatible || x === incompatibleSource || undefined
          }
        >
          {main && <strong>{t("분석 트랙", "Analysis track")} · </strong>}
          {x.error
            ? t("WAV를 다시 내보내세요", "Re-export this WAV")
            : incompatible && (x.rate < 22050 || x.rate > 384000)
              ? t("22.05~384 kHz 필요", "Requires 22.05–384 kHz")
              : incompatible
                ? t(
                    "편집용은 모노·스테레오 24비트 PCM 또는 32비트 float",
                    "To edit, use mono/stereo 24-bit PCM or 32-bit float",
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
  };
  const requireConfirmation =
    mics.length > 1 || (mics.length === 1 && backing.length > 0);
  const needsConfirmation = requireConfirmation && !confirmed;
  return (
    <div className="session-form">
      {hintCard}
      {picker}
      {applied && (
        <p>
          {t(
            "대화에서 제안한 구성이에요. 파일과 기준을 확인하세요.",
            "These choices came from your conversation. Check the files and timing reference.",
          )}
        </p>
      )}
      <div className="sf-title">
        <Heading level={4} accessibilityLevel={3}>
          {t("옮길 파일 선택", "Select files to adjust")}
        </Heading>
        <span role="status">
          {t(`${mics.length}개 선택`, `${mics.length} selected`)}
        </span>
      </div>
      <p>
        {instrument === "drums"
          ? t(
              "같은 연주를 담은 드럼 마이크만 모두 선택하세요. 오버헤드와 룸도 포함해요.",
              "Select all drum mics from this performance, including overheads and room mics.",
            )
          : t(
              "분석할 파일을 먼저 선택하세요. 같은 연주의 DI와 앰프는 함께, 따로 연주한 더블은 따로 작업해요.",
              "Select the track to analyze first. Link its DI and amp recordings. Work on separately played doubles one at a time.",
            )}
      </p>
      {!!candidates.length && (
        <div className="sf-tracks">{candidates.map(row)}</div>
      )}
      {!!otherFiles.length && (
        <details
          className="sf-others"
          open={
            !candidates.length ||
            (!!incompatibleSource &&
              !canLink(instrument, incompatibleSource.role))
          }
        >
          <summary>
            {t("다른 파일 보기 · 역할 변경", "Other files · change roles")} (
            {otherFiles.length})
          </summary>
          <p>
            {t(
              "파일명으로 추정한 역할을 확인하세요. 찾는 파일의 역할을 바꾸면 위에서 선택할 수 있어요.",
              "Check the roles suggested from filenames. Change a file’s role to select it above.",
            )}
          </p>
          <div className="sf-tracks">{otherFiles.map(row)}</div>
        </details>
      )}
      <p>
        {t(
          "체크하지 않은 미지정 파일은 제외해요. 반주는 함께 들을 수 있어요.",
          "Unselected, unassigned files are excluded. Backing tracks stay available for listening.",
        )}
      </p>
      {differentEnds && !incompatibleSource && (
        <p role="status" data-issue>
          {t(
            "반주 길이가 달라요. 짧은 반주가 끝나면 그 트랙만 조용해져요.",
            "Backing tracks end at different times. Shorter tracks fall silent when they end.",
          )}
        </p>
      )}
      {requireConfirmation && (
        <div className="sf-confirm">
          <CheckboxInput
            label={
              mics.length > 1
                ? t(
                    `선택한 ${mics.length}개 파일은 같은 연주를 동시에 녹음했고, 반주와 시작점이 같아요.`,
                    `The ${mics.length} selected files capture one performance together. All tracks start at the same point.`,
                  )
                : t(
                    "연주와 반주 파일의 시작점이 같아요.",
                    "The performance and backing tracks start at the same point.",
                  )
            }
            value={confirmed}
            onChange={confirm}
          />
        </div>
      )}
      <div className="sf-settings">
        <NumberInput
          label={
            estimateId && !changes.length
              ? t("추정 템포 (BPM)", "Estimated tempo (BPM)")
              : t("템포 (BPM)", "Tempo (BPM)")
          }
          value={bpm}
          min={changes.length ? 20 : 30}
          max={changes.length ? 400 : 300}
          isDisabled={changes.length > 0}
          isWheelEnabled={false}
          onChange={enterTempo}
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
        {instrument !== "drums" && (
          <Selector
            label={t("주요 주법", "Playing style")}
            width="100%"
            value={style}
            options={techniques[instrument].map((value) => ({
              value,
              label: techniqueLabel(value, t),
            }))}
            onChange={setStyle}
          />
        )}
      </div>
      {expired && (
        <div className="setting" role="alert">
          <p>
            {t(
              "이전 템포 추정이 만료됐어요. BPM을 수정하거나 직접 확인하세요.",
              "The previous tempo estimate expired. Enter the BPM or confirm this value.",
            )}
          </p>
          {btn(t(`${bpm} BPM으로 확인`, `Confirm ${bpm} BPM`), () =>
            enterTempo(bpm),
          )}
        </div>
      )}
      <details className="sf-panel">
        <summary>
          {t(
            "첫 마디 위치 · 템포와 박자 변화 · 원본 복사",
            "First downbeat · tempo and meter changes · copy sources",
          )}
        </summary>
        <NumberInput
          width="100%"
          label={t("첫 마디 시작 (초)", "Bar one starts at (seconds)")}
          min={0}
          step={0.001}
          value={downbeat}
          isWheelEnabled={false}
          onChange={setDownbeat}
        />
        <p>
          {t(
            "곡의 첫 마디가 시작되는 시간을 입력하세요. 악기가 나중에 들어와도 첫 마디는 같아요. 카운트인이 2초라면 2를 입력하세요.",
            "Enter the start of bar one, even if this part comes in later. For a two-second count-in, enter 2.",
          )}
        </p>
        {changes.map((item, i) => {
          const [bar, speed, meter] = item.split(":");
          function update(field: number, value: string) {
            const next = item.split(":");
            next[field] = value;
            setChanges(changes.map((v, j) => (j === i ? next.join(":") : v)));
            if (i === 0 && field === 1) enterTempo(Number(value));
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
        <div className="sf-confirm">
          <CheckboxInput
            label={t("원본도 프로젝트에 복사", "Copy sources into project")}
            value={embed}
            onChange={setEmbed}
          />
        </div>
      </details>
      {incompatibleSource && anchor && (
        <p role="alert">
          {incompatibleSource.name} ·{" "}
          {mics.includes(incompatibleSource.id) &&
          incompatibleSource.frames !== anchor.frames
            ? t(
                "같이 옮길 파일은 시작과 끝이 같아야 해요.",
                "Files moved together need the same start and end.",
              )
            : t(
                `${anchor.rate} Hz의 모노 또는 스테레오 WAV로 다시 내보내거나 제외하세요.`,
                `Use mono or stereo WAVs at ${anchor.rate} Hz, or exclude this file.`,
              )}
        </p>
      )}
      {connected && (
        <p className="sf-link-info">
          {t(
            "저장하면 연결된 AI가 트랙 이름, 분석 결과와 선택을 확인할 수 있어요. 음원은 이 Mac에 남아요.",
            "After saving, your connected assistant can read track names, measurements and decisions. Audio stays on this Mac.",
          )}
        </p>
      )}
      <div className="sf-actions sf-save">
        <span>
          {!mics.length
            ? t(
                "위에서 작업할 파일을 선택하세요.",
                "Select a performance above.",
              )
            : incompatibleSource
              ? t(
                  "파일 길이와 형식을 확인하세요.",
                  "Check the file lengths and formats.",
                )
              : needsConfirmation
                ? t(
                    "녹음과 시작점을 확인해 주세요.",
                    "Confirm the recordings and their start point.",
                  )
                : embed
                  ? t(
                      "원본을 복사해 함께 저장해요.",
                      "Originals will be copied into the project.",
                    )
                  : t(
                      "원본은 현재 위치에 그대로 둬요.",
                      "Originals stay in their current folder.",
                    )}
        </span>
        {btn(
          t("저장하고 전체 분석", "Save and analyze"),
          () =>
            create({
              instrument,
              roles,
              ...(style ? { style } : {}),
              confirmed,
              microphones: mics,
              reference: reference || null,
              embed,
            }),
          true,
          !mics.length || needsConfirmation || !!incompatibleSource || expired,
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
  draftControls: ReactNode;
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
  draftControls,
  rows,
  setRows,
  defaults,
  compare,
}: CompareProps) {
  const [typing, setTyping] = useState(false);
  const saved = Object.entries<Obj | null>(review?.saved ?? {});
  const done = saved.filter(([, r]) => r?.approved && !r.flag).length;
  const track = mainTrack({
    tracks: project.tracks,
    microphones: project.microphones,
  });
  const fields: [Exclude<keyof Section, "sample">, string][] = [
    ["first", t("첫 마디", "Start bar")],
    ["last", t("끝 마디", "End bar")],
    ["bar", t("대상 마디", "Target bar")],
    ["beat", t("박", "Beat")],
    ["ms", t("이동 (ms)", "Shift (ms)")],
  ];
  function issue(row: Section, i: number) {
    if (row.first > row.last || row.bar < row.first || row.bar > row.last)
      return t(
        "대상 마디가 구간 안에 있어야 해요.",
        "The target bar must fall within the range.",
      );
    if (i > 0 && rows[i - 1].last >= row.first)
      return t(
        "앞 구간이 끝난 다음 마디부터 지정하세요.",
        "Start after the previous range ends.",
      );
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
            const check = selectedCheck(review.quality, i, r?.approved);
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
                  {check && !r?.flag && (
                    <small data-issue>{checkLabel(check, t)}</small>
                  )}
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
      <div className="sf-title">
        <Heading level={4} accessibilityLevel={3}>
          {t("새 비교안", "New comparison")}
        </Heading>
        {typing ? <span>{t("입력 중", "Editing")}</span> : draftControls}
      </div>
      <p>
        {t(
          "구간마다 한 음을 골라 원본과 전체·절반 이동을 비교해요. 음수는 앞당기고 양수는 늦춰요.",
          "Compare the original, full and half shifts for one note per passage. Negative shifts move earlier, positive shifts later.",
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
          onInputCapture={() => setTyping(true)}
          onBlur={() => setTyping(false)}
          onKeyDownCapture={(e) => {
            if (e.key === "Enter" || e.key === "Escape") setTyping(false);
          }}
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
                    rows.map((r, n) =>
                      n === i ? adjustSection(r, k, value) : r,
                    ),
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
          {row.sample != null && track && (
            <p>
              {t(
                `감지한 음의 시작 ${(row.sample / track.rate).toFixed(3)}초 · 대상 마디나 박을 바꾸면 눈금을 사용해요.`,
                `Detected start at ${(row.sample / track.rate).toFixed(3)} s. Changing the target bar or beat switches to the grid.`,
              )}
            </p>
          )}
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
