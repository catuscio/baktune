import { AnalysisPacks } from "./AnalysisPacks";
import { useFeedback } from "./Feedback";
import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUpRight,
  Check,
  CloudDownload,
  Copy,
  Download,
  Terminal,
} from "lucide-react";
import { Button } from "@astryxdesign/core/Button";
import { Dialog } from "@astryxdesign/core/Dialog";
import { Theme } from "@astryxdesign/core/theme";
import { ProgressBar } from "@astryxdesign/core/ProgressBar";
import { neutralTheme } from "@astryxdesign/theme-neutral/built";
import { Wordmark } from "./Wordmark";
import { useShortcuts } from "./Shortcuts";
import { useOrbPalette, paletteOrder } from "./useOrbPalette";
import { ClientMark } from "./ClientMark";
import { ConversationProgress, type Activity } from "./ConversationProgress";
import {
  DisplayOptions,
  type DisplayPreference,
  type SettingsState,
  OrbSettings,
} from "./OrbSettings";
import { orbBackground, orbPalettes, type OrbPalette } from "./orbPalettes";
import "@astryxdesign/core/reset.css";
import "@astryxdesign/core/astryx.css";
import "@astryxdesign/theme-neutral/theme.css";
import "./controls.css";
import "./connect.css";

type Reply = {
  notices?: string;
  detected?: string[];
  repairFailed?: boolean;
  prompt?: string;
  verified?: boolean;
  progress?: Activity | null;
  status?: string;
  detail?: string;
  copied?: boolean;
  opened?: boolean;
  handoff?: "opened" | "restart" | "copy";
};
declare global {
  interface Window {
    bakReturn?: boolean;
    bakRestore?: "recent" | "idle" | "blocked";
    bakDraftOnly?: boolean;
    bakTheme?: "dark" | "light" | "system";
    bakLanguage?: "en" | "ko";
    bakOrbPalette?: OrbPalette;
    bakUpdate?: (progress: number) => void;
  }
}
const clients = { codex: "ChatGPT", desktop: "Claude" };
type Task = "connect" | "download" | "terminal" | "remove" | "update";
type SetupResult = Reply & { task?: Task; target?: string; clientKey?: string };
const send = (action: string, en: boolean, keys: string[] = [], prompt = "") =>
  window.__TAURI__.core.invoke<Reply>("setup_request", {
    action,
    clients: keys,
    en,
    prompt,
  });

function RepositoryLink({ en, disabled }: { en: boolean; disabled: boolean }) {
  const [opening, setOpening] = useState(false);
  const [failed, setFailed] = useState(false);
  const label = en ? "Open BakTune on GitHub" : "GitHub에서 박튠 보기";
  async function open() {
    if (opening || disabled) return;
    setOpening(true);
    try {
      setFailed(!(await send("repository", en)).opened);
    } catch {
      setFailed(true);
    } finally {
      setOpening(false);
    }
  }
  return (
    <div className="repository" title={label}>
      {failed && (
        <p role="alert">
          {en
            ? "Open this address in your browser"
            : "브라우저에서 직접 열어 주세요"}
          {" · "}github.com/catuscio/baktune
        </p>
      )}
      <Button
        variant="ghost"
        isIconOnly
        label={label}
        icon={<ClientMark client="github" />}
        isDisabled={disabled || opening}
        clickAction={() => void open()}
      />
    </div>
  );
}

function Notices({ en, close }: { en: boolean; close: () => void }) {
  const title = en ? "Open-source licenses" : "오픈소스 라이선스";
  const [text, setText] = useState<string>();
  useEffect(() => {
    let active = true;
    void send("notices", en)
      .then((reply) => {
        if (active) setText(reply.notices ?? "");
      })
      .catch(() => {
        if (active) setText("");
      });
    return () => {
      active = false;
    };
  }, [en]);
  return (
    <Dialog
      aria-label={title}
      isOpen={true}
      onOpenChange={(next) => {
        if (!next) close();
      }}
      width="min(716px, calc(100vw - 40px))"
      maxHeight="calc(100dvh - 40px)"
      purpose="info"
      padding={0}
    >
      <div className="pack-sheet">
        <div className="pack-heading">
          <h2>{title}</h2>
          <Button
            label={en ? "Close" : "닫기"}
            variant="ghost"
            clickAction={close}
          />
        </div>
        <pre className="license-text" tabIndex={0} aria-label={title}>
          {text === undefined
            ? en
              ? "Loading…"
              : "불러오는 중…"
            : text ||
              (en
                ? "Cannot read the bundled notices."
                : "앱에 포함된 고지를 읽을 수 없어요.")}
        </pre>
      </div>
    </Dialog>
  );
}

