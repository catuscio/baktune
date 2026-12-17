import { Languages, Moon, Sun, Settings2, Check, Copy } from "lucide-react";
import { Wordmark } from "./Wordmark";
import { useEffect, useRef, useState } from "react";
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
  song?: string;
  count?: number;
  issue?: "scope" | "empty" | "changed" | "invalid" | "unreadable";
  analysisOnly?: boolean;
  copied?: boolean;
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
const send = (
  action: string,
  clients: string[] = [],
  en = false,
  prompt = "",
) =>
  window.webkit.messageHandlers.setup.postMessage({
    action,
    clients,
    en,
    prompt,
  });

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
  const [copy, setCopy] = useState<"" | "done" | "failed">("");
  const resultTitle = useRef<HTMLHeadingElement>(null);
  const t = (ko: string, eng: string) => (en ? eng : ko);
  const setup = mode === "demo" || mode === "folder";
  const hints = {
    desktop: t(
      "Mac 앱에서 새 대화를 여세요.",
      "Start a new chat in the Mac app.",
    ),
    codex: t(
      "이 Mac의 Codex나 로컬 Codex 도구를 지원하는 ChatGPT를 쓰세요.",
      "Use Codex on this Mac, or ChatGPT if it supports local Codex tools.",
    ),
    claude: t(
      "터미널에서 새 세션을 여세요.",
      "Start a new session in Terminal.",
    ),
  };
  const issues = {
    scope: t(
      "한 곡의 WAV만 모은 폴더를 선택하세요. 홈 폴더나 프로그램은 쓸 수 없어요.",
      "Choose a folder for just one song, outside your apps and BakTune settings.",
    ),
    empty: t(
      "WAV가 없어요. 트랙을 WAV로 내보낸 폴더를 선택하세요.",
      "No WAV files found. Choose the folder where you exported your tracks as WAVs.",
    ),
    changed: t(
      "설치 중에 폴더가 바뀌었어요. 원래 폴더를 다시 선택하세요.",
      "The folder changed during setup. Choose the original folder again.",
    ),
    invalid: t(
      "읽을 수 있는 WAV가 없어요. 트랙을 WAV로 다시 내보내세요.",
      "No playable WAV files. Export the tracks to WAV again.",
    ),
    unreadable: t(
      "이 폴더를 읽을 수 없어요. 이 Mac에 복사한 WAV 폴더를 선택하세요.",
      "Couldn’t read this folder. Select a local copy of your WAV folder.",
    ),
  };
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
        "녹음이 없어도 체험할 수 있어요. 모든 연결이 예제 전용으로 바뀌어요.",
        "Try the player without your recordings. All connections switch to the example only.",
      ),
    ],
    [
      "folder",
      t("내 녹음 폴더", "My recordings"),
      t(
        "한 곡의 트랙을 같은 시작점부터 각각 WAV로 내보내 한 폴더에 모으세요.",
        "Export each track as a WAV from the same start. Keep one song per folder.",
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
    if (saved) resultTitle.current?.focus();
  }, [saved]);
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
    setCopy("");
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
  async function copyPrompt() {
    try {
      const result = await send("copy", [], en, prompt);
      setCopy(result.copied ? "done" : "failed");
    } catch {
      setCopy("failed");
    }
  }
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
            isDisabled={busy}
            clickAction={() => {
              language(!en);
              setCopy("");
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
          <section className="result">
            <h1 aria-live="polite" ref={resultTitle} tabIndex={-1}>
              {verified
                ? t("플레이어 연결 확인", "Player connection verified")
                : t("설정을 저장했어요", "Settings saved")}
            </h1>
            <p className="selection">
              <bdi>{mode === "demo" ? "Paper Lanterns" : reply.song}</bdi>
              {reply.count !== undefined && (
                <span>
                  {t(`WAV ${reply.count}개`, `WAV files · ${reply.count}`)}
                </span>
              )}
            </p>
            {reply.analysisOnly && (
              <p className="warning">
                {t(
                  "녹음 목록은 볼 수 있어요. 편집하려면 모노 또는 스테레오 WAV(24비트 PCM 또는 32비트 float, 22.05~384 kHz)로 다시 내보내세요.",
                  "You can view the recording list. To edit, export mono or stereo WAVs (24-bit PCM or 32-bit float, 22.05–384 kHz).",
                )}
              </p>
            )}
            {verified ? (
              <p>
                {mode === "demo"
                  ? t(
                      "예제에서 재생을 누르고 A 원본과 다른 버전을 번갈아 들어 보세요.",
                      "Press play and compare the original A with the other versions.",
                    )
                  : t(
                      "플레이어에서 곡 이름을 확인한 뒤 AI에게 드럼, 기타, 베이스 중 먼저 들을 연주를 알려 주세요.",
                      "Check the song name in the player. Tell your assistant which part to hear first — drums, guitar or bass.",
                    )}
              </p>
            ) : (
              <>
                <h2>
                  {clients.length > 1
                    ? t(
                        "1. 아래에서 앱 하나를 다시 열어 주세요.",
                        "1. Reopen one of these apps.",
                      )
                    : t(
                        "1. 연결한 앱을 다시 열어 주세요.",
                        "1. Reopen your AI app.",
                      )}
                </h2>
                <dl>
                  {clients.map((key) => (
                    <div key={key}>
                      <dt>{agents[key as keyof typeof agents]}</dt>
                      <dd>{hints[key as keyof typeof hints]}</dd>
                    </div>
                  ))}
                </dl>
                {clients.some((key) => key !== "desktop") && (
                  <p className="terminal">
                    {t(
                      "터미널에서는 /mcp 목록에 baktune이 있는지 확인하세요.",
                      "In Terminal, check that /mcp lists baktune.",
                    )}
                  </p>
                )}
                <h2>
                  {t(
                    "2. 새 대화에서 이 문장을 보내세요.",
                    "2. Send this message in a new chat.",
                  )}
                </h2>
                <div className="request">
                  <blockquote>{prompt}</blockquote>
                  <Button
                    variant="primary"
                    label={
                      copy === "done"
                        ? t("복사됨", "Copied")
                        : t("요청 복사", "Copy request")
                    }
                    clickAction={copyPrompt}
                    icon={copy === "done" ? <Check /> : <Copy />}
                  />
                </div>
                {copy === "failed" && (
                  <p role="alert">
                    {t(
                      "위 문장을 직접 선택해 복사하세요.",
                      "Select the message above and copy it manually.",
                    )}
                  </p>
                )}
                <p role="status">
                  {t(
                    "AI가 플레이어를 열면 이 창에 연결 확인이 표시돼요.",
                    "When your assistant opens the player, you’ll see confirmation here.",
                  )}
                </p>
              </>
            )}
            {reply.detail && <pre>{reply.detail}</pre>}
            <Button
              label={t("연결 설정으로", "Back to setup")}
              variant="secondary"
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
                      "웹이나 휴대폰 대화는 직접 연결되지 않아요. Mac용 ChatGPT는 로컬 Codex 지원이 필요해요.",
                      "Web and phone chats don’t connect directly. ChatGPT on Mac needs local Codex support.",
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
                {mode === "folder" && (
                  <p className="privacy">
                    {t(
                      "아래 ‘폴더 선택’을 누르세요. 파일을 채팅에 올릴 필요는 없어요.",
                      "Click “Select folder” below. No need to upload files to chat.",
                    )}
                  </p>
                )}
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
                          : mode === "folder"
                            ? t(
                                "녹음 폴더 및 연결 설정 확인 중",
                                "Checking your song folder and connection",
                              )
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
                    {reply.issue ? (
                      <>
                        <bdi>{reply.song}</bdi> {issues[reply.issue]}
                      </>
                    ) : (
                      t(
                        "작업을 완료하지 못했어요. 인터넷과 여유 공간을 확인하세요.",
                        "Setup failed. Check your connection and free space.",
                      )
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
                    reply.issue
                      ? t("폴더 다시 선택", "Choose another folder")
                      : failed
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
