import { Wordmark } from "./Wordmark";
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Button } from "@astryxdesign/core/Button";
import { Theme } from "@astryxdesign/core/theme";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { ProgressBar } from "@astryxdesign/core/ProgressBar";
import { RadioList, RadioListItem } from "@astryxdesign/core/RadioList";
import { neutralTheme } from "@astryxdesign/theme-neutral/built";
import "@astryxdesign/core/reset.css";
import "@astryxdesign/core/astryx.css";
import "@astryxdesign/theme-neutral/theme.css";
import "./connect.css";

type Reply = { detected?: string[]; status?: string; detail?: string };
declare global {
  interface Window {
    bakLanguage?: "en" | "ko";
    webkit: {
      messageHandlers: {
        setup: { postMessage: (body: object) => Promise<Reply> };
      };
    };
  }
}
const agents = {
  desktop: "Claude Desktop",
  codex: "Codex",
  claude: "Claude Code",
};
const send = (action: string, clients: string[] = [], en = false) =>
  window.webkit.messageHandlers.setup.postMessage({ action, clients, en });

function Connect() {
  const [dark, toggle] = useState(
    matchMedia("(prefers-color-scheme: dark)").matches,
  );
  const [en, language] = useState(() => window.bakLanguage === "en");
  const [mode, choose] = useState("demo");
  const [detected, found] = useState<string[]>([]);
  const [clients, select] = useState<string[]>([]);
  const [reply, report] = useState<Reply>({});
  const [busy, setBusy] = useState(false);
  const [stopping, setStopping] = useState(false);
  const t = (ko: string, eng: string) => (en ? eng : ko);
  const setup = mode === "demo" || mode === "folder";
  const prompt =
    mode === "demo"
      ? t(
          "박튠 demo_decisions로 예제에서 내가 고른 두 버전을 알려 줘.",
          "Use demo_decisions to read both example choices.",
        )
      : t(
          "박튠으로 녹음 목록만 확인해 줘. 아직 편집하지 마.",
          "Use BakTune to list the WAVs. Wait before editing.",
        );
  const tasks = [
    [
      "demo",
      t("예제 선택만 AI에 연결", "Share example choices"),
      t(
        "모든 박튠 연결에서 Paper Lanterns의 선택과 다시 듣기 표시만 읽어요.",
        "All clients can only read your Paper Lanterns choices and revisit flags.",
      ),
    ],
    [
      "folder",
      t("설치 또는 녹음 폴더 변경", "Connect a recording folder"),
      t(
        "모든 연결이 지정 폴더와 하위 폴더의 WAV를 분석해요. 파일명과 측정값이 AI에 전달될 수 있어요.",
        "All clients can analyze WAVs in this folder and its subfolders. Names and measurements may reach your AI provider.",
      ),
    ],
    [
      "engine",
      t("AI 없이 오디오 엔진 준비", "Set up audio without AI"),
      t("기존 AI 설정을 유지해요.", "Keep existing client settings."),
    ],
    [
      "update",
      t("이 버전으로 업데이트", "Update to this version"),
      t(
        "녹음 폴더와 AI 설정을 유지해요.",
        "Keep the recording folder and client settings.",
      ),
    ],
    [
      "remove",
      t("박튠 연결 및 설치 파일 제거", "Disconnect and uninstall"),
      t(
        "관리하는 설치 파일만 휴지통으로 옮겨요. 작업물과 설정 백업은 남아요.",
        "Move managed installation files to Trash. Keep projects and backups.",
      ),
    ],
  ];
  useEffect(() => {
    send("detect")
      .then((r) => found(r.detected ?? []))
      .catch(() => report({ status: "failed" }));
  }, []);
  useEffect(() => {
    document.documentElement.lang = en ? "en" : "ko";
  }, [en]);
  async function run() {
    setBusy(true);
    setStopping(false);
    report({});
    try {
      report(await send(mode, setup ? clients : [], en));
    } catch {
      report({ status: "failed" });
    } finally {
      setBusy(false);
    }
  }
  const failed = reply.status === "failed";
  return (
    <Theme theme={neutralTheme} mode={dark ? "dark" : "light"}>
      <main>
        <header>
          <strong>
            <Wordmark dark={dark} /> Connect
          </strong>
          <Button
            label={dark ? t("밝게", "Light") : t("어둡게", "Dark")}
            clickAction={() => toggle(!dark)}
          />
          <Button
            label={t("English", "한국어")}
            clickAction={() => {
              language(!en);
              void send("language", [], !en).catch(() =>
                report({ status: "failed" }),
              );
            }}
          />
        </header>
        <h1>{t("박튠 설정", "Set up BakTune")}</h1>
        <p>
          {t(
            "박튠과 연결할 AI 앱을 먼저 종료하세요. 첫 설치는 약 55MB를 내려받아요. 여유 공간은 500MB 이상을 권장해요.",
            "Quit BakTune and your AI apps first. Allow about 55 MB for downloads and 500 MB of free space.",
          )}
        </p>
        <div className="layout">
          <section>
            <RadioList
              label={t("작업 선택", "Choose an action")}
              value={mode}
              isDisabled={busy}
              onChange={(key) => {
                choose(key);
                report({});
              }}
            >
              {tasks.map(([key, title]) => (
                <RadioListItem value={key} key={key} label={title} />
              ))}
            </RadioList>
          </section>
          <section>
            {setup && (
              <>
                <h2>{t("설정할 앱", "Choose clients")}</h2>
                {Object.entries(agents).map(([key, title]) => (
                  <div className="client" key={key}>
                    <CheckboxInput
                      label={title}
                      value={clients.includes(key)}
                      isDisabled={busy}
                      onChange={(on) => {
                        select(
                          on
                            ? [...clients, key]
                            : clients.filter((c) => c !== key),
                        );
                        report({});
                      }}
                    />
                    {detected.includes(key) && (
                      <small>{t("설치 감지", "Detected")}</small>
                    )}
                  </div>
                ))}
              </>
            )}
            <p>{tasks.find(([key]) => key === mode)?.[2]}</p>
          </section>
        </div>
        <footer>
          <div role="status">
            {busy ? (
              <ProgressBar
                isIndeterminate
                label={
                  stopping
                    ? t("안전하게 중단하는 중", "Stopping safely")
                    : mode === "remove"
                      ? t("설정 정리 중", "Removing settings")
                      : t(
                          "엔진 및 연결 설정 확인 중",
                          "Checking engine and client settings",
                        )
                }
              />
            ) : reply.status === "done" ? (
              <>
                <strong>
                  {setup
                    ? t(
                        "설정 저장됨 · 앱을 다시 열어 확인하세요",
                        "Settings saved · Reopen the client and ask",
                      )
                    : t("작업 완료", "Done")}
                </strong>
                {setup && <p>{prompt}</p>}
              </>
            ) : reply.status === "stopped" ? (
              t(
                "설정을 바꾸기 전에 중단했어요.",
                "Stopped before changing settings.",
              )
            ) : failed ? (
              <span role="alert">
                {t(
                  "작업을 완료하지 못했어요. 인터넷과 여유 공간을 확인하세요.",
                  "Setup failed. Check your connection and free space.",
                )}
              </span>
            ) : setup && !clients.length ? (
              t("앱을 하나 이상 선택하세요.", "Choose at least one client.")
            ) : (
              ""
            )}
            {reply.detail && (
              <details>
                <summary>{t("세부 정보", "Details")}</summary>
                <pre>{reply.detail}</pre>
              </details>
            )}
          </div>
          {busy ? (
            mode !== "remove" && (
              <Button
                label={t("중단 요청", "Request stop")}
                isDisabled={stopping}
                clickAction={async () => {
                  await send("stop");
                  setStopping(true);
                }}
              />
            )
          ) : (
            <Button
              variant={mode === "remove" ? "secondary" : "primary"}
              size="lg"
              label={
                failed
                  ? t("다시 시도", "Retry")
                  : mode === "folder"
                    ? t("폴더 선택", "Select folder")
                    : mode === "remove"
                      ? t("제거 확인", "Review removal")
                      : t("계속", "Continue")
              }
              isDisabled={setup && !clients.length}
              clickAction={run}
            />
          )}
        </footer>
      </main>
    </Theme>
  );
}
createRoot(document.getElementById("root")!).render(<Connect />);