function Connect() {
  const [dark, toggle] = useState(
    window.bakTheme === "dark" ||
      (window.bakTheme !== "light" &&
        matchMedia("(prefers-color-scheme: dark)").matches),
  );
  const [en, language] = useState(window.bakLanguage === "en");
  const colors = useOrbPalette();
  const [manage, settings] = useState<SettingsState>(false);
  const [notices, setNotices] = useState(false);
  const [packs, setPacks] = useState<boolean>();
  const shortcuts = useShortcuts(en, settings);
  const feedbackForm = useFeedback(en, settings, true);
  const [info, setInfo] = useState<Reply>();
  const [result, report] = useState<SetupResult>({});
  const { task, target = "" } = result;
  const [busy, setBusy] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [copy, setCopy] = useState<"" | "ok" | "failed">("");
  const [verified, verify] = useState(false);
  const [activity, setActivity] = useState<Activity>();
  const [showActivity, setShowActivity] = useState(!window.bakReturn);
  const [resumeFailed, setResumeFailed] = useState(false);
  const [update, setUpdate] = useState(-1);
  useEffect(() => {
    window.bakUpdate = setUpdate;
    return () => {
      delete window.bakUpdate;
    };
  }, []);
  const [libraryError, setLibraryError] = useState(false);
  const inPlayer = !!window.bakReturn;
  function showPacks() {
    showSheet("packs");
  }
  function showSheet(sheet: "packs" | "notices") {
    if (busy || document.querySelector("dialog:modal")) return;
    // The settings menu unmounts on open. Return keyboard focus to its button.
    document
      .querySelector<HTMLButtonElement>(
        '.orb-control > button[aria-expanded="true"]',
      )
      ?.focus({ preventScroll: true });
    settings(false);
    if (sheet === "packs") setPacks(true);
    else setNotices(true);
  }
  async function library(action: "recent" | "sessions") {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setLibraryError(false);
    try {
      setLibraryError(!(await send(action, en)).opened);
    } catch {
      setLibraryError(true);
    } finally {
      setBusy(false);
      lock.current = false;
    }
  }
  const started = useRef(0);
  const lock = useRef(false);
  const t = (ko: string, eng: string) => (en ? eng : ko);

  function changeDisplay(value: DisplayPreference) {
    const switching = value === "ko" || value === "en";
    if (switching) {
      setInfo(undefined);
      setCopy("");
      language(value === "en");
    } else {
      toggle(value === "dark");
    }
    void send(
      switching ? "language" : value,
      switching ? value === "en" : en,
    ).catch(() => report({ status: "failed" }));
  }

  useEffect(() => {
    document.documentElement.lang = en ? "en" : "ko";
    let seq = 0;
    async function detect() {
      const id = ++seq;
      try {
        const next = await send("detect", en);
        if (id !== seq) return;
        setInfo(next);
      } catch {
        if (id === seq) setInfo({ status: "failed" });
      }
    }
    void detect();
    window.addEventListener("focus", detect);
    return () => {
      ++seq;
      window.removeEventListener("focus", detect);
    };
  }, [en]);
  useEffect(() => {
    // Chat may start from a copied prompt, or before setup was reopened.
    // Activity is installation-wide, so never attribute it to a named client.
    if (busy || manage || packs) return;
    let seq = 0;
    const check = async () => {
      const id = ++seq;
      try {
        const state = await send("status", en);
        if (seq !== id) return;
        const latest = state.progress;
        const next =
          latest && latest.at >= started.current ? latest : undefined;
        setActivity((prev) =>
          prev?.at === next?.at && prev?.stage === next?.stage ? prev : next,
        );
        if (!next && !window.bakReturn) setShowActivity(true);
        verify(
          Boolean(
            state.verified &&
            result.status === "done" &&
            (task === "connect" || task === "terminal"),
          ),
        );
      } catch {
        if (seq === id) {
          setActivity(undefined);
          verify(false);
        }
      }
    };
    void check();
    const timer = window.setInterval(check, 1500);
    window.addEventListener("focus", check);
    return () => {
      ++seq;
      clearInterval(timer);
      window.removeEventListener("focus", check);
    };
  }, [busy, manage, packs, task, result.status, en]);
  const run = async (kind: Task, key?: string, label = "") => {
    if (lock.current) return;
    lock.current = true;
    started.current = Date.now();
    setActivity(undefined);
    setShowActivity(true);
    // A fast reply can commit ahead of the button's transition in WebKit.
    // Always publish a result together with its action and client identity.
    const context = { task: kind, clientKey: key, target: label };
    report(context);
    verify(false);
    setCopy("");
    setBusy(true);
    try {
      const reply = await send(
        inPlayer && kind === "update" ? "check_update" : kind,
        en,
        key ? [key] : [],
      );
      report({
        ...(kind === "download"
          ? { status: reply.opened ? "download" : "failed" }
          : reply),
        ...context,
      });
      if (reply.status === "missing") setInfo(await send("detect", en));
      if (reply.status === "done") {
        setInfo((current) =>
          current?.repairFailed ? { ...current, repairFailed: false } : current,
        );
      }
    } catch {
      report({ ...context, status: "failed" });
    } finally {
      lock.current = false;
      setBusy(false);
      setStopping(false);
    }
  };
  useEffect(() => {
    if (copy !== "ok") return;
    const id = window.setTimeout(() => setCopy(""), 2000);
    return () => window.clearTimeout(id);
  }, [copy]);
  async function copyPrompt() {
    if (!info?.prompt) return;
    try {
      setCopy(
        (await send("copy", en, [], info.prompt)).copied ? "ok" : "failed",
      );
    } catch {
      setCopy("failed");
    }
  }
  function home() {
    if (lock.current) return;
    settings(false);
    setShowActivity(false);
    setResumeFailed(false);
  }
  async function resume() {
    try {
      const answer = await send("resume", en);
      setResumeFailed(!answer.opened);
    } catch {
      setResumeFailed(true);
    }
  }
  const repairFailed = info?.repairFailed && !result.status;
  const alert =
    colors.failed ||
    info?.status === "failed" ||
    result.status === "failed" ||
    repairFailed;
  const working = !busy && !repairFailed && showActivity && activity;
  const stage = working ? working.stage : undefined;
  function message() {
    if (colors.failed)
      return t(
        "오브 색상을 저장하지 못했어요. 다시 시도해 주세요.",
        "Couldn’t save the orb color. Try again.",
      );
    if (info?.status === "failed")
      return t(
        "앱을 확인하지 못했어요. 박튠을 다시 열어 주세요.",
        "Couldn’t check your apps. Reopen BakTune.",
      );
    if (repairFailed)
      return t(
        "기존 연결을 갱신하지 못했어요. 박튠을 응용 프로그램에 넣고 AI 앱을 다시 연결해 주세요.",
        "Couldn’t refresh your connection. Move BakTune to Applications and reconnect your AI app.",
      );
    if (alert && result.detail?.includes("Existing BakTune"))
      return t(
        "직접 설정한 박튠 연결을 그대로 뒀어요. AI 앱에서 기존 연결을 확인해 주세요.",
        "Your custom BakTune connection was preserved. Check it in your assistant.",
      );
    if (alert)
      return task === "download"
        ? t(
            "다운로드 페이지를 열지 못했어요. 기본 브라우저를 확인해 주세요.",
            "Couldn't open the download page. Check your default browser.",
          )
        : t(
            "설정을 완료하지 못했어요. 앱의 설치 위치와 여유 공간을 확인하고 다시 시도해 주세요.",
            "Couldn’t finish setup. Check the app location and disk space, then try again.",
          );
    if (result.status === "stopped")
      return t("연결을 중단했어요.", "Setup stopped.");
    if (result.status === "missing" || result.status === "download") {
      if (result.clientKey && info?.detected?.includes(result.clientKey))
        return "";
      return t(
        `${target} 앱을 응용 프로그램에 넣고 여기로 돌아오세요.`,
        `Install ${target} in Applications, then come back here.`,
      );
    }
    if (verified)
      return t("박튠 플레이어가 열렸어요.", "The BakTune player is open.");
    if (result.status !== "done") return "";
    if (task === "update")
      return t(
        "AI 연결을 갱신했어요. 연결한 AI 앱을 다시 여세요.",
        "Connections refreshed. Reopen your AI apps.",
      );
    if (task === "remove")
      return t(
        "연결을 해제했어요. 기존 녹음과 작업은 남아 있어요.",
        "Disconnected. Your recordings and sessions are still here.",
      );
    if (task === "terminal")
      return t(
        `${target}에서 새 세션을 열고 시작 화면의 요청을 붙여넣으세요.`,
        `Start a new ${target} session and paste the prompt from the start screen.`,
      );
    if (result.handoff === "restart")
      return t(
        `연결을 등록했어요. ${target}에서 작업을 저장하고 ⌘Q로 종료한 뒤 위 버튼을 다시 누르세요.`,
        `Registered. Save your work and quit ${target} with ⌘Q, then click its button again.`,
      );
    if (result.handoff === "copy")
      return t(
        `연결을 등록했어요. 요청을 복사해 ${target} 새 대화에 붙여 넣으세요.`,
        `Registered. Copy the request into a new ${target} chat.`,
      );
    return t(
      `${target}에서 요청을 확인하고 보내세요. 입력칸이 비어 있으면 요청을 복사해 붙여 넣으세요.`,
      `Review and send the draft in ${target}. If the message field is empty, copy and paste the request.`,
    );
  }
  const feedback = (
    <div
      className="feedback"
      role={alert ? "alert" : "status"}
      aria-live="polite"
    >
      {busy ? (
        <>
          <ProgressBar
            label={
              stopping
                ? t("중단 중", "Stopping")
                : t("박튠 준비 중", "Preparing BakTune")
            }
            isIndeterminate
          />
          {task !== "download" && (
            <Button
              label={t("취소", "Cancel")}
              variant="ghost"
              isDisabled={stopping}
              clickAction={() => {
                setStopping(true);
                void send("stop", en).catch(() => setStopping(false));
              }}
            />
          )}
        </>
      ) : (
        (manage || !working) && message()
      )}
    </div>
  );
  return (
    <Theme theme={neutralTheme} mode={dark ? "dark" : "light"}>
      {update >= 0 && (
        <section className="install-progress" role="status">
          <div>
            <ProgressBar
              label={
                update === 102
                  ? t(
                      "앱 교체 및 연결 갱신 중",
                      "Installing and refreshing connections",
                    )
                  : update === 101
                    ? t("업데이트 서명 확인 중", "Verifying update signature")
                    : t("업데이트 다운로드 중", "Downloading update") +
                      " · " +
                      update +
                      "%"
              }
              isIndeterminate={update > 100}
              value={Math.min(100, update)}
              max={100}
            />
          </div>
        </section>
      )}
      <main className="setup" inert={update >= 0}>
        <header>
          <Wordmark
            dark={dark}
            en={en}
            palette={colors.palette}
            onHome={busy ? undefined : home}
          />
          {!working && (
            <Button
              className="packs-launch"
              label={t("추가 팩 다운로드", "Download packs")}
              variant="secondary"
              icon={<CloudDownload />}
              aria-haspopup="dialog"
              isDisabled={busy}
              clickAction={showPacks}
            />
          )}
          <OrbSettings
            state={manage}
            palette={colors.palette}
            covered={feedbackForm.open || shortcuts.open || packs || notices}
            mode={
              !stage
                ? "compact"
                : stage === "interrupted" || stage === "comparison_stopped"
                  ? "interrupted"
                  : "ready"
            }
            working={
              busy ||
              !info ||
              colors.saving ||
              stage === "tempo" ||
              stage === "analyzing" ||
              stage === "preparing"
            }
            label={t("설정", "Settings")}
            closeLabel={t("돌아가기", "Back")}
            disabled={busy}
            onChange={settings}
          >
            <section className="launch settings-panel">
              <h2>{t("설정", "Settings")}</h2>
              <div className="manage-row">
                <strong>{t("화면과 조작", "Display & controls")}</strong>
                <DisplayOptions
                  dark={dark}
                  en={en}
                  disabled={busy}
                  onChange={changeDisplay}
                  feedback={feedbackForm.button}
                  onShortcuts={shortcuts.show}
                />
              </div>
              <div className="manage-row">
                <strong id="orb-label">{t("오브 색상", "Orb color")}</strong>
                <div
                  className="orb-choices"
                  role="group"
                  aria-labelledby="orb-label"
                >
                  {paletteOrder.map((key) => {
                    const { ko, en } = orbPalettes[key];
                    return (
                      <Button
                        key={key}
                        label={t(ko, en)}
                        variant="ghost"
                        aria-pressed={key === colors.palette}
                        isDisabled={busy}
                        onClick={() => void colors.choose(key)}
                      >
                        <span className="orb-choice">
                          <span
                            aria-hidden="true"
                            style={{ background: orbBackground(key) }}
                          />
                          {t(ko, en)}
                        </span>
                      </Button>
                    );
                  })}
                </div>
              </div>
              <div className="packs-settings">
                <Button
                  label={t("선택 분석 팩", "Optional analysis packs")}
                  icon={<CloudDownload />}
                  variant="ghost"
                  aria-haspopup="dialog"
                  isDisabled={busy}
                  clickAction={showPacks}
                />
              </div>
              <div className="manage-row">
                <strong>{t("터미널 연결", "Terminal connections")}</strong>
                <div className="terminal">
                  {(
                    [
                      ["codex", "Codex CLI"],
                      ["claude", "Claude Code"],
                    ] as const
                  ).map(([key, name]) => (
                    <Button
                      key={key}
                      icon={<Terminal />}
                      label={t(`${name} 연결`, `Connect ${name}`)}
                      variant="ghost"
                      isDisabled={busy}
                      onClick={() => void run("terminal", key, name)}
                    />
                  ))}
                </div>
              </div>
              {(["update", "remove"] as const).map((key) => (
                <div className="manage-row" key={key}>
                  <div>
                    <strong>
                      {key === "update"
                        ? inPlayer
                          ? t("앱 업데이트", "App updates")
                          : t("AI 연결", "AI connections")
                        : t(
                            "연결 및 설치 파일 제거",
                            "Disconnect and uninstall",
                          )}
                    </strong>
                    <p>
                      {key === "update"
                        ? inPlayer
                          ? window.bakRestore === "blocked"
                            ? t(
                                "진행 중인 작업을 마치고 저장한 뒤 홈으로 돌아오세요.",
                                "Finish and save your work, then return home.",
                              )
                            : t(
                                "새 버전을 설치하면 저장한 작업을 다시 열어요.",
                                "After installation, BakTune reopens and resumes your saved session.",
                              )
                          : t(
                              "설치된 박튠에 맞춰 연결만 갱신해요. 앱 버전은 그대로예요.",
                              "Refresh connections without changing the app version.",
                            )
                        : inPlayer
                          ? t(
                              "제거하려면 플레이어를 종료하고 박튠을 다시 여세요.",
                              "Quit the player and reopen BakTune to uninstall.",
                            )
                          : t(
                              "프로젝트와 승인 기록은 남겨요. 분석 팩은 끄고 파일은 보관해요.",
                              "Keep sessions and choices. Analysis packs stay installed and are turned off.",
                            )}
                    </p>
                  </div>
                  <Button
                    variant="secondary"
                    label={
                      key === "update"
                        ? inPlayer
                          ? t("앱 업데이트 확인", "Check for updates")
                          : t("AI 연결 갱신", "Refresh AI connections")
                        : t("제거…", "Remove…")
                    }
                    isDisabled={
                      busy ||
                      (inPlayer &&
                        (key === "remove" ||
                          !window.bakRestore ||
                          window.bakRestore === "blocked"))
                    }
                    onClick={() => void run(key)}
                  />
                </div>
              ))}
              <Button
                variant="ghost"
                label={t("오픈소스 라이선스", "Open-source licenses")}
                isDisabled={busy}
                aria-haspopup="dialog"
                clickAction={() => showSheet("notices")}
              />
              {manage && feedback}
            </section>
          </OrbSettings>
        </header>
        <section className="launch start" inert={!!manage}>
          {working ? (
            <ConversationProgress stage={working.stage} t={t} back={home} />
          ) : (
            <>
              <h1>
                {t(
                  "어디서 작업을 시작할까요?",
                  "Where would you like to start?",
                )}
              </h1>
              <div className="request">
                <blockquote>
                  {info?.prompt
                    ?.split(/ (?=연결이 안 되면|If BakTune)/)
                    .map((sentence, i) => (
                      <span key={sentence}>
                        {i > 0 ? " " : ""}
                        {sentence}
                      </span>
                    ))}
                </blockquote>
                <Button
                  label={
                    copy === "ok"
                      ? t("복사됨", "Copied")
                      : t("요청 복사", "Copy request")
                  }
                  isIconOnly
                  icon={copy === "ok" ? <Check /> : <Copy />}
                  variant="ghost"
                  size="sm"
                  isDisabled={!info?.prompt}
                  clickAction={() => void copyPrompt()}
                />
              </div>
              {copy === "failed" && (
                <p role="alert">
                  {t(
                    "문장을 드래그하고 ⌘C로 복사해 주세요.",
                    "Select the text and press ⌘C to copy it.",
                  )}
                </p>
              )}
              <div className="clients">
                {(["codex", "desktop"] as const).map((key) => {
                  const name = clients[key];
                  const installed = info?.detected?.includes(key);
                  const label = installed
                    ? t(`${name}로 시작하기`, `Start with ${name}`)
                    : t(`${name} Mac 앱 받기`, `Download ${name} for Mac`);
                  return (
                    <Button
                      key={key}
                      variant="secondary"
                      size="lg"
                      width="100%"
                      icon={<ClientMark client={key} />}
                      endContent={installed ? <ArrowUpRight /> : <Download />}
                      label={info?.detected ? label : name}
                      isDisabled={busy || !info?.detected}
                      onClick={() =>
                        void run(installed ? "connect" : "download", key, name)
                      }
                    />
                  );
                })}
              </div>
              <p className="caption">
                {t(
                  "또는 위 요청을 복사해 원하는 AI에 붙여넣으세요.",
                  "Or copy the prompt above and paste it into your favorite agent.",
                )}
              </p>
              {!window.bakReturn && (
                <>
                  <div className="session-launch">
                    <Button
                      variant="secondary"
                      label={t("최근 작업 이어하기", "Resume latest")}
                      isDisabled={busy}
                      onClick={() => void library("recent")}
                    />
                    <Button
                      variant="ghost"
                      label={t("프로젝트 열기", "Open project")}
                      isDisabled={busy}
                      onClick={() => void library("sessions")}
                    />
                  </div>
                  {libraryError && (
                    <p role="status">
                      {t(
                        "먼저 AI 앱을 연결해 주세요. 이미 연결했다면 설정에서 AI 연결 갱신을 선택하세요.",
                        "Connect an AI app first. If already connected, choose Refresh AI connections in Settings.",
                      )}
                    </p>
                  )}
                </>
              )}
              {window.bakReturn && (
                <Button
                  variant="secondary"
                  label={t("이어서 작업하기", "Resume session")}
                  isDisabled={busy}
                  clickAction={() => void resume()}
                />
              )}
              {resumeFailed && (
                <p role="status">
                  {t(
                    "플레이어를 찾을 수 없어요. AI 대화에서 다시 열어 주세요.",
                    "Reopen the player from your AI conversation.",
                  )}
                </p>
              )}
              {activity && (
                <Button
                  variant="ghost"
                  label={t("작업 현황 보기", "View session progress")}
                  clickAction={() => setShowActivity(true)}
                />
              )}
            </>
          )}
        </section>
        {!working && (
          <footer className="start-footer" inert={!!manage}>
            {!manage && feedback}
            <RepositoryLink en={en} disabled={busy} />
          </footer>
        )}
      </main>
      {notices && <Notices en={en} close={() => setNotices(false)} />}
      {packs !== undefined && (
        <AnalysisPacks en={en} open={packs} close={() => setPacks(false)} />
      )}
      {shortcuts.dialog}
      {feedbackForm.dialog}
    </Theme>
  );
}

function FeedbackDraft() {
  const en = window.bakLanguage === "en";
  const dark =
    window.bakTheme === "dark" ||
    (window.bakTheme !== "light" &&
      matchMedia("(prefers-color-scheme: dark)").matches);
  const [, settings] = useState<false>(false);
  const feedback = useFeedback(en, settings, true);
  const opened = useRef(false);
  useEffect(() => {
    if (feedback.open) opened.current = true;
    else if (opened.current)
      void window.__TAURI__.core.invoke("dismiss_feedback", {});
  }, [feedback.open]);
  return (
    <Theme theme={neutralTheme} mode={dark ? "dark" : "light"}>
      {!feedback.open && (
        <main>
          <section className="launch start" style={{ gridRow: 2 }}>
            <h1>{en ? "Review feedback" : "피드백 확인"}</h1>
            <Button
              variant="secondary"
              label={en ? "Close" : "닫기"}
              clickAction={() =>
                void window.__TAURI__.core.invoke("dismiss_feedback", {})
              }
            />
          </section>
        </main>
      )}
      {feedback.dialog}
    </Theme>
  );
}

createRoot(document.getElementById("root")!).render(
  window.bakDraftOnly ? <FeedbackDraft /> : <Connect />,
);
