import { useEffect, useState, useRef } from "react";
import { Button } from "@astryxdesign/core/Button";
import { sha256 } from "@noble/hashes/sha2.js";
import "./songs.css";

type Obj = Record<string, any>;
type Track = {
  name: string;
  id: string;
  role: string;
  rate: number;
  channels: number;
  format: string;
  eligible: boolean;
  status?: string;
  error?: string;
};
type Section = {
  first: number;
  last: number;
  bar: number;
  beat: number;
  ms: number;
};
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
  const result = await invoke<Obj>("engine", { request: { ...args, action } });
  if (result.error) throw Error(result.error);
  return result;
};
const size = (n: number) =>
  new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 }).format(
    n / 1048576,
  ) + " MiB";
const roles: Record<string, string> = {
  kick: "킥",
  snare: "스네어",
  bottom: "스네어 하단",
  hat: "하이햇",
  tom: "탐",
  oh: "오버헤드",
  bass: "베이스",
  rhythm: "리듬 기타",
  lead: "리드 기타",
  vocal: "보컬",
  other: "기타 트랙",
  skip: "제외",
};
const defaults = { first: 1, last: 2, bar: 1, beat: 4, ms: -20 };
const key = "bak.recent.v1";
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
export function Songs({ active, show, locale, t }: Props) {
  const [items, remember] = useState(recent);
  const [folder, setFolder] = useState("");
  const [tracks, setTracks] = useState<Track[]>([]);
  const [mics, setMics] = useState<string[]>([]);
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
  const [shared, share] = useState("");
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
              "BakTune Connect에서 설치를 마친 뒤 다시 시도하세요.",
              "Run BakTune Connect first, then retry.",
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
      }
    });
  }
  useEffect(() => {
    window.acceptFolder = (p) => {
      if (!active && !busy) void browse(p);
    };
    return () => {
      delete window.acceptFolder;
    };
  }, [active, busy]);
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
          downbeat_sec: 0,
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
      label: (i: number, k: string) => current.labels?.[i]?.[k] || k,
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
      select("storage");
      if (action !== "storage") await api(action, { ...args, project: path });
      setStorage(await api("storage", { project: path }));
      select("storage");
    });
  async function connect() {
    const token = uid();
    await api("share", {
      summary: {
        id: project!.id,
        token,
        name: project!.name,
        bpm: project!.bpm,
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
    note(
      t(
        "AI에게 current_project를 호출해 달라고 하세요.",
        "Ask your AI to call current_project.",
      ),
    );
  }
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
          {busy}…{" "}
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
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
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
  if (!active)
    return (
      <div className="workspace">
        <div className="line">
          <h1>{t("내 작업", "My sessions")}</h1>
          {btn(
            t("녹음 또는 작업 열기", "Open recording or project"),
            () => browse(),
            true,
          )}
        </div>
        {msg}
        <p>
          {t(
            "WAV 폴더나 .baktune 작업을 이 창에 끌어 놓아도 돼요.",
            "Drop a WAV folder or .baktune session here.",
          )}
        </p>
        {items.map((e) => (
          <div className="line recent" key={e.path}>
            <b>{e.name}</b>
            <span>
              {e.pending != null
                ? e.pending
                  ? t("미결 ", "Pending ") + e.pending
                  : "✓"
                : ""}
            </span>
            {btn(t("이어서 듣기", "Resume"), () => browse(e.path))}
          </div>
        ))}
      </div>
    );
  return (
    <div className="workspace">
      <div className="line">
        {btn(t("‹ 곡 목록", "‹ Sessions"), () => {
          clear();
          show(false);
        })}
        <h2>{project?.name || t("녹음 불러오기", "Import tracks")}</h2>
        <p>
          {project
            ? project.bpm + " BPM · 4/4"
            : t("1마디 시작 = 파일 시작", "Bar one starts at sample zero")}
        </p>
      </div>
      {msg}
      {!project ? (
        <>
          <div className="line">
            <label>
              BPM{" "}
              <input
                type="number"
                min="30"
                max="300"
                value={bpm}
                onChange={(e) => setBpm(+e.target.value)}
              />
            </label>
            <label>
              {t("기준", "Reference")}{" "}
              <select value={ref} onChange={(e) => setRef(e.target.value)}>
                <option value="">{t("박자 눈금", "Grid")}</option>
                {tracks
                  .filter((x) => ["lead", "rhythm", "bass"].includes(x.role))
                  .map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              <input
                type="checkbox"
                checked={embed}
                onChange={(e) => setEmbed(e.target.checked)}
              />{" "}
              {t("원본 포함", "Copy sources")}
            </label>
          </div>
          <p>
            {t(
              "같은 연주를 녹음한 드럼 마이크만 체크하세요. 반주는 체크하지 않아도 들려요.",
              "Check only mics from one drum take. Keep backing tracks unchecked.",
            )}
          </p>
          {tracks.map((x) => (
            <div className="line track" key={x.id}>
              <label>
                <input
                  type="checkbox"
                  disabled={
                    !x.eligible ||
                    ["skip", "rhythm", "lead", "bass", "vocal"].includes(x.role)
                  }
                  checked={mics.includes(x.id)}
                  onChange={(e) =>
                    setMics(
                      e.target.checked
                        ? [...mics, x.id]
                        : mics.filter((i) => i !== x.id),
                    )
                  }
                />{" "}
                {x.name}
              </label>
              <p>
                {x.error ||
                  x.format + " · " + x.rate + " Hz · " + x.channels + "ch"}
              </p>
              <select
                aria-label={x.name}
                value={x.role}
                onChange={(e) => {
                  const role = e.target.value;
                  setTracks(tracks.map((y) => (y === x ? { ...x, role } : y)));
                  if (
                    ["skip", "rhythm", "lead", "bass", "vocal"].includes(role)
                  )
                    setMics(mics.filter((i) => i !== x.id));
                  if (
                    !["lead", "rhythm", "bass"].includes(role) &&
                    ref === x.id
                  )
                    setRef("");
                }}
              >
                {Object.entries(roles).map(([id, name]) => (
                  <option key={id} value={id}>
                    {t(name, id)}
                  </option>
                ))}
              </select>
            </div>
          ))}
          <div className="line">
            <p>
              {mics.length}
              {t(
                "개 선택 · 모노 PCM24 드럼 2~32개",
                " selected · 2–32 mono PCM24 drum mics",
              )}
            </p>
            {btn(
              t("작업 저장", "Save project"),
              create,
              true,
              mics.length < 2 || mics.length > 32,
            )}
          </div>
        </>
      ) : !project.ready ? (
        <>
          <p>
            {t(
              "원본이 이동했거나 달라졌어요. 동일한 파일을 다시 지정하세요.",
              "Find the matching original files.",
            )}
          </p>
          {project.tracks
            .filter((x: Track) => x.status !== "ok")
            .map((x: Track) => (
              <div key={x.id} className="line">
                {x.name}
                {btn(t("원본 위치 찾기", "Locate"), () =>
                  run(t("원본 대조 중", "Matching"), async () => {
                    const file = await pick("wav");
                    if (file)
                      await load(
                        await api("relink", {
                          project: path,
                          id: x.id,
                          path: file,
                          revision: project.revision,
                        }),
                      );
                  }),
                )}
              </div>
            ))}
        </>
      ) : (
        <>
          <div className="line tabs">
            {btn(
              t("비교", "Compare"),
              () => select("compare"),
              tab === "compare",
            )}
            {btn(
              t("분석", "Analysis"),
              () => (analysis ? select("analysis") : analyze()),
              tab === "analysis",
            )}
            {btn(t("AI 연결", "AI"), () => select("ai"), tab === "ai")}
            {btn(t("저장 공간", "Storage"), () => stored(), tab === "storage")}
            {btn(
              t("내보내기", "Export"),
              () => select("export"),
              tab === "export",
              !review,
            )}
          </div>
          {tab === "compare" && (
            <>
              {review && (
                <div className="panel">
                  <div className="line">
                    <b>
                      {t("버전", "Version")}{" "}
                      <select
                        value={review.review}
                        onChange={(e) => {
                          const review = e.target.value;
                          void run(t("버전 확인 중", "Opening"), async () =>
                            setReview(
                              await api("song_open", { project: path, review }),
                            ),
                          );
                        }}
                      >
                        {project.versions.map((v: string, i: number) => (
                          <option key={v} value={v}>
                            {i + 1}
                          </option>
                        ))}
                      </select>
                    </b>
                    {btn(
                      t("이어서 듣기", "Resume"),
                      () => openTake(review, review.last),
                      true,
                    )}
                  </div>
                  {Object.entries<Obj | null>(review.saved).map(([i, r]) => (
                    <div className="line" key={i}>
                      <span>
                        {review.player.ranges[+i - 1]}
                        {t("마디", " bars")}
                      </span>
                      <span>
                        {r?.flag
                          ? t("다시 듣기", "Revisit")
                          : r?.approved
                            ? "✓ " +
                              r.approved +
                              " " +
                              review.labels?.[i]?.[r.approved]
                            : t("미선택", "Pending")}
                      </span>
                      {btn(t("듣기", "Listen"), () => openTake(review, +i))}
                    </div>
                  ))}
                </div>
              )}
              <h3>{t("새 비교안", "New comparison")}</h3>
              <p>
                {t(
                  "한 구간에 한 타격을 지정하세요. 음수는 앞당기고 양수는 늦춰요. 원본과 전체·절반 이동을 함께 들어요.",
                  "One hit per range. Negative moves earlier. Compare the original, full and half shifts.",
                )}
              </p>
              {chart && (
                <details>
                  <summary>
                    {t(
                      "AI가 제안한 원래 이동량",
                      "AI proposal · original offsets",
                    )}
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
                <div className="line shifts" key={i}>
                  {(Object.keys(defaults) as (keyof Section)[]).map((k, j) => (
                    <label key={k}>
                      {t(
                        ["첫 마디", "끝 마디", "대상 마디", "박", "이동 ms"][j],
                        k,
                      )}
                      <input
                        type="number"
                        step={k === "beat" ? "any" : 1}
                        value={row[k]}
                        onChange={(e) =>
                          setRows(
                            rows.map((r, n) =>
                              n === i ? { ...r, [k]: +e.target.value } : r,
                            ),
                          )
                        }
                      />
                    </label>
                  ))}
                  {btn(
                    t("빼기", "Remove"),
                    () => setRows(rows.filter((x) => x !== row)),
                    false,
                    rows.length === 1,
                  )}
                </div>
              ))}
              <div className="line">
                {btn(t("+ 구간", "+ Range"), () => {
                  const first = rows[rows.length - 1].last + 1;
                  setRows([
                    ...rows,
                    { ...defaults, first, last: first + 1, bar: first },
                  ]);
                })}
                {btn(t("비교본 만들기", "Prepare takes"), compare, true)}
              </div>
            </>
          )}
          {tab === "analysis" && analysis && (
            <>
              <div className="line">
                <h3>
                  {analysis.cached
                    ? t("저장한 분석", "Cached analysis")
                    : t("타이밍 후보", "Timing candidates")}
                </h3>
                {btn(t("다시 확인", "Recheck"), analyze)}
              </div>
              <p>
                {t(
                  "눈금 기준 추정치예요. 실제 연주 의도를 확인하세요.",
                  "Estimated grid deviations. Check the intended phrasing.",
                )}
              </p>
              {analysis.candidates.map((c: Obj, i: number) => (
                <div key={i} className="line track">
                  <b>
                    {c.bar}
                    {t("마디", " bar")} · {c.beat} {c.sub}
                  </b>
                  <span>
                    {c.source} {c.ms} ms
                  </span>
                  {(["rhythm", "lead", "bass"] as const).map(
                    (role) =>
                      c[role] !== "" &&
                      c[role] != null && (
                        <span key={role}>
                          {t(roles[role], role)} {c[role]} ms
                        </span>
                      ),
                  )}
                  {c.flags && (
                    <small>
                      {t("직접 확인", "Check phrasing")} · {c.flags}
                    </small>
                  )}
                  {btn(t("비교안에 담기", "Use in comparison"), () => {
                    setChart("");
                    const role = project.tracks.find(
                      (x: Track) => x.id === project.reference,
                    )?.role;
                    const matched =
                      ["rhythm", "lead", "bass"].includes(role) &&
                      c[role] !== "" &&
                      c[role] != null;
                    const delta = matched ? Number(c[role]) : c.ms;
                    setRows([
                      {
                        first: c.bar,
                        last: c.bar,
                        bar: c.bar,
                        beat:
                          +c.beat +
                          Math.max(0, ["1", "e", "&", "a"].indexOf(c.sub)) *
                            0.25,
                        ms: Math.max(-50, Math.min(50, -Math.round(delta))),
                      },
                    ]);
                    note(
                      (!matched ? t("눈금", "Grid") : t(roles[role], role)) +
                        " · " +
                        delta +
                        " ms",
                    );
                    select("compare");
                  })}
                </div>
              ))}
            </>
          )}
          {tab === "storage" &&
            !storage &&
            !busy &&
            btn(t("기본 캐시 위치 복원", "Reset cache location"), () =>
              stored("cache_location", { folder: null }),
            )}
          {tab === "storage" && storage && (
            <>
              <p>
                {t("작업", "Project")} {size(storage.project_bytes)} ·{" "}
                {t("참조 원본", "Referenced")} {size(storage.reference_bytes)} ·{" "}
                {t("캐시", "Cache")} {size(storage.cache_bytes)} ·{" "}
                {t("남은 공간", "Free")} {size(storage.free_bytes)}
              </p>
              <div className="line">
                {btn(t("기본 캐시 위치 복원", "Reset cache location"), () =>
                  stored("cache_location", { folder: null }),
                )}
                {btn(t("캐시 위치 변경", "Move future cache"), async () => {
                  const folder = await pick("folder");
                  if (folder) await stored("cache_location", { folder });
                })}
                {btn(
                  t("재생성 가능한 캐시 정리", "Clear rebuildable cache") +
                    " " +
                    size(storage.reclaimable_bytes),
                  () => stored("clean"),
                  false,
                  !storage.reclaimable_bytes,
                )}
              </div>
            </>
          )}
          {tab === "ai" && (
            <>
              <p>
                {t(
                  "연결한 AI에 이 곡의 이름, 트랙명, 역할, 분석 수치와 현재 선택을 공유해요. 이 화면에서 시작하는 분석·비교·출력 작업의 조회와 취소도 허용해요. 선택을 바꾸면 다시 공유하세요.",
                  "Share this snapshot of names, roles, measurements and choices with connected clients. Clients may check and cancel jobs started here. Share again after changes.",
                )}
              </p>
              <div className="line">
                {btn(
                  t("현재 상태 공유", "Share snapshot"),
                  () => run(t("공유 중", "Sharing"), connect),
                  true,
                )}
                {btn(t("연결 확인과 제안 받기", "Check for proposals"), () =>
                  run(t("확인 중", "Checking"), async () => {
                    const { reply } = await api("inbox");
                    if (!shared || reply?.token !== shared)
                      throw Error(
                        t(
                          "상태를 공유하고 AI에게 current_project를 요청하세요.",
                          "Share first and ask your AI for current_project.",
                        ),
                      );
                    if (reply.sections) {
                      setRows(reply.sections);
                      setChart(reply.view || "");
                      select("compare");
                    }
                    note(t("✓ 도구 호출 확인", "✓ Tool call confirmed"));
                  }),
                )}
                {btn(t("공유 중단", "Stop sharing"), () =>
                  run(t("해제 중", "Disconnecting"), async () => {
                    await api("unshare");
                    share("");
                    note(t("공유를 중단했어요.", "Sharing stopped."));
                  }),
                )}
              </div>
            </>
          )}
          {tab === "export" && review && (
            <>
              <h3>
                {review.channels}
                {t("채널 · 약 ", " channels · about ")}
                {size(review.estimatedBytes)}
              </h3>
              <p>{review.directory}</p>
              {!review.complete ? (
                <p>
                  {t(
                    "미선택·다시 듣기 구간을 먼저 확인하세요.",
                    "Resolve all choices and revisit flags first.",
                  )}
                </p>
              ) : (
                <div className="line">
                  {btn(t("저장 위치 선택", "Choose folder"), () =>
                    deliver(true),
                  )}
                  {btn(
                    t("작업 폴더에 출력", "Export in project"),
                    () => deliver(false),
                    true,
                  )}
                </div>
              )}
              {review.delivery && (
                <div className="line">
                  <b>{t("✓ 검증 완료", "✓ Verified")}</b>
                  {btn(t("폴더 열기", "Show folder"), () =>
                    invoke("reveal", { folder: review.delivery.export }),
                  )}
                  {btn(t("완성본 듣기", "Listen to final"), () =>
                    openTake(review.delivery),
                  )}
                </div>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
