import { language, locale as uiLocale, choiceLabel } from "./locale";
import { ListenButton } from "./ListenButton";
import { referenceRoles } from "./sessionTypes";
import {
  useEffect,
  useEffectEvent,
  useState,
  useRef,
  lazy,
  Suspense,
} from "react";
import { Button } from "@astryxdesign/core/Button";
import { sha256 } from "@noble/hashes/sha2.js";
const Drawer = lazy(() =>
  import("@astryxdesign/core/Drawer").then((m) => ({ default: m.Drawer })),
);
const AlertDialog = lazy(() =>
  import("@astryxdesign/core/AlertDialog").then((m) => ({
    default: m.AlertDialog,
  })),
);
const StringsPanel = lazy(() => import("./StringsPanel"));
import { ProgressBar } from "@astryxdesign/core/ProgressBar";
import { Banner } from "@astryxdesign/core/Banner";
import { Group, Status, Completion } from "./Workspace";
const ProjectNav = lazy(() => import("./ProjectNav"));
const ImportTracks = lazy(() =>
  import("./SessionForms").then((m) => ({ default: m.ImportTracks })),
);
const ComparePanel = lazy(() =>
  import("./SessionForms").then((m) => ({ default: m.ComparePanel })),
);
const RelinkTracks = lazy(() =>
  import("./SessionForms").then((m) => ({ default: m.RelinkTracks })),
);
import {
  FolderOpen,
  AudioLines,
  ChartNoAxesColumn,
  HardDrive,
  MessagesSquare,
  Download,
  Folder,
  CheckCircle2,
} from "lucide-react";
import "./songs.css";

type Obj = Record<string, any>;
import type { Track, Section } from "./sessionTypes";
type Translation = (ko: string, en: string) => string;
type Props = {
  active: boolean;
  show: (v: boolean) => void;
  locale: string;
  t: Translation;
};
declare global {
  interface Window {
    acceptFolder?: (folder: string) => void;
    songHost?: Obj;
  }
}
const invoke = window.__TAURI__.core.invoke;
const pick = (kind: string) => invoke<string | null>("pick", { kind });
const api = async (action: string, args: Obj = {}) => {
  const result = await invoke<Obj>("engine", {
    request: { locale: uiLocale, ...args, action },
  });
  if (result.error) throw Error(result.error);
  return result;
};
const units = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 });
const size = (n: number) =>
  units.format(n < 1048576 ? n / 1024 : n / 1048576) +
  (n < 1048576 ? " KiB" : " MiB");
