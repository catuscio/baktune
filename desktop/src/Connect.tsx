import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUpRight,
  Check,
  Copy,
  Download,
  Languages,
  Moon,
  Settings,
  X,
  Sun,
  Terminal,
} from "lucide-react";
import { Button } from "@astryxdesign/core/Button";
import { Theme } from "@astryxdesign/core/theme";
import { ProgressBar } from "@astryxdesign/core/ProgressBar";
import { neutralTheme } from "@astryxdesign/theme-neutral/built";
import black from "../../assets/brand/symbol-black.svg";
import white from "../../assets/brand/symbol-white.svg";
import { ClientMark } from "./ClientMark";
import "@astryxdesign/core/reset.css";
import "@astryxdesign/core/astryx.css";
import "@astryxdesign/theme-neutral/theme.css";
import "./controls.css";
import "./connect.css";

type Reply = {
  detected?: string[];
  prompt?: string;
  verified?: boolean;
  status?: string;
  detail?: string;
  copied?: boolean;
  opened?: boolean;
  handoff?: "opened" | "restart" | "copy";
};
declare global {
  interface Window {
    bakTheme?: "dark" | "light" | "system";
    bakLanguage?: "en" | "ko";
  }
}
const clients = { codex: "ChatGPT", desktop: "Claude" };
type Task = "connect" | "download" | "terminal" | "remove" | "update";
const send = (action: string, en: boolean, keys: string[] = [], prompt = "") =>
  window.__TAURI__.core.invoke<Reply>("setup_request", {
    action,
    clients: keys,
    en,
    prompt,
  });

function Connect() {
  const [dark, toggle] = useState(
    window.bakTheme === "dark" ||
      (window.bakTheme !== "light" &&
        matchMedia("(prefers-color-scheme: dark)").matches),
  );
  const [en, language] = useState(window.bakLanguage === "en");
  const [manage, settings] = useState(false);
  const [info, setInfo] = useState<Reply>();
  const [result, report] = useState<Reply>({});
  const [target, setTarget] = useState("");
  const [task, setTask] = useState<Task>();
  const [busy, setBusy] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [copy, setCopy] = useState<"" | "ok" | "failed">("");
  const [verified, verify] = useState(false);
  const lock = useRef(false);
  const t = (ko: string, eng: string) => (en ? eng : ko);

  useEffect(() => {
    document.documentElement.lang = en ? "en" : "ko";
    let seq = 0;
    async function detect() {
      const id = ++seq;
      try {
        const next = await send("detect", en);
        if (id === seq) setInfo(next);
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
    if (
      result.status !== "done" ||
      verified ||
      (task !== "connect" && task !== "terminal")
    )
      return;
    let off = false;
    const check = async () => {
      try {
        if ((await send("status", en)).verified && !off) verify(true);
      } catch {
        /* Disconnect is not a successful launch. */
      }
    };
    void check();
    const timer = window.setInterval(check, 2500);
    return () => {
      off = true;
      clearInterval(timer);
    };
  }, [result, task, en, verified]);
  const reset = () => {
    report({});
    verify(false);
    setCopy("");
    setTask(undefined);
  };
  const run = async (kind: Task, key?: string, label = "") => {
    if (lock.current) return;
    lock.current = true;
    reset();
    setBusy(true);
    setTarget(label);
    setTask(kind);
    try {
      const reply = await send(kind, en, key ? [key] : []);
      report(
        kind === "download"
          ? { status: reply.opened ? "download" : "failed" }
          : reply,
      );
      if (reply.status === "missing") setInfo(await send("detect", en));
    } catch {
      report({ status: "failed" });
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
  useEffect(() => {
    if (!manage || busy) return;
    const close = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") {
        report({});
        setTask(undefined);
        settings(false);
      }
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [manage, busy]);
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
  const alert = info?.status === "failed" || result.status === "failed";
  function message() {
    if (info?.status === "failed")
      return t(
        "앱을 확인하지 못했어요. 박튠을 다시 열어 주세요.",
        "Couldn’t check your apps. Reopen BakTune.",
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
            "설정을 완료하지 못했어요. 인터넷과 여유 공간을 확인하고 다시 시도해 주세요.",
            "Couldn’t finish setup. Check your connection and disk space, then try again.",
          );
    if (result.status === "stopped")
      return t("연결을 중단했어요.", "Setup stopped.");
    if (result.status === "missing" || result.status === "download") {
      if (
        info?.detected?.some(
          (key) => clients[key as keyof typeof clients] === target,
        )
      )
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
        "업데이트했어요. 연결한 AI 앱을 다시 여세요.",
        "Updated. Reopen your connected assistants.",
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
  return (
    <Theme theme={neutralTheme} mode={dark ? "dark" : "light"}>
      <main className="setup">
        <header>
          <img
            src={dark ? white : black}
            width={48}
            height={48}
            alt="BakTune"
          />
          <Button
            variant="ghost"
            icon={manage ? <X /> : <Settings />}
            isIconOnly
            label={manage ? t("돌아가기", "Back") : t("설정", "Settings")}
            isDisabled={busy}
            clickAction={() => {
              reset();
              settings(!manage);
            }}
          />
        </header>
        <section className={manage ? "launch" : "launch start"}>
          {manage ? (
            <>
              <h1>{t("설정", "Settings")}</h1>
              <div className="manage-row">
                <strong>{t("화면과 언어", "Appearance and language")}</strong>
                <div className="preferences">
                  <Button
                    variant="ghost"
                    icon={dark ? <Sun /> : <Moon />}
                    label={
                      dark
                        ? t("라이트 모드", "Light mode")
                        : t("다크 모드", "Dark mode")
                    }
                    isDisabled={busy}
                    clickAction={() => {
                      toggle(!dark);
                      void send(dark ? "light" : "dark", en).catch(() =>
                        report({ status: "failed" }),
                      );
                    }}
                  />
                  <Button
                    variant="ghost"
                    icon={<Languages />}
                    label={t("English", "한국어")}
                    isDisabled={busy}
                    clickAction={() => {
                      setInfo(undefined);
                      setCopy("");
                      language(!en);
                      void send("language", !en).catch(() =>
                        report({ status: "failed" }),
                      );
                    }}
                  />
                </div>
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
                      clickAction={() => void run("terminal", key, name)}
                    />
                  ))}
                </div>
              </div>
              {(["update", "remove"] as const).map((key) => (
                <div className="manage-row" key={key}>
                  <div>
                    <strong>
                      {key === "update"
                        ? t("박튠 업데이트", "Update BakTune")
                        : t(
                            "연결 및 설치 파일 제거",
                            "Disconnect and uninstall",
                          )}
                    </strong>
                    <p>
                      {key === "update"
                        ? t(
                            "사용 중인 AI 설정을 유지해요.",
                            "Keep your current assistant settings.",
                          )
                        : t(
                            "프로젝트와 승인 기록은 남겨요.",
                            "Keep your sessions and choices.",
                          )}
                    </p>
                  </div>
                  <Button
                    variant="secondary"
                    label={
                      key === "update"
                        ? t("이 버전으로 업데이트", "Update to this version")
                        : t("제거 확인", "Review removal")
                    }
                    isDisabled={busy}
                    clickAction={() => void run(key)}
                  />
                </div>
              ))}
            </>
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
                      clickAction={() =>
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
            </>
          )}
        </section>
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
            message()
          )}
        </div>
      </main>
    </Theme>
  );
}

createRoot(document.getElementById("root")!).render(<Connect />);
