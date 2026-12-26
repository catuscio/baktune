import { projectToken, resumeEntry } from "./sessionResume";
import { language, locale as uiLocale, choiceLabel } from "./locale";
import { ListenButton } from "./ListenButton";
import { ComparisonDraft, type DraftStatus } from "./comparisonDraft";
import {
  LiveSession,
  useLiveChanges,
  suggestionLabel,
  type Cue,
  type Suggestion,
} from "./LiveSession";
import {
  checkLabel,
  estimateExpired,
  instrumentLabel,
  mainTrack,
  modelOutcomes,
  selectedCheck,
  techniqueLabel,
  type Instrument,
  type Timing,
} from "./sessionTypes";
import type { ImportSelection, SetupHint } from "./SessionForms";
import {
  useEffect,
  useEffectEvent,
  useState,
  useRef,
  type ReactNode,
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
const TimingPanel = lazy(() => import("./TimingPanel"));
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
  loading: (value: boolean) => void;
  onBusy: (value: boolean) => void;
  listening: string;
  listen: (url: string) => void;
  actions: ReactNode;
  mark: ReactNode;
  show: (v: boolean) => void;
  locale: string;
  t: Translation;
};
declare global {
  interface Window {
    acceptFolder?: (folder: string) => void;
    songHost?: Obj;
    prepareBakTuneUpdate?: () => Promise<string>;
    finishBakTune?: () => void;
    saveBakTuneDraft?: () => void;
  }
}
const invoke = window.__TAURI__.core.invoke;
const pick = (kind: string, suggestedName?: string) =>
  invoke<string | null>("pick", { kind, suggestedName });
const basename = (path: string) => path.split(/[\\/]/).pop() || "";
const api = async <T extends Obj = Obj>(action: string, args: Obj = {}) => {
  const result = await invoke<T>("engine", {
    request: { locale: uiLocale, ...args, action },
  }).catch((error: unknown) => {
    const ko = uiLocale === "ko";
    switch (String(error)) {
      case "ENGINE_COOLDOWN":
        throw Error(
          ko
            ? "오디오 엔진이 반복해서 중단됐어요. 30초 후 다시 시도하세요."
            : "The audio engine stopped repeatedly. Try again in 30 seconds.",
        );
      case "ENGINE_UNAVAILABLE":
        throw Error(
          ko
            ? "오디오 엔진에 연결할 수 없어요. 잠시 후 다시 시도하세요."
            : "Couldn’t reach the audio engine. Try again in a moment.",
        );
      case "ENGINE_UNCONFIRMED":
        throw Error(
          ko
            ? "오디오 엔진과 연결이 끊겨 작업 완료를 확인하지 못했어요. 다시 시도하기 전에 결과를 확인하세요."
            : "The audio engine disconnected before confirming completion. Check the result before trying again.",
        );
      default:
        throw error;
    }
  });
  if (result.error) throw Error(result.error);
  return result;
};
const units = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 });
const size = (n: number) =>
  units.format(n < 1048576 ? n / 1024 : n / 1048576) +
  (n < 1048576 ? " KiB" : " MiB");