const roles: Record<string, string> = {
  kick: "킥",
  snare: "스네어",
  bottom: "스네어 하단",
  hat: "하이햇",
  tom: "탐",
  oh: "오버헤드",
  room: "룸",
  drum: "그 외 드럼 마이크",
  guitar: "기타",
  backing: "그 외 반주",
  bass: "베이스",
  rhythm: "리듬 기타",
  lead: "리드 기타",
  vocal: "보컬",
  other: "미지정",
  skip: "제외",
};
const defaults = { first: 1, last: 2, bar: 1, beat: 4, ms: -20 };
const key = "bak.recent.v1";
type SongNote = {
  id: string;
  text: string;
  status: "confirmed" | "hypothesis";
  first?: number;
  last?: number;
};
type Recent = { name: string; path: string; pending?: number };
function recent(): Recent[] {
  try {
    return JSON.parse(localStorage.getItem(key) || "[]");
  } catch {
    return [];
  }
}
function uid() {
  return Array.from(crypto.getRandomValues(new Uint32Array(4))).join("_");
}
export function Songs({
  active,
  show,
  locale,
  t,
  initialFolder,
}: Props & { initialFolder: string | null }) {
  const [archive, setArchive] = useState<Obj>();
  const [strings, setStrings] = useState(false);
  const [items, remember] = useState(recent);
  const [folder, setFolder] = useState("");
  const [tracks, setTracks] = useState<Track[]>([]);
  const [mics, setMics] = useState<string[]>([]);
  const [changes, setChanges] = useState<string[]>([]);
  const [downbeat, setDownbeat] = useState(0);
  const [bpm, setBpm] = useState(120);
  const [ref, setRef] = useState("");
  const [embed, setEmbed] = useState(false);
  const [project, setProject] = useState<Obj>();
  const [review, setReview] = useState<Obj>();
  const [analysis, setAnalysis] = useState<Obj>();
  const [storage, setStorage] = useState<Obj>();
  const [rows, setRows] = useState<Section[]>([defaults]);
  const [listening, listen] = useState("");
  const [busy, progress] = useState("");
  const [error, fail] = useState("");
  const [notice, note] = useState("");
  const [chart, setChart] = useState("");
  const [cleaning, confirmClean] = useState(false);
  const [confirmed, acknowledge] = useState(false);
  const [inspecting, inspect] = useState(false);
  const [shared, share] = useState("");
  const [songNotes, setSongNotes] = useState<SongNote[]>([]);
  const [tab, select] = useState("compare");
  const job = useRef("");
  const lock = useRef(false);
  const path = project?.project;
  function saveList(p: Obj, r?: Obj) {
    const entry = {
      name: p.name,
      path: p.project,
      pending: r
        ? Object.values<Obj | null>(r.saved).filter(
            (x) => !x?.approved || x.flag,
          ).length
        : undefined,
    };
    const list = [
      entry,
      ...recent().filter((e) => e.path !== entry.path),
    ].slice(0, 12);
    localStorage.setItem(key, JSON.stringify(list));
    remember(list);
  }
  function clear() {
    setArchive(undefined);
    setChanges([]);
    setDownbeat(0);
    inspect(false);
    setFolder("");
    setTracks([]);
    setMics([]);
    setRef("");
    setEmbed(false);
    setAnalysis(undefined);
    setReview(undefined);
    setProject(undefined);
    setStorage(undefined);
    setChart("");
    setRows([defaults]);
    share("");
    setSongNotes([]);
    acknowledge(false);
    note("");
    fail("");
    select("compare");
  }
  async function run(
    message: string,
    fn: (job: string) => Promise<void>,
    cancel = false,
  ) {
    if (lock.current) return;
    lock.current = true;
    job.current = cancel ? uid() : "";
    progress(message);
    fail("");
    note("");
    try {
      await fn(job.current);
    } catch (e) {
      fail(
        String(e) === "INSTALL"
          ? t(
              "BakTune에서 설치를 마친 뒤 다시 시도하세요.",
              "Run BakTune first, then retry.",
            )
          : String(e).replace(/^Error: /, ""),
      );
    } finally {
      lock.current = false;
      job.current = "";
      progress("");
    }
  }
  async function load(p: Obj) {
    setProject(p);
    show(true);
    const r =
      p.current && p.ready
        ? await api("song_open", { project: p.project })
        : undefined;
    setReview(r);
    select(r ? "compare" : "ai");
    saveList(p, r);
  }
  async function browse(chosen?: string) {
    const source = chosen || (await pick("folder"));
    if (!source) return;
    await run(t("파일 확인 중", "Checking files"), async () => {
      if (source.endsWith(".baktune")) {
        const result = await api("open", { project: source });
        clear();
        await load(result);
      } else {
        const scan = await api("scan", { folder: source });
        if (!scan.tracks.length)
          throw Error(
            t(
              "WAV가 있는 폴더를 선택하세요.",
              "Choose a folder with WAV files.",
            ),
          );
        clear();
        setFolder(source);
        setTracks(scan.tracks);
        show(true);
        if (source === initialFolder) await invoke("player_ready");
      }
    });
  }
  const acceptFolder = useEffectEvent((p: string) => {
    if (!active && !busy) void browse(p);
  });
  useEffect(() => {
    if (initialFolder) acceptFolder(initialFolder);
    window.acceptFolder = (p) => acceptFolder(p);
    return () => {
      delete window.acceptFolder;
    };
  }, [initialFolder]);
  async function restoreArchive() {
    const group = await pick("json");
    if (!group) return;
    setArchive(undefined);
    const config = {
      group,
      folder,
      seconds: downbeat,
      changes: changes.length ? changes : ["1:" + bpm + ":4/4"],
    };
    await run(
      t("편집 기록과 원본 대조 중", "Checking the archive against originals"),
      async () => {
        const report = await api("archive_inspect", config);
        setArchive({ report, config });
      },
    );
  }
  async function importArchive() {
    if (!archive) return;
    let destination = await pick("save");
    if (!destination) return;
    if (!destination.endsWith(".baktune")) destination += ".baktune";
    await run(
      t("새 비교본 만드는 중", "Importing into a new session"),
      async () => {
        const result = await api("archive_create", {
          ...archive.config,
          fingerprint: archive.report.fingerprint,
          destination,
        });
        const p = await api("open", { project: result.project });
        clear();
        await load(p);
      },
    );
  }
  async function create() {
    let dest = await pick("save");
    if (!dest) return;
    if (!dest.endsWith(".baktune")) dest += ".baktune";
    await run(
      t("원본 확인 중", "Checking sources"),
      async (job) => {
        const p = await api("create", {
          folder,
          project: dest,
          job,
          bpm,
          roles: Object.fromEntries(tracks.map((x) => [x.id, x.role])),
          reference: ref || null,
          microphones: mics,
          embed,
          ...(changes.length ? { tempoChanges: changes } : {}),
          ...(downbeat
            ? {
                downbeatFrame: Math.round(
                  downbeat * (tracks.find((x) => x.id === mics[0])?.rate || 0),
                ),
              }
            : {}),
        });
        await load(p);
      },
      true,
    );
  }
  async function openTake(r: Obj, n = 1) {
    let current = r;
    const opts = { project: path, review: r.review, release: r.release };
    window.songHost = {
      player: { ...r.player, locale },
      timing: { rows: [], cuts: [], demo: [], ...r.timing },
      digest: sha256,
      read: (i: number) => current.saved?.[i] || null,
      label: (i: number, k: string) =>
        choiceLabel(current.labels?.[i]?.[k] || k),
      data: async (section: number) => {
        try {
          return await api("song_data", { ...opts, section });
        } catch (e) {
          fail(String(e));
          throw e;
        }
      },
      save: async (section: number, row: Obj) => {
        progress(t("저장 중", "Saving"));
        fail("");
        try {
          current = await api("song_save", {
            ...opts,
            section,
            row,
            revision: current.revision,
          });
          setReview(current);
          saveList(project!, current);
        } catch (e) {
          fail(String(e));
          throw e;
        } finally {
          progress("");
        }
      },
    };
    listen("/demo/live-" + locale + ".html?" + n);
  }
  const compare = () =>
    run(
      t("비교본 만드는 중", "Preparing comparison"),
      async (job) => {
        const r = await api("song_prepare", {
          project: path,
          revision: project!.revision,
          sections: rows,
          locale,
          job,
          token: shared,
        });
        const p = {
          ...project!,
          revision: r.projectRevision,
          versions: r.versions,
          current: r.review,
        };
        setProject(p);
        setReview(r);
        saveList(p, r);
        select("compare");
        await openTake(r);
      },
      true,
    );
  const analyze = () =>
    run(
      t("타격 분석 중", "Analyzing hits"),
      async (job) => {
        const data = await api("analyze", {
          project: path,
          job,
          token: shared,
        });
        setAnalysis(data);
        select("analysis");
      },
      true,
    );
  const deliver = (choose: boolean) =>
    run(
      t("출력 및 검증 중", "Exporting and verifying"),
      async (job) => {
        const output = choose ? await pick("folder") : undefined;
        if (choose && !output) return;
        const result = await api("song_export", {
          project: path,
          review: review!.review,
          revision: review!.revision,
          output,
          job,
          token: shared,
        });
        setReview({ ...review, delivery: result });
      },
      true,
    );
  const stored = (action = "storage", args: Obj = {}) =>
    run(t("용량 확인 중", "Checking storage"), async () => {
      inspect(true);
      if (action !== "storage") await api(action, { ...args, project: path });
      setStorage(await api("storage", { project: path }));
    });
  async function connect() {
    const token = uid();
    const snapshot = await api("share", {
      summary: {
        id: project!.id,
        token,
        name: project!.name,
        bpm: project!.bpm,
        rate: project!.tracks[0]?.rate,
        frames: project!.tracks[0]?.frames,
        locale,
        language,
        tempoChanges: project!.tempoChanges,
        downbeatFrame: project!.downbeatFrame,
        revision: project!.revision,
        reference: project!.tracks.find(
          (x: Track) => x.id === project!.reference,
        )?.name,
        tracks: project!.tracks.map((x: Track) => ({
          name: x.name,
          role: x.role,
        })),
        analysis: analysis?.candidates?.slice(0, 32),
        choices: Object.entries<Obj | null>(review?.saved ?? {}).map(
          ([section, x]) => ({
            section,
            selected: x?.approved,
            revisit: x?.flag,
          }),
        ),
        complete: review?.complete ?? false,
      },
    });
    share(token);
    setSongNotes(snapshot.song_notes || []);
    acknowledge(false);
    note(
      t(
        "AI에게 이 곡의 타이밍을 봐 달라고 요청하세요.",
        "Ask your assistant to review this song’s timing.",
      ),
    );
  }
  const decideNote = (item: SongNote, decision: "confirm" | "forget") =>
    run(t("메모 저장 중", "Saving song notes"), async () => {
      const result = await api("song_note", {
        token: shared,
        note_id: item.id,
        status: item.status,
        decision,
      });
      setSongNotes(result.song_notes);
      note(
        decision === "confirm"
          ? t("곡 메모를 확인했어요.", "Song note confirmed.")
          : t("이 곡에서 메모를 지웠어요.", "Song note removed."),
      );
    });
  const btn = (
    text: string,
    fn: () => unknown,
    primary = false,
    disabled = false,
  ) => (
    <Button
      label={text}
      variant={primary ? "primary" : "secondary"}
      isDisabled={!!busy || disabled}
      clickAction={() => {
        void fn();
      }}
    />
  );
  const msg = (
    <>
      {busy && (
        <div className="line" role="status">
          <div className="work-progress">
            <ProgressBar label={busy} isIndeterminate />
          </div>
          {job.current && (
            <Button
              label={t("취소", "Cancel")}
              clickAction={() => {
                void api("cancel", { job: job.current }).catch((e) =>
                  fail(String(e)),
                );
              }}
            />
          )}
        </div>
      )}
      {error && (
        <div role="alert">
          <Banner status="error" title={error} />
        </div>
      )}
      {notice && (
        <div role="status">
          <Banner status="info" title={notice} />
        </div>
      )}
    </>
  );
  if (listening)
    return (
      <div className="player live">
        <header>
          {btn(t("‹ 작업으로", "‹ Session"), () => {
            listen("");
            delete window.songHost;
          })}
          {msg}
          <span>
            {review?.complete
              ? t("선택 완료", "Complete")
              : t("선택 자동 저장", "Autosave")}
          </span>
        </header>
        <iframe src={listening} title={project?.name} />
      </div>
    );
  if (strings)
    return (
      <div className="workspace">
        <div className="session-head">
          {btn(t("‹ 곡 목록", "‹ Sessions"), () => {
            setStrings(false);
            if (!folder) {
              clear();
              show(false);
            }
          })}
          <div className="session-name">
            <h1>{t("기타·베이스", "Guitar and bass")}</h1>
          </div>
          <Status
            flag
            label={t(
              "자동 감지한 음은 직접 확인하세요",
              "Check detected notes by ear",
            )}
          />
        </div>
        {msg}
        <Suspense
          fallback={
            <ProgressBar label={t("화면 준비 중", "Loading")} isIndeterminate />
          }
        >
          <div inert={!!busy}>
            <StringsPanel {...{ t, run, api, pick, btn, locale }} />
          </div>
        </Suspense>
      </div>
    );
  if (!active)
    return (
      <div className="workspace">
        <div className="library-title">
          <div>
            <h1>{t("내 작업", "My sessions")}</h1>
            <p>
              {t(
                "WAV 폴더나 .baktune 작업을 여기에 끌어 놓으세요.",
                "Drop a WAV folder or a .baktune session here.",
              )}
            </p>
          </div>
          <div className="cluster">
            {btn(t("기타·베이스", "Guitar / bass"), () => {
              clear();
              setStrings(true);
              show(true);
            })}
            <Button
              label={t("녹음 또는 작업 열기", "Open recording or project")}
              variant="primary"
              icon={<FolderOpen />}
              size="lg"
              isDisabled={!!busy}
              clickAction={() => {
                void browse();
              }}
            />
          </div>
        </div>
        {msg}
        {items.length > 0 && (
          <div className="session-list">
            {items.map((e) => (
              <div className="recent" key={e.path}>
                <AudioLines aria-hidden size={20} />
                <b title={e.path}>{e.name}</b>
                <Status
                  done={e.pending === 0}
                  label={
                    e.pending == null
                      ? t("새 작업", "New")
                      : e.pending
                        ? t(
                            "미선택 " + e.pending + "개",
                            e.pending + " pending",
                          )
                        : t("선택 완료", "Complete")
                  }
                />
                {btn(t("열기", "Open"), () => browse(e.path))}
              </div>
            ))}
          </div>
        )}
      </div>
    );
  const navigate = (next: string) => {
    if (busy || next === tab) return;
    if (next === "storage") {
      void stored();
      return;
    }
    note("");
    fail("");
    select(next);
    if (next === "analysis" && !analysis) void analyze();
  };
  const selected = project?.tracks.find(
    (x: Track) => x.id === project.reference,
  );
  const pending = review?.pending?.length ?? 0;
  const total = review?.player.ranges.length ?? 0;
  return (
    <div className="workspace">
      <div className="session-head">
        {btn(t("‹ 곡 목록", "‹ Sessions"), () => {
          clear();
          show(false);
        })}
        <div className="session-name">
          <h1>
            {project?.name ||
              folder.split(/[\\/]/).pop() ||
              t("녹음 불러오기", "Import tracks")}
          </h1>
          <p>
            {project
              ? [
                  project.bpm + " BPM",
                  project.tempoChanges?.length
                    ? project.tempoChanges
                        .map((x: string) => x.split(":")[2])
                        .join(" → ")
                    : "4/4",
                  project.microphones.length + t("개 마이크", " mics"),
                  t("기준 ", "Reference ") +
                    (selected?.name || t("박자 눈금", "Grid")),
                ].join(" · ")
              : t(
                  `WAV ${tracks.length}개 · 대화창에서 AI에게 분석을 요청하세요.`,
                  `${tracks.length} WAVs · Ask your assistant to analyze them in chat.`,
                )}
          </p>
        </div>
        {total > 0 && <Completion {...{ pending, total, t }} />}
      </div>
      {project?.ready && (
        <Suspense
          fallback={
            <ProgressBar
              label={t("작업 메뉴 준비 중", "Loading session tools")}
              isIndeterminate
            />
          }
        >
          <ProjectNav tab={tab} t={t} change={navigate} blocked={!!busy} />
        </Suspense>
      )}
      {!inspecting && msg}
      <Suspense
        fallback={
          <ProgressBar label={t("화면 준비 중", "Loading")} isIndeterminate />
        }
      >
        <div
          id="session-panel"
          role={project?.ready ? "tabpanel" : undefined}
          aria-labelledby={project?.ready ? "tab-" + tab : undefined}
          inert={!!busy && !inspecting}
        >
          {!project ? (
            <>
              <Group
                icon={MessagesSquare}
                title={t("이제 AI와 작업하세요", "Continue in your chat")}
              >
                <p className="group-caption">
                  {t(
                    "“박튠으로 이 곡의 드럼과 기타가 잘 맞는지 확인하고, 비교할 구간을 추천해 줘.”",
                    "“Use BakTune to check the drums against the guitars and suggest passages to compare.”",
                  )}
                </p>
                <details className="track-summary">
                  <summary>{t("녹음 목록", "Recordings")}</summary>
                  {tracks.map((track) => (
                    <div key={track.id} className="recent">
                      <b>{track.name}</b>
                      <Status
                        flag={!!track.error}
                        label={
                          track.error
                            ? t("다시 내보내기", "Re-export")
                            : t(roles[track.role], track.role)
                        }
                      />
                    </div>
                  ))}
                </details>
              </Group>
              <details className="manual">
                <summary>{t("직접 설정하기", "Manual setup")}</summary>
                <div className="cluster">
                  {btn(t("기타·베이스", "Guitar / bass"), () =>
                    setStrings(true),
                  )}
                  {btn(t("기존 작업 열기", "Open a session"), () => browse())}
                </div>
                <details className="archive-import">
                  <summary>
                    {t("예전 드럼 편집 가져오기", "Import archived drum edits")}
                  </summary>
                  <p>
                    {t(
                      "아래에서 원래 템포와 첫 박을 맞춘 뒤 이전 출력의 group.json을 고르세요. 마이크 순서는 기록에서 가져와요.",
                      "Set the original tempo and downbeat below, then choose the previous group.json. Mic order comes from the archive.",
                    )}
                  </p>
                  {btn(t("편집 기록 확인", "Check archive"), restoreArchive)}
                  {archive && (
                    <div className="setting">
                      <div>
                        <b>
                          {archive.report.ranges.length}{" "}
                          {t(
                            "구간 · 승인 없이 새로 열기",
                            "passages · starts without approvals",
                          )}
                        </b>
                        <p>{archive.report.order.join(" · ")}</p>
                        <p>
                          {archive.config.changes.join(" · ")} ·{" "}
                          {archive.config.seconds} {t("초", "s")} ·{" "}
                          {t("최대 차이", "Max difference")}{" "}
                          {archive.report.peak_difference_lsb} LSB
                        </p>
                      </div>
                      {btn(
                        t("새 프로젝트로 저장", "Save as new project"),
                        importArchive,
                        true,
                      )}
                    </div>
                  )}
                </details>
                <ImportTracks
                  {...{
                    t,
                    bpm,
                    setBpm: (v: number) => {
                      setArchive(undefined);
                      setBpm(v);
                    },
                    changes,
                    setChanges: (v: string[]) => {
                      setArchive(undefined);
                      setChanges(v);
                    },
                    downbeat,
                    setDownbeat: (v: number) => {
                      setArchive(undefined);
                      setDownbeat(v);
                    },
                    reference: ref,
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
                  }}
                />
              </details>
            </>
          ) : !project.ready ? (
            <RelinkTracks {...{ t, project, btn, run, pick, load, api }} />
          ) : (
            <>
              {tab === "compare" && (
                <ComparePanel
                  {...{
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
                  }}
                />
              )}
              {tab === "analysis" &&
                (!analysis ? (
                  !busy && btn(t("다시 확인", "Recheck"), analyze)
                ) : (
                  <Group
                    title={t("타이밍 후보", "Timing candidates")}
                    icon={ChartNoAxesColumn}
                    action={
                      <div className="cluster">
                        {analysis.cached && (
                          <Status label={t("저장한 분석", "Cached")} />
                        )}
                        {btn(t("다시 확인", "Recheck"), analyze)}
                      </div>
                    }
                    description={t(
                      "눈금에서 멀리 떨어진 타격부터 보여줘요. 박자보다 빠르면 왼쪽, 늦으면 오른쪽에 표시돼요.",
                      "Largest grid differences first. Early hits sit to the left, late hits to the right.",
                    )}
                  >
                    {!analysis.candidates.length && (
                      <p>
                        {t(
                          "감지된 타격이 없어요. 선택한 트랙과 역할을 확인하세요.",
                          "No hits detected. Check the selected tracks and roles.",
                        )}
                      </p>
                    )}
                    {analysis.candidates.map((c: Obj, i: number) => {
                      const role = c.source.replace(/\d+$/, "");
                      const matched =
                        selected &&
                        referenceRoles.includes(selected.role) &&
                        c[selected.role] !== "" &&
                        c[selected.role] != null;
                      const delta = matched ? Number(c[selected.role]) : c.ms;
                      return (
                        <div className="hit-row" key={i}>
                          <b>
                            {t(
                              c.bar + "마디 " + c.beat + "박",
                              "Bar " + c.bar + " · " + c.beat,
                            )}{" "}
                            {c.sub === "1" ? "" : c.sub}
                          </b>
                          <span title={analysis.sources?.[c.source]}>
                            {t(roles[role] ?? role, role)}{" "}
                            {c.source.replace(role, "")}
                          </span>
                          <div className="deviation" aria-hidden>
                            <i
                              style={{
                                left:
                                  Math.max(2, Math.min(98, 50 + c.ms)) + "%",
                              }}
                            />
                          </div>
                          <strong>
                            {c.ms > 0 ? "+" : ""}
                            {c.ms} ms
                          </strong>
                          <div className="hit-meta">
                            {selected && !matched && (
                              <small>
                                {t(
                                  "기준음 없음 · 눈금 사용",
                                  "No reference hit · using grid",
                                )}
                              </small>
                            )}
                            {referenceRoles.map(
                              (r) =>
                                c[r] !== "" &&
                                c[r] != null && (
                                  <small key={r}>
                                    {t(roles[r], r)} {c[r]} ms
                                  </small>
                                ),
                            )}
                            {c.flags && (
                              <small title={c.flags}>
                                {c.flags.includes("cymbal_only")
                                  ? t("심벌만 감지", "Cymbal only")
                                  : t("직접 확인", "Check by ear")}
                              </small>
                            )}
                          </div>
                          {btn(
                            t("비교안에 담기", "Use in comparison"),
                            () => {
                              setChart("");
                              setRows([
                                {
                                  first: c.bar,
                                  last: c.bar,
                                  bar: c.bar,
                                  beat:
                                    +c.beat +
                                    Math.max(
                                      0,
                                      ["1", "e", "&", "a"].indexOf(c.sub),
                                    ) *
                                      0.25,
                                  ms: -delta,
                                },
                              ]);
                              note(
                                (!matched ? t("눈금", "Grid") : selected.name) +
                                  " · " +
                                  delta +
                                  " ms",
                              );
                              select("compare");
                            },
                            false,
                            !Number.isFinite(delta) || delta === 0,
                          )}
                        </div>
                      );
                    })}
                  </Group>
                ))}
              {tab === "ai" && (
                <Group
                  title={t("AI와 작업하기", "Work with AI")}
                  icon={MessagesSquare}
                  action={
                    <Status
                      done={confirmed}
                      label={
                        confirmed
                          ? t("호출 확인됨", "Call verified")
                          : shared
                            ? t("응답 대기 중", "Awaiting response")
                            : t("공유 전", "Ready to share")
                      }
                    />
                  }
                >
                  <div className="setting">
                    <div>
                      <b>
                        {t(
                          "1. 현재 선택과 분석 공유",
                          "1. Share choices and analysis",
                        )}
                      </b>
                      <p>
                        {t(
                          "연결한 앱에 곡명, 트랙명, 역할, 분석, 선택과 곡 메모를 전달해요. 진행 중인 작업을 확인하고 취소할 수도 있어요.",
                          "Connected clients can see song and track names, roles, measurements, choices and song notes, and check or cancel jobs started here.",
                        )}
                      </p>
                    </div>
                    {btn(
                      shared
                        ? t("다시 공유", "Refresh snapshot")
                        : t("현재 상태 공유", "Share snapshot"),
                      () => run(t("공유 중", "Sharing"), connect),
                      !shared,
                    )}
                  </div>
                  <div className="setting">
                    <div>
                      <b>
                        {t("2. AI 대화창에서 요청", "2. Ask your assistant")}
                      </b>
                      <p>
                        {t(
                          "“박튠에서 공유한 곡을 확인하고 스네어가 늦은 구간을 제안해 줘.”",
                          "“Check my shared BakTune song and suggest sections with late snare hits.”",
                        )}
                      </p>
                    </div>
                    {btn(
                      t("연결 확인과 제안 받기", "Check for proposals"),
                      () =>
                        run(t("확인 중", "Checking"), async () => {
                          const { reply, song_notes } = await api("inbox");
                          if (!shared || reply?.token !== shared)
                            throw Error(
                              t(
                                "상태를 공유하고 AI에게 박튠에서 공유한 곡을 확인해 달라고 요청하세요.",
                                "Share first and ask your assistant to check your BakTune song.",
                              ),
                            );
                          setSongNotes(song_notes || []);
                          acknowledge(reply.source !== "web");
                          if (reply.sections) {
                            setRows(reply.sections);
                            setChart(reply.view || "");
                            if (
                              !song_notes?.some(
                                (x: SongNote) => x.status === "hypothesis",
                              )
                            )
                              select("compare");
                          }
                          note(
                            reply.source === "web"
                              ? t("웹 제안 가져옴", "Web proposal imported")
                              : t("✓ 도구 호출 확인", "✓ Tool call confirmed"),
                          );
                        }),
                      !!shared,
                      !shared,
                    )}
                  </div>
                  {shared && songNotes.length > 0 && (
                    <details
                      className="track-summary"
                      open={songNotes.some((x) => x.status === "hypothesis")}
                    >
                      <summary>
                        {t("곡 메모", "Song notes")} · {songNotes.length}
                      </summary>
                      <p>
                        {t(
                          "확인한 메모만 다음 대화에서 연주 의도로 사용해요. 메모 확인은 편집 승인이 아니에요.",
                          "Confirm notes to carry musical intent into future chats. This leaves take approvals unchanged.",
                        )}
                      </p>
                      {songNotes.map((item) => (
                        <div className="setting" key={item.id}>
                          <div>
                            <b>
                              {item.status === "confirmed"
                                ? t("내가 확인함", "Confirmed by me")
                                : t("AI 추정", "AI suggestion")}
                              {item.first &&
                                " · " +
                                  t(
                                    `${item.first}–${item.last}마디`,
                                    `Bars ${item.first}–${item.last}`,
                                  )}
                            </b>
                            <p dir="auto" style={{ overflowWrap: "anywhere" }}>
                              {item.text}
                            </p>
                          </div>
                          <div className="cluster">
                            {item.status === "hypothesis" &&
                              btn(t("맞아요", "Confirm"), () =>
                                decideNote(item, "confirm"),
                              )}
                            {btn(t("메모 삭제", "Forget"), () =>
                              decideNote(item, "forget"),
                            )}
                          </div>
                        </div>
                      ))}
                    </details>
                  )}
                  {shared && (
                    <div className="setting">
                      <div>
                        <b>{t("공유 관리", "Sharing")}</b>
                        <p>
                          {t(
                            "변경한 선택은 다시 공유해야 해요. 녹음 폴더 접근은 박튠 설정에서 별도로 해제하세요.",
                            "Share again after changes. Manage recording folder access in BakTune settings.",
                          )}
                        </p>
                      </div>
                      {btn(t("공유 중단", "Stop sharing"), () =>
                        run(t("해제 중", "Disconnecting"), async () => {
                          await api("unshare");
                          share("");
                          setSongNotes([]);
                          acknowledge(false);
                          note(t("공유를 중단했어요.", "Sharing stopped."));
                        }),
                      )}
                    </div>
                  )}
                </Group>
              )}
              {inspecting && (
                <Drawer
                  isOpen={inspecting}
                  onOpenChange={inspect}
                  width={620}
                  label={t("저장 공간", "Storage")}
                >
                  <div className="drawer-controls">
                    <Button
                      label={t("닫기", "Close")}
                      clickAction={() => inspect(false)}
                    />
                  </div>
                  {msg}
                  {!storage ? (
                    !busy &&
                    btn(t("기본 캐시 위치 복원", "Reset cache location"), () =>
                      stored("cache_location", { folder: null }),
                    )
                  ) : (
                    <Group
                      title={t("저장 공간", "Storage")}
                      icon={HardDrive}
                      action={
                        <Status
                          label={
                            t("남은 공간 ", "Free ") + size(storage.free_bytes)
                          }
                        />
                      }
                    >
                      <div className="metrics">
                        {[
                          [t("이 작업", "Project"), storage.project_bytes],
                          [
                            t("참조 원본", "Linked recordings"),
                            storage.reference_bytes,
                          ],
                          [
                            t("분석 캐시", "Analysis cache"),
                            storage.cache_bytes,
                          ],
                        ].map(([label, n]) => (
                          <div key={label}>
                            <p>{label}</p>
                            <b>{size(n)}</b>
                          </div>
                        ))}
                      </div>
                      <div className="setting">
                        <div>
                          <b>{t("분석 캐시 위치", "Analysis location")}</b>
                          <p>
                            {t(
                              "앞으로 저장할 분석에 적용해요. 기존 파일은 이동하지 않아요.",
                              "New analyses use the selected folder. Existing files stay in place.",
                            )}
                          </p>
                        </div>
                        <div className="cluster">
                          {btn(t("기본 위치 복원", "Reset"), () =>
                            stored("cache_location", { folder: null }),
                          )}
                          {btn(t("위치 변경", "Choose folder"), async () => {
                            const folder = await pick("folder");
                            if (folder)
                              await stored("cache_location", { folder });
                          })}
                        </div>
                      </div>
                      <div className="setting">
                        <div>
                          <b>{t("캐시 정리", "Clear cache")}</b>
                          <p>
                            {t(
                              "다시 만들 수 있는 분석만 지워요. 원본과 선택 기록은 유지돼요.",
                              "Clear rebuildable analyses only. Keep recordings and choices.",
                            )}
                          </p>
                        </div>
                        {btn(
                          size(storage.reclaimable_bytes) +
                            t(" 비우기", " to clear"),
                          () => confirmClean(true),
                          false,
                          !storage.reclaimable_bytes,
                        )}
                      </div>
                      {cleaning && (
                        <AlertDialog
                          isOpen={cleaning}
                          onOpenChange={confirmClean}
                          title={t(
                            "분석 캐시를 비울까요?",
                            "Clear analysis cache?",
                          )}
                          description={t(
                            "다른 곡을 포함해 다음 분석이 더 오래 걸릴 수 있어요.",
                            "The next analysis may take longer for all sessions.",
                          )}
                          actionLabel={t("비우기", "Clear")}
                          cancelLabel={t("취소", "Cancel")}
                          actionVariant="destructive"
                          onAction={() => {
                            confirmClean(false);
                            void stored("clean");
                          }}
                        />
                      )}
                    </Group>
                  )}
                </Drawer>
              )}
              {tab === "export" && (
                <Group
                  title={t("믹싱용 드럼 내보내기", "Export drums for mixing")}
                  icon={Download}
                  action={
                    review?.delivery ? (
                      <Status done label={t("검증 완료", "Verified")} />
                    ) : undefined
                  }
                >
                  {review && (
                    <div className="metrics">
                      <div>
                        <p>{t("드럼 WAV", "Drum WAVs")}</p>
                        <b>
                          {review.channels}
                          {t("채널", " channels")}
                        </b>
                      </div>
                      <div>
                        <p>{t("구간 선택", "Chosen sections")}</p>
                        <b>
                          {total - pending} / {total}
                        </b>
                      </div>
                      <div>
                        <p>{t("예상 용량 · ZIP 포함", "Estimate with ZIP")}</p>
                        <b>{size(review.estimatedBytes)}</b>
                      </div>
                    </div>
                  )}
                  {!review?.complete ? (
                    <div className="setting">
                      <p>
                        {review
                          ? t(
                              "미선택·다시 듣기 구간을 먼저 확인하세요.",
                              "Resolve pending and flagged sections first.",
                            )
                          : t(
                              "비교본을 만들고 구간별로 선택하세요.",
                              "Prepare a comparison and choose each section.",
                            )}
                      </p>
                      {btn(
                        t("비교로 이동", "Compare"),
                        () => navigate("compare"),
                        true,
                      )}
                    </div>
                  ) : (
                    <>
                      {review.delivery && (
                        <div className="setting">
                          <div>
                            <div className="cluster">
                              <CheckCircle2 size={16} />
                              <b>{t("완성본", "Verified files")}</b>
                            </div>
                            <p title={review.delivery.export}>
                              {t(
                                "개별 WAV와 Drums.zip",
                                "Individual WAVs and Drums.zip",
                              )}
                            </p>
                          </div>
                          <div className="cluster">
                            {btn(t("폴더 열기", "Show folder"), () =>
                              invoke("reveal", {
                                folder: review.delivery.export,
                              }).catch((e) => fail(String(e))),
                            )}
                            <ListenButton
                              primary
                              disabled={!!busy}
                              label={t("완성본 듣기", "Listen to final")}
                              open={() => openTake(review.delivery)}
                            />
                          </div>
                        </div>
                      )}
                      <div className="setting">
                        <div>
                          <div className="cluster">
                            <Folder size={16} />
                            <b>{t("기본 저장 위치", "Default destination")}</b>
                          </div>
                          <p title={review.directory}>
                            {project.name}.baktune / exports
                          </p>
                        </div>
                        <div className="cluster">
                          {btn(t("저장 위치 선택", "Choose folder"), () =>
                            deliver(true),
                          )}
                          {btn(
                            t("작업 폴더에 출력", "Export in project"),
                            () => deliver(false),
                            !review.delivery,
                          )}
                        </div>
                      </div>
                    </>
                  )}
                </Group>
              )}
            </>
          )}
        </div>
      </Suspense>
    </div>
  );
}
