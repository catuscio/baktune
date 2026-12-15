import { useState, type ComponentProps } from "react";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { NumberInput } from "@astryxdesign/core/NumberInput";
import { Selector } from "@astryxdesign/core/Selector";
import { sha256 } from "@noble/hashes/sha2.js";
import { Group, Status } from "./Workspace";
import { ListenButton } from "./ListenButton";
import { choiceLabel } from "./locale";
import StringsExport from "./StringsExport";
import "./forms.css";

type Obj = Record<string, any>;
type Move = { first: number; last: number; sample?: number; ms: number };
type Props = ComponentProps<typeof StringsExport> & { locale: string };
export default function StringsPanel(props: Props) {
  const { api, run, btn, t, pick, locale } = props;
  const [instrument, setInstrument] = useState("guitar");
  const [style, playAs] = useState("picked");
  const [bpm, tempo] = useState(120);
  const [division, divide] = useState("16");
  const [files, choose] = useState({
    target: "",
    reference: "",
    linked: [] as string[],
    backing: [] as string[],
  });
  const [confirmed, confirm] = useState(false);
  const [first, begin] = useState(1);
  const [last, end] = useState(1);
  const [ms, move] = useState(-10);
  const [notes, measure] = useState<Obj[]>();
  const [sample, select] = useState<number>();
  const [rows, queue] = useState<Move[]>([]);
  const [view, review] = useState<Obj>();
  const [legacy, external] = useState(false);
  const [recent, history] = useState<Obj[]>();
  const [output, showOutput] = useState("");
  const [url, listen] = useState("");
  const [error, fail] = useState("");
  const [saving, save] = useState(false);
  const settings = {
    instrument,
    style,
    bpm,
    division: +division,
    ...files,
    confirmed,
    locale,
  };
  function reset() {
    measure(undefined);
    select(undefined);
    queue([]);
  }
  function range(a: number, b: number) {
    begin(a);
    end(b);
    measure(undefined);
    select(undefined);
  }
  function file(key: keyof typeof files) {
    return run(t("파일 선택", "Choose a WAV"), async () => {
      const path = await pick("wav");
      if (!path) return;
      if (
        [
          files.target,
          files.reference,
          ...files.linked,
          ...files.backing,
        ].includes(path)
      )
        throw Error(
          t("이미 선택한 파일이에요.", "This file is already selected."),
        );
      const item = files[key];
      choose({ ...files, [key]: Array.isArray(item) ? [...item, path] : path });
      reset();
      confirm(false);
    });
  }
  function newView(r: Obj) {
    review(r);
    showOutput("");
    history(undefined);
    fail("");
  }
  function open(r: Obj, i = 1) {
    let state = r;
    const id = { review: r.review };
    window.songHost = {
      player: { ...r.player, locale },
      timing: r.timing,
      digest: sha256,
      read: (n: number) => state.saved[n],
      label: (n: number, k: string) => choiceLabel(state.labels[n][k]),
      data: (section: number) => api("take_data", { ...id, section }),
      save: async (section: number, row: Obj) => {
        save(true);
        fail("");
        try {
          state = await api("take_save", {
            ...id,
            section,
            row,
            revision: state.revision,
          });
          newView(state);
        } catch (e) {
          fail(String(e));
          throw e;
        } finally {
          save(false);
        }
      },
    };
    listen("/demo/" + r.player.instrument + "-" + locale + ".html?" + i);
  }
  if (url)
    return (
      <div className="player live">
        <header>
          {btn(
            t("‹ 작업으로", "‹ Session"),
            () => {
              listen("");
              delete window.songHost;
            },
            false,
            saving,
          )}
          <span role="status">
            {error ||
              (saving
                ? t("저장 중", "Saving")
                : view?.complete
                  ? t("선택 완료", "Complete")
                  : t("선택 자동 저장", "Autosave"))}
          </span>
        </header>
        <iframe title={view?.player.song} src={url} />
      </div>
    );
  if (legacy)
    return (
      <>
        {btn(t("‹ 새 비교", "‹ New comparison"), () => external(false))}
        <StringsExport {...props} />
      </>
    );
  if (view)
    return (
      <div className="take-view">
        <Group
          title={view.player.song}
          action={
            <Status
              done={view.complete}
              label={
                view.complete
                  ? t("선택 완료", "Complete")
                  : t("비교 중", "In review")
              }
            />
          }
        >
          {view.player.ranges.map((bars: string, i: number) => {
            const row = view.saved[i + 1];
            return (
              <div className="setting" key={i}>
                <b>
                  {bars}
                  {t("마디", " bars")}
                </b>
                <span>
                  {row?.flag
                    ? t("다시 듣기", "Revisit")
                    : row?.approved
                      ? row.approved +
                        " · " +
                        choiceLabel(view.labels[i + 1][row.approved])
                      : t("선택 전", "Pending")}
                </span>
                <ListenButton
                  label={t("비교 듣기", "Listen to comparison")}
                  open={() => open(view, i + 1)}
                />
              </div>
            );
          })}
          <div className="setting">
            <div>
              <b>{t("출력할 연주", "Export tracks")}</b>
              {view.tracks.map((p: string) => (
                <p key={p}>{p}</p>
              ))}
              {view.backing.length > 0 && (
                <details>
                  <summary>{t("청취용 반주", "Listening only")}</summary>
                  {view.backing.map((p: string) => (
                    <p key={p}>{p}</p>
                  ))}
                </details>
              )}
            </div>
            {btn(
              t("WAV 내보내기", "Export WAVs"),
              () =>
                run(
                  t("출력 및 검증 중", "Exporting and verifying"),
                  async () => {
                    const output = await pick("folder");
                    if (!output) return;
                    const result = await api("take_export", {
                      review: view.review,
                      revision: view.revision,
                      tracks: view.tracks,
                      confirmed: true,
                      output,
                    });
                    showOutput(result.folder);
                  },
                ),
              true,
              !view.complete,
            )}
          </div>
          {output && (
            <div className="setting">
              <div role="status">
                <b>{t("검증 완료", "Verified")}</b>
                <p>{output}</p>
              </div>
              {btn(t("폴더 열기", "Show folder"), () =>
                window.__TAURI__.core.invoke("reveal", { folder: output }),
              )}
            </div>
          )}
        </Group>
        {btn(t("다른 비교 만들기", "New comparison"), () => {
          review(undefined);
          queue([]);
        })}
      </div>
    );
  const guitar = instrument === "guitar";
  const selected = notes?.find((n) => n.sample === sample);
  const row = { first, last, ms, sample };
  const valid =
    !!files.target &&
    (!files.linked.length || confirmed) &&
    first <= last &&
    first > (rows.at(-1)?.last ?? 0) &&
    bpm >= 30 &&
    bpm <= 300;
  function prepare() {
    return run(t("비교본 만드는 중", "Preparing comparison"), async () => {
      const v = await api("take_prepare", {
        ...settings,
        sections: [...rows, row],
      });
      newView(v);
      open(v);
    });
  }
  const partNames = {
    target: t("편집할 WAV", "Performance WAV"),
    reference: t("기준 트랙", "Timing reference"),
    linked: t("같은 연주 · DI / 앰프", "Same take · DI / amp"),
    backing: t("청취용 반주", "Backing only"),
  };
  const picker = (key: keyof typeof files) => {
    const entry = files[key];
    return (
      <div key={key} className="setting">
        <div>
          <b>{partNames[key]}</b>
          {(Array.isArray(entry) ? entry : [entry]).filter(Boolean).map((p) => (
            <div className="cluster" key={p}>
              <span title={p}>{p.split(/[\\/]/).pop()}</span>
              {btn(t("제외", "Remove"), () => {
                choose({
                  ...files,
                  [key]: Array.isArray(entry)
                    ? entry.filter((x) => x !== p)
                    : "",
                });
                reset();
                confirm(false);
              })}
            </div>
          ))}
        </div>
        {btn(
          key === "target"
            ? t("연주 선택", "Choose performance")
            : t("WAV 추가", "Add WAV"),
          () => file(key),
          key === "target" && !entry,
        )}
      </div>
    );
  };
  return (
    <div className="take-view session-form">
      <div className="cluster">
        {btn(t("이전 비교 열기", "Open previous"), () =>
          run(t("목록 확인", "Checking sessions"), async () =>
            history((await api("take_list", {})).items),
          ),
        )}
        {btn(t("외부 승인본 출력", "Export external review"), () =>
          external(true),
        )}
      </div>
      {recent && (
        <Group
          title={t("이전 비교", "Previous comparisons")}
          action={btn(t("닫기", "Close"), () => history(undefined))}
        >
          {!recent.length && (
            <p>{t("아직 비교본이 없어요.", "No comparisons yet.")}</p>
          )}
          {recent.map((r) => (
            <div key={r.review} className="setting">
              <div>
                <b>{r.name}</b>
                <p>
                  {r.instrument} ·{" "}
                  {r.ranges.map((v: number[]) => v.join("–")).join(", ")}
                </p>
              </div>
              {btn(t("열기", "Open"), () =>
                run(t("여는 중", "Opening"), async () =>
                  newView(await api("take_open", { review: r.review })),
                ),
              )}
            </div>
          ))}
        </Group>
      )}
      <Group title={t("연주 선택", "Performance")}>
        <div className="timing-row">
          <Selector
            label={t("악기", "Instrument")}
            value={instrument}
            options={[
              { value: "guitar", label: t("기타", "Guitar") },
              { value: "bass", label: t("베이스", "Bass") },
            ]}
            width="100%"
            onChange={(v) => {
              setInstrument(v);
              playAs(v === "guitar" ? "picked" : "finger");
              reset();
            }}
          />
          <Selector
            label={t("주법", "Technique")}
            width="100%"
            value={style}
            options={(guitar
              ? [
                  ["picked", "피킹"],
                  ["strum", "스트로크"],
                  ["arpeggio", "아르페지오"],
                  ["legato", "레가토"],
                  ["slide", "슬라이드"],
                ]
              : [
                  ["finger", "핑거"],
                  ["picked", "피킹"],
                  ["slap", "슬랩"],
                  ["slide", "슬라이드"],
                ]
            ).map(([value, name]) => ({ value, label: t(name, value) }))}
            onChange={(v) => {
              playAs(v);
              reset();
            }}
          />
          <NumberInput
            label="BPM"
            width="100%"
            min={30}
            max={300}
            value={bpm}
            onChange={(v) => {
              tempo(v);
              reset();
            }}
            isWheelEnabled={false}
          />
          <Selector
            label={t("박자 눈금", "Grid")}
            value={division}
            options={["4", "8", "12", "16", "24", "32", "48", "64"].map(
              (value) => ({ value, label: "1/" + value }),
            )}
            onChange={(v) => {
              divide(v);
              reset();
            }}
            width="100%"
          />
        </div>
        {picker("target")}
        {picker("reference")}
        <details>
          <summary>
            {t("DI·앰프 연결 또는 반주 추가", "Link DI and amp or add backing")}
          </summary>
          {picker("linked")}
          {files.linked.length > 0 && (
            <CheckboxInput
              label={t(
                "같은 연주를 동시에 녹음한 파일만 연결했어요.",
                "Only simultaneous recordings of the same take are linked.",
              )}
              value={confirmed}
              onChange={confirm}
            />
          )}
          {picker("backing")}
        </details>
      </Group>
      {files.target && (
        <Group
          title={t("구간 비교", "Compare a passage")}
          description={t(
            "첫 마디가 파일 시작인 4/4 녹음 · 한 구간은 최대 20초",
            "Fixed 4/4 from file start · up to 20 seconds per passage",
          )}
        >
          {rows.map((r, i) => (
            <div className="setting" key={i}>
              <b>
                {r.first}–{r.last} · {r.ms} ms
              </b>
              {btn(t("삭제", "Remove"), () =>
                queue(rows.filter((_, j) => i !== j)),
              )}
            </div>
          ))}
          <div className="timing-row">
            <NumberInput
              label={t("첫 마디", "First bar")}
              min={1}
              isIntegerOnly
              value={first}
              onChange={(v) => range(v, Math.max(v, last))}
              isWheelEnabled={false}
              width="100%"
            />
            <NumberInput
              label={t("끝 마디", "Last bar")}
              min={first}
              isIntegerOnly
              value={last}
              onChange={(v) => range(first, v)}
              isWheelEnabled={false}
              width="100%"
            />
            {btn(
              t("음 분석", "Analyze notes"),
              () =>
                run(t("분석 중", "Analyzing"), async () =>
                  measure(
                    (await api("take_analyze", { ...settings, first, last }))
                      .notes,
                  ),
                ),
              false,
              !valid,
            )}
          </div>
          {notes && (
            <div className="take-note-list">
              {!notes.length && (
                <p>
                  {t(
                    "뚜렷한 발음을 찾지 못했어요.",
                    "No clear attacks detected.",
                  )}
                </p>
              )}
              {notes.map((n, i) => (
                <div className="setting" key={n.sample}>
                  <b>
                    #{i + 1} · {n.seconds} s
                  </b>
                  <span>
                    {n.delta == null
                      ? t("눈금", "Grid")
                      : t("기준", "Reference")}{" "}
                    {(n.delta ?? n.grid) > 0 ? "+" : ""}
                    {n.delta ?? n.grid} ms
                  </span>
                  {btn(
                    t("이 음 선택", "Select note"),
                    () => {
                      select(n.sample);
                      move(-(n.delta ?? n.grid));
                    },
                    sample === n.sample,
                  )}
                </div>
              ))}
            </div>
          )}
          <div className="setting">
            <div>
              <b>
                {selected
                  ? t("선택한 음", "Selected note") +
                    " · " +
                    selected.seconds +
                    " s"
                  : t("프레이즈 전체", "Whole phrase")}
              </b>
              <p>
                {selected
                  ? t(
                      "음수는 앞으로, 양수는 뒤로 이동해요.",
                      "Negative moves earlier, positive later.",
                    )
                  : t(
                      "양 끝에 무음이 필요해요. 연속 연주는 음 분석에서 개별 음을 고르세요.",
                      "Leave quiet ends. For continuous playing, analyze and select a note.",
                    )}
              </p>
              {selected &&
                btn(t("전체로 변경", "Use whole phrase"), () =>
                  select(undefined),
                )}
            </div>
            <NumberInput
              label={t("이동 (ms)", "Move (ms)")}
              value={ms}
              onChange={move}
              isWheelEnabled={false}
              width="130px"
            />
          </div>
          <div className="cluster">
            {btn(
              t("다음 구간 추가", "Add next passage"),
              () => {
                queue([...rows, row]);
                range(last + 1, last + 1);
              },
              false,
              !valid || !ms || rows.length >= 99,
            )}
            {btn(
              t("비교본 만들기", "Prepare comparison"),
              prepare,
              true,
              !valid || !ms,
            )}
          </div>
        </Group>
      )}
    </div>
  );
}