const defaults = { first: 1, last: 2, bar: 1, beat: 4, ms: -20 };
const key = "bak.recent.v1";
type SongNote = {
  id: string;
  text: string;
  status: "confirmed" | "hypothesis";
  first?: number;
  last?: number;
};
type Recent = {
  name: string;
  path: string;
  instrument?: Instrument;
  pending?: number;
};
function recent(): Recent[] {
  try {
    const list = JSON.parse(localStorage.getItem(key) || "[]");
    return Array.isArray(list)
      ? list.filter(
          (e) =>
            typeof e?.name === "string" &&
            typeof e.path === "string" &&
            e.path.endsWith(".baktune"),
        )
      : [];
  } catch {
    return [];
  }
}
function uid() {
  return Array.from(crypto.getRandomValues(new Uint32Array(4))).join("_");
}
export function Songs({
  active,
  loading,
  onBusy,
  listening,
  listen,
  actions,
  mark,
  show,
  locale,
  t,
  initialFolder,
  resumeLatest,
}: Props & { initialFolder: string | null; resumeLatest?: string }) {
  const [archive, setArchive] = useState<Obj>();
  const [legacy, setLegacy] = useState<Obj[]>();
  const [items, remember] = useState(recent);
  const [folder, setFolder] = useState("");
  const [tracks, setTracks] = useState<Track[]>([]);
  const [hint, setHint] = useState<SetupHint>();
  const [snapshot, setSnapshot] = useState<Record<string, string>>();
  const [changes, setChanges] = useState<string[]>([]);
  const [downbeat, setDownbeat] = useState(0);
  const [bpm, setBpm] = useState(120);
  const [estimateId, setEstimateId] = useState<string>();
  const expired = estimateExpired(estimateId, bpm, hint);
  const [project, setProject] = useState<Obj>();
  const [review, setReview] = useState<Obj>();
  const [analysis, setAnalysis] = useState<Timing>();
  const [storage, setStorage] = useState<Obj>();
  const [rows, setRows] = useState<Section[]>([defaults]);
  const [busy, progress] = useState("");
  const [error, fail] = useState("");
  const [notice, note] = useState("");
  const [chart, setChart] = useState("");
  const [cleaning, confirmClean] = useState(false);
  const [confirmed, acknowledge] = useState(false);
  const [inspecting, inspect] = useState(false);
  const [sharing, setSharing] = useState<Obj>({});
  const [stopped, setStopped] = useState(false);
  const published = useRef<{ revision: string; analysis: Timing } | null>(null);
  const [pauseTick, setPauseTick] = useState(0);
  const [cue, setCue] = useState<Cue>();
  const [suggestion, setSuggestion] = useState<Suggestion>();
  const latestReply = useRef("");
  const draft = useRef<ComparisonDraft | null>(null);
  const [draftStatus, setDraftStatus] = useState<DraftStatus>("idle");
  const [confirmation, confirmDraft] = useState<"clear" | "leave" | "quit">();
  const closing = useRef(false);
  const savingChoice = useRef<Promise<Obj> | null>(null);
  const [choiceStatus, setChoiceStatus] = useState<
    "saving" | "saved" | "failed"
  >();
  const refreshId = useRef(0);
  const stateRevision = JSON.stringify([
    project?.project,
    project?.id,
    project?.revision,
    review?.review,
    review?.revision ?? 0,
  ]);
  const stale =
    !!sharing.token &&
    stateRevision !==
      JSON.stringify([
        sharing.project,
        sharing.id,
        sharing.revision,
        sharing.review,
        sharing.reviewRevision,
      ]);
  const shared = stopped || stale ? "" : sharing.token || "";
  const [songNotes, setSongNotes] = useState<SongNote[]>([]);
  const [tab, select] = useState("compare");
  const job = useRef("");
  const lock = useRef(false);
  const working = !!busy || draftStatus === "saving";
  useEffect(() => {
    onBusy(working);
  }, [working, onBusy]);
  const path = project?.project;
  const instrument: Instrument = project?.instrument ?? "drums";
  const name = instrumentLabel(instrument, t);
  async function refreshSharing() {
    const generation = ++refreshId.current;
    const status = await api("share_status");
    if (generation !== refreshId.current) return;
    setSharing(status);
    setSongNotes(status.song_notes || []);
    acknowledge(!!status.seen);
  }
  const syncSharing = useEffectEvent(() => {
    void refreshSharing().catch((e) => fail(String(e)));
  });
  useEffect(() => {
    const update = () => syncSharing();
    update();
    window.addEventListener("focus", update);
    return () => {
      ++refreshId.current;
      window.removeEventListener("focus", update);
    };
  }, [stateRevision]);
  const archiveName = {
    drums: "Drums.zip",
    guitar: "Guitar.zip",
    bass: "Bass.zip",
  }[instrument];
  const targets = project?.microphones.map(
    (id: string) => project.tracks.find((x: Track) => x.id === id)?.name,
  );
  function saveList(p: Obj, r?: Obj) {
    const entry = {
      name: p.name,
      path: p.project,
      instrument: p.instrument ?? "drums",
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
    published.current = null;
    setArchive(undefined);
    setLegacy(undefined);
    setChanges([]);
    setDownbeat(0);
    inspect(false);
    setFolder("");
    setTracks([]);
    setHint(undefined);
    setSnapshot(undefined);
    setBpm(120);
    setEstimateId(undefined);
    setAnalysis(undefined);
    setReview(undefined);
    setProject(undefined);
    setStorage(undefined);
    setChart("");
    draft.current = null;
    setDraftStatus("idle");
    setSuggestion(undefined);
    setCue(undefined);
    latestReply.current = "";
    setRows([defaults]);
    setSongNotes([]);
    acknowledge(false);
    note("");
    fail("");
    select("compare");
  }
  function editRows(next: Section[]) {
    setRows(next);
    setChart("");
    void draft.current?.edit(next);
  }
  function commitNumber() {
    const input = document.activeElement;
    if (input instanceof HTMLInputElement && input.matches(".sf-range input"))
      input.blur();
  }
  function leave(where: "quit" | "leave") {
    if (where === "quit") return invoke("finish_player");
    clear();
    show(false);
  }
  async function finish(where: "leave" | "quit") {
    if (closing.current) return;
    closing.current = true;
    try {
      commitNumber();
      if (savingChoice.current) await savingChoice.current;
      if (draft.current && !(await draft.current.flush())) {
        confirmDraft(where);
        return;
      }
      await leave(where);
    } catch (e) {
      fail(String(e));
    } finally {
      closing.current = false;
    }
  }
  const quit = useEffectEvent(() => void finish("quit"));
  const editorOpen = !!project?.ready;
  const canSave =
    editorOpen &&
    tab === "compare" &&
    !listening &&
    !busy &&
    !inspecting &&
    !confirmation;
  const saveDraft = useEffectEvent(() => {
    if (!canSave || !draft.current || document.querySelector("dialog:modal"))
      return;
    commitNumber();
    if (!draft.current.active) editRows(rows);
    else void draft.current.flush();
  });
  useEffect(() => {
    if (!editorOpen) return;
    window.finishBakTune = () => quit();
    window.saveBakTuneDraft = () => saveDraft();
    const key = (e: KeyboardEvent) => {
      if (
        !(e.metaKey || e.ctrlKey) ||
        e.code !== "KeyS" ||
        e.altKey ||
        e.shiftKey ||
        e.isComposing
      )
        return;
      e.preventDefault();
      if (!e.repeat) saveDraft();
    };
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("keydown", key);
      delete window.finishBakTune;
      delete window.saveBakTuneDraft;
    };
  }, [editorOpen]);
  const idle =
    !active &&
    !loading &&
    !working &&
    !listening &&
    !legacy &&
    !archive &&
    !folder &&
    !project;
  const prepareUpdate = useEffectEvent(async (): Promise<string> => {
    if (idle) return "idle";
    if (
      !editorOpen ||
      !path ||
      busy ||
      inspecting ||
      closing.current ||
      confirmation ||
      choiceStatus === "failed" ||
      stopped ||
      document.querySelector("dialog:modal")
    )
      return "blocked";
    commitNumber();
    if (savingChoice.current) await savingChoice.current;
    if (draft.current && !(await draft.current.flush())) return "blocked";
    // Only resume the exact saved project, never a different recent item.
    return recent().some((item) => item.path === path)
      ? projectToken(path)
      : "blocked";
  });
  useEffect(() => {
    window.prepareBakTuneUpdate = () => prepareUpdate();
    return () => {
      delete window.prepareBakTuneUpdate;
    };
  }, []);
  useEffect(() => {
    void invoke("player_editor", {
      idle,
      open: editorOpen,
      canSave,
      en: locale === "en",
    }).catch((e) => fail(String(e)));
  }, [editorOpen, canSave, locale, idle]);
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
  async function load(p: Obj, creating = false) {
    const r =
      p.current && p.ready
        ? await api("song_open", { project: p.project })
        : undefined;
    const editor = p.ready
      ? new ComparisonDraft(
          p.revision,
          (args) =>
            api("comparison_draft", { project: p.project, id: p.id, ...args }),
          setDraftStatus,
        )
      : null;
    draft.current = editor;
    const restored = await editor?.restore();
    if (restored?.length) {
      setRows(restored);
      setChart("");
    }
    published.current = null;
    setStopped(false);
    setAnalysis(undefined);
    setProject(p);
    show(true);
    setReview(r);
    select(r || editor?.active ? "compare" : "ai");
    saveList(p, r);
    if (p.ready && p.connected && !creating) {
      progress(t("타이밍 분석 중", "Analyzing timing"));
      setAnalysis(
        await api<Timing>("analyze", { project: p.project, job: job.current }),
      );
    }
  }
  const [recoverDrums, setRecoverDrums] = useState(false);
  const [repair, setRepair] = useState<{
    project: string;
    proof: string;
    revision: number;
  } | null>(null);
  async function browse(chosen?: string, recover = false) {
    const source = chosen || (await pick("folder"));
    if (!source) return;
    await run(t("파일 확인 중", "Checking files"), async () => {
      setRepair(null);
      if (source.endsWith(".baktune")) {
        const result = await api("open", { project: source }).catch(
          async (error) => {
            const offer = await api("inspect_manifest", {
              project: source,
            }).catch(() => null);
            if (offer?.proof) {
              setRepair({
                project: source,
                proof: offer.proof,
                revision: offer.revision,
              });
              return null;
            }
            throw error;
          },
        );
        if (!result) return;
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
        setRecoverDrums(recover);
        setFolder(source);
        setTracks(
          scan.hint
            ? scan.tracks.map((x: Track) => ({
                ...x,
                role: scan.hint.roles[x.id] ?? x.role,
              }))
            : scan.tracks,
        );
        if (scan.hint) {
          setBpm(scan.hint.bpm);
          if (scan.hint.estimated) setEstimateId(scan.hint.id);
        }
        setHint(scan.hint);
        setSnapshot(scan.snapshot);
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
    else if (resumeLatest) {
      const entry = resumeEntry(recent(), resumeLatest);
      if (entry) acceptFolder(entry.path);
      else
        note(
          t(
            "작업을 찾지 못했어요. 기존 .baktune 프로젝트를 열어 주세요.",
            "Session not found. Open a saved .baktune project.",
          ),
        );
    }
    window.acceptFolder = (p) => acceptFolder(p);
    return () => {
      delete window.acceptFolder;
    };
  }, [initialFolder, resumeLatest]);
  async function restoreArchive() {
    const group = await pick("json");
    if (!group) return;
    setArchive(undefined);
    const config = {
      group,
      folder,
      estimateId,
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
  async function create(selection: ImportSelection) {
    const title = Array.from(basename(folder).normalize("NFC"))
      .slice(0, 48)
      .join("");
    let dest = await pick(
      "save",
      `${title} – ${instrumentLabel(selection.instrument, t)}`,
    );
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
          estimateId,
          ...selection,
          snapshot,
          ...(changes.length ? { tempoChanges: changes } : {}),
          ...(downbeat
            ? {
                downbeatFrame: Math.round(
                  downbeat *
                    (tracks.find((x) => x.id === selection.microphones[0])
                      ?.rate || 0),
                ),
              }
            : {}),
        });
        await load(p, true);
        select("analysis");
        progress(t("곡 전체 분석 중", "Analyzing the full song"));
        const result = await api<Timing>("analyze", {
          project: p.project,
          job,
        });
        setAnalysis(result);
      },
      true,
    );
  }
  async function openTake(r: Obj, n = 1, proposal?: Suggestion) {
    setChoiceStatus(undefined);
    let current = r;
    const opts = { project: path, review: r.review, release: r.release };
    window.songHost = {
      loading: (value: boolean) => {
        loading(value);
        if (!value) setPauseTick((n) => n + 1);
      },
      proposal: proposal?.sections,
      switching: () => lock.current,
      // Seeking and looping can also call stop(). Check the actual transport
      // after the synchronous restart rather than swapping takes mid-seek.
      paused: () =>
        queueMicrotask(() => {
          if (!window.songHost?.isPlaying?.()) setPauseTick((n) => n + 1);
        }),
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
        if (lock.current)
          throw new Error(
            t("비교본을 준비하고 있어요.", "Preparing the comparison."),
          );
        setChoiceStatus("saving");
        progress(t("저장 중", "Saving"));
        fail("");
        try {
          savingChoice.current = api("song_save", {
            ...opts,
            section,
            row,
            revision: current.revision,
          });
          current = await savingChoice.current;
          setReview(current);
          saveList(project!, current);
          setChoiceStatus("saved");
        } catch (e) {
          setChoiceStatus("failed");
          fail(String(e));
          throw e;
        } finally {
          savingChoice.current = null;
          progress("");
        }
      },
    };
    const template =
      r.player.instrument === "guitar" || r.player.instrument === "bass"
        ? r.player.instrument
        : "drums";
    listen(`/demo/${template}.html?${n}`);
  }
  const compare = (proposal?: Suggestion) =>
    run(
      proposal
        ? suggestionLabel(proposal.sections, t) +
            " · " +
            t("비교본 만드는 중", "Preparing comparison")
        : t("비교본 만드는 중", "Preparing comparison"),
      async (job) => {
        const editor = draft.current;
        if (editor && !(await editor.flush()))
          throw Error(
            t(
              "비교안 초안을 먼저 저장해 주세요.",
              "Save the draft before preparing takes.",
            ),
          );
        const r = await api("song_prepare", {
          project: path,
          revision: project!.revision,
          sections: proposal?.sections ?? rows,
          ...(proposal
            ? { proposal: proposal.id }
            : { draftToken: editor?.token }),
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
        editor?.prepared(r.projectRevision, r.draftConsumed);
        if (proposal) {
          setSuggestion(undefined);
          if (!editor?.active) {
            setRows(proposal.sections);
            setChart(proposal.view || "");
          }
        }
        setProject(p);
        setReview(r);
        saveList(p, r);
        select("compare");
        await openTake(r, 1, proposal);
      },
      true,
    );
  async function measure(job: string) {
    const data = await api<Timing>("analyze", {
      project: path,
      job,
      token: shared,
    });
    setAnalysis(data);
    return data;
  }
  const analyze = () =>
    run(
      t("타이밍 분석 중", "Analyzing timing"),
      async (job) => {
        await measure(job);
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
  // Publish only after saving. One fresh binding per committed revision;
  // idle polls, focus changes and unsaved drafts never renew a stopped link.
  useEffect(() => {
    if (!project?.connected || !project.ready || !analysis || stopped || busy)
      return;
    const previous = published.current;
    if (previous?.revision === stateRevision && previous.analysis === analysis)
      return;
    // Do not take the foreground task lock here. A second busy transition
    // would steal focus from an editor restored just after analysis.
    const snapshot = { revision: stateRevision, analysis };
    published.current = snapshot;
    void shareProject(project, analysis, review, !!previous).catch((error) => {
      if (published.current === snapshot) fail(String(error));
    });
  }, [stateRevision, analysis, stopped, busy, project?.connected]);
  async function shareProject(
    project: Obj,
    measured: Timing,
    review: Obj | undefined,
    refresh: boolean,
  ) {
    const instrument = project.instrument ?? "drums";
    const targets = project.microphones.map(
      (id: string) => project.tracks.find((x: Track) => x.id === id)?.name,
    );
    const target = mainTrack({
      tracks: project!.tracks,
      microphones: project!.microphones,
    });
    const token = uid();
    await api("share", {
      refresh,
      project: project.project,
      review: review?.review ?? null,
      reviewRevision: review?.revision ?? 0,
      summary: {
        id: project!.id,
        token,
        name: project!.name,
        instrument,
        style: project!.style,
        targets,
        bpm: project!.bpm,
        rate: target?.rate,
        frames: target?.frames,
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
        analysis: measured.candidates.slice(0, 32),
        model_evidence: modelOutcomes(measured.model_evidence),
        measuredStarts: measured.count,
        barsWithStarts: measured.bars,
        rankedBy:
          "Largest absolute timing differences by bar. Use the selected recording where matched, otherwise the grid. Positive means late. These are listening suggestions.",
        choices: Object.entries<Obj | null>(review?.saved ?? {}).map(
          ([section, x]) => ({
            section,
            selected: x?.approved,
            revisit: x?.flag,
            quality: x?.approved
              ? (review?.quality?.[section]?.[x.approved] ??
                selectedCheck(review?.quality, section, x.approved))
              : undefined,
          }),
        ),
        complete: review?.complete ?? false,
      },
    });
    await refreshSharing();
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
  const activeSuggestion =
    shared && suggestion?.token === shared ? suggestion : undefined;
  const activeCue = shared && cue?.token === shared ? cue : undefined;
  // A proposal received while the transport or editor is busy remains queued.
  // Revalidate its binding in song_prepare and never retry a failed edit in a loop.
  const stagePending = useEffectEvent(() => {
    if (
      !activeSuggestion ||
      lock.current ||
      working ||
      inspecting ||
      confirmation ||
      closing.current ||
      savingChoice.current ||
      document.hidden ||
      (listening &&
        (!window.songHost?.isPlaying || window.songHost.isPlaying())) ||
      (tab === "compare" && !listening && draft.current?.active) ||
      document.querySelector("dialog:modal") ||
      document.activeElement?.matches(
        'input:not([type="checkbox"]),textarea,select,[contenteditable="true"]',
      )
    )
      return;
    setSuggestion(undefined);
    void compare(activeSuggestion);
  });
  useEffect(() => {
    if (!activeSuggestion) return;
    const tryStage = () => stagePending();
    let timer = window.setTimeout(tryStage, 0);
    const afterBlur = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(tryStage, 0);
    };
    document.addEventListener("focusout", afterBlur);
    document.addEventListener("visibilitychange", tryStage);
    document.addEventListener("close", tryStage, true);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", tryStage);
      document.removeEventListener("focusout", afterBlur);
      document.removeEventListener("close", tryStage, true);
    };
  }, [
    activeSuggestion,
    pauseTick,
    working,
    inspecting,
    confirmation,
    listening,
    tab,
    draftStatus,
  ]);
  function receive(next: Suggestion) {
    if (next.token !== shared || latestReply.current === next.id) return;
    latestReply.current = next.id;
    setSuggestion(next);
  }
  useLiveChanges(
    active && !project && folder && (folder === initialFolder || estimateId)
      ? folder
      : shared,
    async (current) => {
      if (lock.current || busy) return false;
      if (!project && folder) {
        const scan = await api("setup_hint", { folder, snapshot });
        if (current() && scan.hint?.id !== hint?.id) setHint(scan.hint);
        return true;
      }
      if (!shared) return true;
      const inbox = await api("inbox", { token: shared, project: path });
      if (!current()) return true;
      if (inbox.id !== project?.id) {
        await refreshSharing();
        return true;
      }
      setSongNotes(inbox.song_notes || []);
      const next = inbox.reply;
      if (next?.token === shared && next.source !== "web") {
        acknowledge(true);
        if (next.id && next.sections?.length) receive(next);
      }
      const activity: Cue | undefined = inbox.activity;
      if (activity?.token === shared && activity) {
        setCue(activity);
        if (
          !listening &&
          activity.stage !== "failed" &&
          !next?.sections &&
          !lock.current
        ) {
          const wave = await api("passage", {
            project: path,
            token: shared,
            id: activity.id,
          });
          if (current() && wave.peaks)
            setCue({ ...activity, wave: wave as Cue["wave"] });
        }
      }
      return true;
    },
    () => {
      setSuggestion(undefined);
      setHint(undefined);
      setSharing({});
      fail(
        t(
          "AI 연결이 바뀌었어요. 대화에서 플레이어를 다시 열어 주세요.",
          "Connection changed. Reopen the player from the conversation.",
        ),
      );
    },
    !project && !!(estimateId || hint?.estimated),
  );
  const live = shared && !busy && (
    <LiveSession
      t={t}
      compact={!!listening}
      seen={confirmed}
      cue={activeCue}
      suggestion={activeSuggestion}
    />
  );
  const stopSharing = btn(t("공유 중단", "Stop sharing"), () =>
    run(t("해제 중", "Stopping sharing"), async () => {
      try {
        await api("unshare", { token: sharing.token });
        published.current = null;
        setStopped(true);
        setSuggestion(undefined);
        setCue(undefined);
        note(t("공유를 중단했어요.", "Sharing stopped."));
      } finally {
        await refreshSharing();
      }
    }),
  );
  const draftIssue = ["failed", "unreadable", "conflict"].includes(draftStatus);
  const draftLabel = {
    idle: "",
    restored: t("이전 초안 복원됨", "Draft restored"),
    saving: t("초안 저장 중…", "Saving draft…"),
    saved: t("초안 저장됨", "Draft saved"),
    failed: t("초안 저장 실패", "Draft save failed"),
    unreadable: t(
      "초안을 읽을 수 없어요. 저장된 초안은 그대로 뒀어요.",
      "Could not read the draft. The saved file is untouched.",
    ),
    conflict: t(
      "다른 창에서 바뀌었어요. 프로젝트를 다시 열어 주세요.",
      "Changed in another window. Reopen the project.",
    ),
  }[draftStatus];
  const draftControls = (
    <div className="sf-title draft-status">
      <span role={draftIssue ? "alert" : "status"} data-draft={draftStatus}>
        {draftLabel}
      </span>
      {draftStatus === "failed" &&
        btn(t("다시 저장", "Retry save"), () => draft.current?.flush())}
      {(draftStatus === "saved" || draftStatus === "restored") &&
        btn(t("초안 지우기", "Discard draft"), () => confirmDraft("clear"))}
    </div>
  );
  const clearing = confirmation === "clear";
  const draftDialog = confirmation && (
    <Suspense fallback={null}>
      <AlertDialog
        isOpen
        onOpenChange={(open) => {
          if (!open) confirmDraft(undefined);
        }}
        title={
          clearing
            ? t("초안을 지울까요?", "Discard this draft?")
            : t("초안을 저장하지 못했어요", "The draft could not be saved")
        }
        description={
          clearing
            ? t(
                "만들어 둔 비교본과 승인 내역은 남아요.",
                "Existing takes and approvals will stay in this project.",
              )
            : t(
                "지금 나가면 마지막 저장 이후의 변경 내용이 사라져요.",
                "Leaving now will lose changes since the last save.",
              )
        }
        actionLabel={
          clearing
            ? t("지우기", "Discard")
            : t("저장하지 않고 나가기", "Leave without saving")
        }
        cancelLabel={t("계속 편집", "Keep editing")}
        actionVariant="destructive"
        onAction={() => {
          confirmDraft(undefined);
          if (confirmation !== "clear") {
            void leave(confirmation);
            return;
          }
          void run(t("초안 지우는 중", "Discarding draft"), async () => {
            if (!(await draft.current?.discard()))
              throw Error(
                t("초안을 지우지 못했어요.", "Could not discard the draft."),
              );
            setRows([defaults]);
            setChart("");
          });
        }}
      />
    </Suspense>
  );
  const msg = (
    <>
      {stale && (
        <div className="setting" role="status">
          <b>
            {t("AI와 공유 중", "Shared with AI")} · {sharing.name}
            {sharing.instrument &&
              " · " + instrumentLabel(sharing.instrument, t)}
          </b>
          {stopSharing}
        </div>
      )}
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
        {draftDialog}
        <header>
          {mark}
          {msg}
          {activeSuggestion && live}
          <div className="player-options">
            <span role="status">
              {choiceStatus === "failed"
                ? t("저장 실패", "Save failed")
                : choiceStatus === "saving"
                  ? null
                  : choiceStatus === "saved"
                    ? t("선택 저장됨", "Choice saved")
                    : review?.complete
                      ? t("선택 완료", "Complete")
                      : t("선택 자동 저장", "Autosave")}
            </span>
            <Button
              className="player-back"
              variant="ghost"
              label={t("작업으로", "Back to session")}
              isDisabled={!!busy}
              onClick={() => {
                listen("");
                window.songHost?.paused?.();
                delete window.songHost;
              }}
            />
            {actions}
          </div>
        </header>
        <iframe
          key={review?.review}
          inert={!!busy}
          src={listening}
          aria-label={project?.name}
        />
      </div>
    );
  if (legacy)
    return (
      <div className="workspace">
        <div className="session-head">
          {btn(t("‹ 곡 목록", "‹ Sessions"), () => {
            clear();
            show(false);
          })}
          <div className="session-name">
            <h1>{t("이전 비교 복원", "Recover earlier reviews")}</h1>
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
            <StringsPanel
              {...{ t, run, api, pick, btn, locale, legacy, loading }}
            />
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
              {initialFolder
                ? t(
                    `연결한 폴더 · ${basename(initialFolder)}`,
                    `Connected folder · ${basename(initialFolder)}`,
                  )
                : t(
                    "WAV 폴더나 .baktune 작업을 여기에 끌어 놓으세요.",
                    "Drop a WAV folder or a .baktune session here.",
                  )}
            </p>
            {initialFolder && (
              <p>
                {t(
                  "다른 곡을 작업하려면 대화에서 녹음 폴더를 바꿔 달라고 하세요.",
                  "To work on another song, ask your assistant to change the recording folder.",
                )}
              </p>
            )}
          </div>
          <div className="cluster">
            <Button
              label={
                initialFolder
                  ? t("작업 열기", "Open project")
                  : t("녹음 또는 작업 열기", "Open recording or project")
              }
              variant={initialFolder ? "secondary" : "primary"}
              icon={<FolderOpen />}
              size="lg"
              isDisabled={!!busy}
              clickAction={() => {
                void browse();
              }}
            />
            {initialFolder &&
              btn(
                t("다른 연주 시작", "New performance"),
                () => browse(initialFolder),
                true,
              )}
          </div>
        </div>
        {msg}
        {repair && (
          <div role="alert" className="session-list">
            <strong>{basename(repair.project)}</strong>
            <p>
              {t(
                `작업 기록이 손상됐어요. 마지막으로 확인된 버전 ${repair.revision}을 복원할까요? 손상된 기록은 따로 보관하고 음원과 승인 내역은 그대로 둬요.`,
                `The session record is damaged. Restore verified revision ${repair.revision}? The damaged record will be kept separately. Recordings and approvals stay unchanged.`,
              )}
            </p>
            <div className="cluster">
              {btn(t("취소", "Cancel"), () => setRepair(null))}
              {btn(
                t("기록 복원", "Restore session"),
                () =>
                  run(t("기록 복원 중", "Restoring session"), async () => {
                    await api("restore_manifest", {
                      project: repair.project,
                      proof: repair.proof,
                    });
                    setRepair(null);
                    const result = await api("open", {
                      project: repair.project,
                    });
                    clear();
                    await load(result);
                  }),
                true,
              )}
            </div>
          </div>
        )}
        {items.length > 0 && (
          <div className="session-list">
            {items.map((e) => (
              <div className="recent" key={e.path}>
                <AudioLines aria-hidden size={20} />
                <b title={e.path}>{e.name}</b>
                {e.instrument && (
                  <span>{instrumentLabel(e.instrument, t)}</span>
                )}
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
        <div className="manual">
          <p>
            {t(
              "예전 드럼 편집은 원본 WAV 폴더를 열고 템포와 첫 박을 맞춘 뒤 group.json을 선택하세요.",
              "For archived drums, choose the original WAV folder, set tempo and downbeat, then select group.json.",
            )}
          </p>
          <div className="cluster">
            {btn(t("예전 드럼 편집 가져오기", "Import archived drums"), () =>
              browse(undefined, true),
            )}
            {btn(
              t("기타·베이스 비교 복원", "Recover guitar or bass reviews"),
              () =>
                run(t("목록 확인 중", "Finding reviews"), async () => {
                  const previous = await api("take_list");
                  clear();
                  setLegacy(previous.items);
                  show(true);
                }),
            )}
          </div>
        </div>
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
  const listenAgain = Object.entries<Obj | null>(review?.saved ?? {}).flatMap(
    ([section, row]) => {
      const check = selectedCheck(review?.quality, section, row?.approved);
      return check ? [{ section, check, code: row?.approved }] : [];
    },
  );
  return (
    <div className="workspace">
      {draftDialog}
      <div className="session-head">
        {btn(t("‹ 곡 목록", "‹ Sessions"), () => finish("leave"))}
        <div className="session-name">
          <h1>
            {project?.name ||
              basename(folder) ||
              t("녹음 불러오기", "Import tracks")}
          </h1>
          <p>
            {project
              ? [
                  project.style
                    ? `${name} (${techniqueLabel(project.style, t)})`
                    : name,
                  project.bpm + " BPM",
                  project.tempoChanges?.length
                    ? project.tempoChanges
                        .map((x: string) => x.split(":")[2])
                        .join(" → ")
                    : "4/4",
                  t(
                    `파일 ${project.microphones.length}개`,
                    `${project.microphones.length} ${project.microphones.length === 1 ? "file" : "files"}`,
                  ),
                  t("기준 ", "Reference ") +
                    (selected?.name || t("박자 눈금", "Grid")),
                ].join(" · ")
              : t(
                  `WAV ${tracks.length}개`,
                  `${tracks.length} ${tracks.length === 1 ? "WAV" : "WAVs"}`,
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
      {draftIssue && !inspecting && tab !== "compare" && draftControls}
      {!inspecting && live}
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
              <ImportTracks
                key={folder}
                {...{
                  t,
                  bpm,
                  estimateId,
                  expired,
                  setBpm: (v: number, source?: string) => {
                    setArchive(undefined);
                    setEstimateId(source);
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
                  tracks,
                  setTracks,
                  hint,
                  connected: folder === initialFolder,
                  btn,
                  create,
                }}
              />
              <details className="manual">
                <summary>
                  {t("작업 이어서 열기", "Continue a saved project")}
                </summary>
                <div className="cluster">
                  {btn(t("기존 작업 열기", "Open a session"), () => browse())}
                </div>
                <details
                  className="archive-import"
                  open={recoverDrums}
                  onToggle={(e) => setRecoverDrums(e.currentTarget.open)}
                >
                  <summary>
                    {t("예전 드럼 편집 가져오기", "Import archived drum edits")}
                  </summary>
                  <p>
                    {t(
                      "위에서 드럼을 선택하고 원래 템포와 첫 박을 맞춘 뒤 이전 출력의 group.json을 고르세요. 마이크 순서는 기록에서 가져와요.",
                      "Select Drums above, set the original tempo and downbeat, then choose the previous group.json. Mic order comes from the archive.",
                    )}
                  </p>
                  {btn(
                    t("편집 기록 확인", "Check archive"),
                    restoreArchive,
                    false,
                    expired,
                  )}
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
                        expired,
                      )}
                    </div>
                  )}
                </details>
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
                    draftControls,
                    setRows: editRows,
                    defaults,
                    compare: () => compare(),
                  }}
                />
              )}
              {tab === "analysis" && (
                <TimingPanel
                  {...{ t, btn, analysis, selected, busy, analyze }}
                  useCandidate={(row, source, delta) => {
                    editRows([row]);
                    note(`${source} · ${delta} ms`);
                    select("compare");
                  }}
                />
              )}
              {tab === "ai" && (
                <Group
                  title={t("AI와 작업하기", "Work with AI")}
                  icon={MessagesSquare}
                  action={
                    <Status
                      done={confirmed && !stale}
                      label={
                        stale
                          ? t(
                              "다른 버전 공유 중",
                              "Sharing another session or version",
                            )
                          : confirmed
                            ? t("AI가 확인했어요", "Seen by your assistant")
                            : shared
                              ? t("응답 대기 중", "Awaiting response")
                              : stopped
                                ? t("공유 중단됨", "Sharing stopped")
                                : t("연결된 곡 없음", "No linked song")
                      }
                    />
                  }
                >
                  <div className="setting">
                    <div>
                      <b>{t("현재 곡 자동 연결", "Automatic session link")}</b>
                      <p>
                        {t(
                          "연결한 폴더의 곡을 열거나 저장하면 AI가 곡명, 트랙 이름, 분석 결과, 선택과 메모를 확인할 수 있어요. 녹음은 이 Mac에 남아요.",
                          "When you open or save a song from the connected folder, your assistant can read song and track names, timing, choices and notes. Audio stays on this Mac.",
                        )}
                      </p>
                    </div>
                  </div>
                  <div className="setting">
                    <div>
                      <b>{t("AI 대화창에서 요청", "Ask your assistant")}</b>
                      <p>
                        {t(
                          `“박튠에서 공유한 곡의 ${name} 타이밍을 보고, 함께 들어볼 구간을 플레이어로 보내 줘.”`,
                          `“Check the ${name.toLowerCase()} timing in my shared BakTune project and send passages to the player so I can compare them.”`,
                        )}
                      </p>
                    </div>
                    {btn(
                      t("연결 확인과 제안 받기", "Check for proposals"),
                      () =>
                        run(t("확인 중", "Checking"), async () => {
                          const { id, reply, song_notes } = await api("inbox", {
                            token: shared,
                            project: path,
                          });
                          if (
                            !shared ||
                            id !== project.id ||
                            (reply && reply.token !== shared)
                          ) {
                            await refreshSharing();
                            throw Error(
                              t(
                                "연결한 녹음 폴더의 작업을 열고 AI에게 곡을 확인해 달라고 요청하세요.",
                                "Open a project from the connected folder and ask your assistant to check the song.",
                              ),
                            );
                          }
                          setSongNotes(song_notes || []);
                          if (!reply) {
                            note(
                              t(
                                "아직 도착한 제안이 없어요.",
                                "No proposals yet.",
                              ),
                            );
                            return;
                          }
                          acknowledge(reply.source !== "web");
                          if (reply.sections && reply.id) {
                            receive(reply);
                          } else if (reply.sections && !draft.current?.active) {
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
                              : reply.sections
                                ? t(
                                    "비교안이 도착했어요. 비교에서 구간을 확인하세요.",
                                    "Your proposal is ready in Compare.",
                                  )
                                : t(
                                    "AI가 공유한 곡을 확인했어요.",
                                    "Your assistant has seen the shared song.",
                                  ),
                          );
                        }),
                      !!shared && !stale,
                      !shared || stale,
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
                            "공유를 중단하면 이 곡을 다시 열 때까지 유지돼요. 폴더 접근도 끊으려면 AI에게 녹음 폴더 연결 해제를 요청하세요.",
                            "Sharing stays off until you reopen this song. To revoke folder access too, ask your assistant to disconnect the recordings.",
                          )}
                        </p>
                      </div>
                      {stopSharing}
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
                  title={t(
                    `믹싱용 ${name} 내보내기`,
                    `Export ${name.toLowerCase()} for mixing`,
                  )}
                  icon={Download}
                  action={
                    review?.delivery?.verified ? (
                      <Status
                        done
                        label={t(
                          "출력 시 WAV 대조 완료",
                          "WAVs verified at export",
                        )}
                      />
                    ) : undefined
                  }
                >
                  {review && (
                    <div className="metrics">
                      <div>
                        <p>{t("출력 WAV 파일", "WAV files")}</p>
                        <b>{targets.length}</b>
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
                  <details className="track-summary">
                    <summary>
                      {t("출력할 파일 확인", "Review files to export")}
                    </summary>
                    {targets.map((file: string) => (
                      <p key={file}>{file}</p>
                    ))}
                    <p>
                      {t(
                        "반주와 플레이어 음량은 내보내기에 반영되지 않아요.",
                        "Backing tracks and player volume settings stay out of the export.",
                      )}
                    </p>
                  </details>
                  {review && listenAgain.length > 0 && (
                    <details className="track-summary quality" open>
                      <summary>
                        {t(
                          `직접 확인을 권하는 구간 ${listenAgain.length}개`,
                          `Listen again · ${listenAgain.length} ${listenAgain.length === 1 ? "passage" : "passages"}`,
                        )}
                      </summary>
                      {listenAgain.map(({ section, check, code }) => {
                        const range = review.player.ranges[Number(section) - 1];
                        const label = t(
                          `${range}마디 · ${code}`,
                          `Bars ${range} · ${code}`,
                        );
                        return (
                          <div className="recent" key={section}>
                            <b>{label}</b>
                            <Status flag label={checkLabel(check, t)} />
                            <ListenButton
                              label={label + t(" 듣기", " · Listen")}
                              open={() => openTake(review, +section)}
                            />
                          </div>
                        );
                      })}
                    </details>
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
                              <b>{t("완성본", "Exported files")}</b>
                            </div>
                            <p title={review.delivery.export}>
                              {t(
                                `개별 WAV와 ${archiveName}`,
                                `Individual WAVs and ${archiveName}`,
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
