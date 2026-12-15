import { Languages, Moon, Sun, Settings2, CircleCheck } from "lucide-react";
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

type Reply = {
  detected?: string[];
  verified?: boolean;
  status?: string;
  detail?: string;
};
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
  codex: "ChatGPT (Codex)",
  claude: "Claude Code",
};
const send = (action: string, clients: string[] = [], en = false) =>
  window.webkit.messageHandlers.setup.postMessage({ action, clients, en });

function Connect() {
  const [dark, toggle] = useState(
    matchMedia("(prefers-color-scheme: dark)").matches,
  );
  const [en, language] = useState(() => window.bakLanguage === "en");
  const [mode, choose] = useState("folder");
  const [detected, found] = useState<string[]>([]);
  const [clients, select] = useState<string[]>([]);
  const [reply, report] = useState<Reply>({});
  const [verified, verify] = useState(false);
  const [busy, setBusy] = useState(false);
  const [stopping, setStopping] = useState(false);
  const t = (ko: string, eng: string) => (en ? eng : ko);
  const setup = mode === "demo" || mode === "folder";
  const prompt =
    mode === "demo"
      ? t(
          "박튠으로 예제 곡을 열어 줘. 내가 고른 뒤 선택을 확인해 줘.",
          "Open the BakTune example and check my choices after I listen.",
        )
      : t(
          "박튠으로 녹음 목록을 확인하고 내 곡을 열어 줘. 아직 편집하지 마.",
          "List my recordings and open my song in BakTune. Wait before editing.",
        );
  const tasks = [
    [
      "demo",
      t("예제 곡", "Example song"),
      t(
        "모든 연결을 예제 전용으로 바꿔요. 에이전트가 예제를 열고 선택을 읽을 수 있어요.",
        "All clients switch to opening the example and reading your choices only.",
      ),
    ],
    [
      "folder",
      t("내 녹음 폴더", "My recordings"),
      t(
        "모든 연결이 지정 폴더와 하위 폴더의 WAV를 분석해요. 파일명과 측정값이 AI에 전달될 수 있어요.",
        "All clients can analyze WAVs in this folder and its subfolders. Names and measurements may reach your AI provider.",
      ),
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
  const saved = setup && reply.status === "done";
  useEffect(() => {
    if (!saved || verified) return;
    let cancelled = false;
    const check = async () => {
      try {
        const result = await send("status");
        if (!cancelled && result.verified) verify(true);
      } catch {
        // A failed status check must never report a successful connection.
      }
    };
    void check();
    const interval = setInterval(check, 2500);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [saved, verified]);
  function change(key: string) {
    choose(key);
    report({});
    verify(false);
  }
  async function run() {
    verify(false);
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
            <Wordmark dark={dark} />
          </strong>
          <Button
            variant="ghost"
            icon={dark ? <Sun /> : <Moon />}
            label={dark ? t("밝게", "Light") : t("어둡게", "Dark")}
            clickAction={() => toggle(!dark)}
          />
          <Button
            variant="ghost"
            icon={<Languages />}
            label={t("English", "한국어")}
            clickAction={() => {
              language(!en);
              void send("language", [], !en).catch(() =>
                report({ status: "failed" }),
              );
            }}
          />
          <Button
            variant="ghost"
            icon={<Settings2 />}
            label={setup ? t("관리", "Manage") : t("연결 설정", "Connect")}
            isDisabled={busy}
            clickAction={() => change(setup ? "update" : "folder")}
          />
        </header>
        {saved ? (
          <section className="result" role="status">
            <CircleCheck size={32} aria-hidden />
            <h1>
              {verified
                ? t("플레이어 연결 확인", "Player connection verified")
                : t("설정을 저장했어요", "Settings saved")}
            </h1>
            {verified ? (
              <p>
                {t(
                  "이제 이 창을 닫고 AI와 작업하세요.",
                  "Close this window and keep working with your assistant.",
                )}
              </p>
            ) : (
              <>
                <p>
                  {clients
                    .map((key) => agents[key as keyof typeof agents])
                    .join(" · ")}
                </p>
                <p>
                  {t(
                    "연결한 앱을 다시 열고 새 대화에서 이렇게 요청하세요.",
                    "Reopen your app and ask in a new chat.",
                  )}
                </p>
                <blockquote>{prompt}</blockquote>
                <p>
                  {t(
                    "플레이어가 열리면 연결을 확인할 수 있어요.",
                    "Waiting for your assistant to open the player.",
                  )}
                </p>
              </>
            )}
            {reply.detail && <pre>{reply.detail}</pre>}
            <Button
              label={t("연결 설정으로", "Back to setup")}
              clickAction={() => change(mode)}
            />
          </section>
        ) : (
          <>
            <h1>
              {setup
                ? t("어떤 AI와 작업할까요?", "Which AI do you use?")
                : t("박튠 관리", "Manage BakTune")}
            </h1>
            <p>
              {setup
                ? t(
                    "연결할 Mac 앱과 플레이어를 먼저 종료하세요.",
                    "Quit the Mac apps you want to connect and the player first.",
                  )
                : t(
                    "플레이어와 연결된 AI 앱을 종료하세요.",
                    "Quit the player and all connected AI apps.",
                  )}
            </p>
            <div className={setup ? "layout" : "layout manage"}>
              {setup && (
                <section>
                  <h2>{t("이 Mac의 앱", "Apps on this Mac")}</h2>
                  {Object.entries(agents)
                    .sort(
                      ([a], [b]) =>
                        Number(detected.includes(b)) -
                        Number(detected.includes(a)),
                    )
                    .map(([key, title]) => (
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
                          <small>{t("감지됨", "Detected")}</small>
                        )}
                      </div>
                    ))}
                  <p>
                    {t(
                      "ChatGPT는 로컬 Codex 설정을 사용해요. 웹 브라우저에는 연결되지 않아요.",
                      "ChatGPT uses local Codex settings. This setup does not connect web chats.",
                    )}
                  </p>
                </section>
              )}
              <section>
                <h2>
                  {setup
                    ? t("어떤 곡을 열까요?", "Which song?")
                    : t("설치 관리", "Installation")}
                </h2>
                <RadioList
                  isLabelHidden
                  label={
                    setup ? t("작업할 곡", "Song") : t("작업 선택", "Action")
                  }
                  value={mode}
                  isDisabled={busy}
                  onChange={change}
                >
                  {(setup ? tasks.slice(0, 2) : tasks.slice(2)).map(
                    ([key, title]) => (
                      <RadioListItem value={key} key={key} label={title} />
                    ),
                  )}
                </RadioList>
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
                    <strong>{t("작업 완료", "Done")}</strong>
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
                  t("앱을 하나 이상 선택하세요.", "Select at least one app.")
                ) : setup ? (
                  t(
                    "첫 설치 시 약 55MB 다운로드 · 여유 공간 500MB 권장",
                    "First setup downloads about 55 MB. Allow 500 MB of free space.",
                  )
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
                        : mode === "demo"
                          ? t("예제로 연결", "Connect example")
                          : mode === "remove"
                            ? t("제거 확인", "Review removal")
                            : t("계속", "Continue")
                  }
                  isDisabled={setup && !clients.length}
                  clickAction={run}
                />
              )}
            </footer>
          </>
        )}
      </main>
    </Theme>
  );
}
createRoot(document.getElementById("root")!).render(<Connect />);
