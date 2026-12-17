import { locale, setLocale } from "./locale";
import { Wordmark } from "./Wordmark";
import { ListenButton } from "./ListenButton";
import { Completion, Status } from "./Workspace";
import { Sun, Moon, Languages, Settings, X } from "lucide-react";
import { Songs } from "./Songs";
import { createRoot } from "react-dom/client";
import { useState, useRef, useLayoutEffect } from "react";
import { create } from "zustand";
import { Button } from "@astryxdesign/core/Button";
import { Theme } from "@astryxdesign/core/theme";
import { neutralTheme } from "@astryxdesign/theme-neutral/built";
import "@astryxdesign/core/reset.css";
import "@astryxdesign/core/astryx.css";
import "@astryxdesign/theme-neutral/theme.css";
import { sha256 } from "@noble/hashes/sha2.js";
import "./controls.css";
import "./style.css";

if (import.meta.env.DEV && import.meta.env.VITE_REACT_INSPECT === "true") {
  void import("react-grab");
  void import("react-scan");
}

type Entry = { approved: string | null; flag: boolean };
type Review = {
  saved: Record<number, Entry | null>;
  last: number;
  revision: number;
};
type Host = {
  read: (i: number) => Entry | null;
  save: (section: number, row: Entry) => Promise<void>;
  digest: typeof sha256;
  label: (section: number, id: string) => string;
};
declare global {
  interface Window {
    bakHost: Host;
    __TAURI__: {
      core: { invoke: <T>(name: string, args?: object) => Promise<T> };
    };
  }
}
const invoke = window.__TAURI__.core.invoke;
const useScreen = create<{ review?: Review; busy: boolean; error: boolean }>(
  () => ({ busy: false, error: false }),
);

const t = (ko: string, en: string) => (locale === "ko" ? ko : en);

const title = (i: number) =>
  i === 1
    ? t("스네어 백비트", "Snare backbeat")
    : t("킥이 돌아오는 순간", "Kick return");
function label(i: number, k: string) {
  if (k === "A") return t("원본", "Original");
  const j = k === "B" ? 1 : 2;
  return (
    (j === 1 ? t("박에 맞춤", "Aligned") : t("느낌 유지", "Relaxed")) +
    " " +
    (i === 1 ? ["", "−26", "−13"] : ["", "+19", "+10"])[j] +
    " ms"
  );
}
let scope: string | null = null;
let initialSection = 0;
async function load() {
  try {
    scope = await invoke<string | null>("agent_scope");
    const review =
      scope && scope !== "demo"
        ? { saved: {}, last: 1, revision: 0 }
        : await invoke<Review>("load_review");
    initialSection = scope === "demo" ? review.last || 1 : 0;
    useScreen.setState({ review, error: false });
  } catch {
    useScreen.setState({ error: true });
  }
}
window.bakHost = {
  read: (i) => useScreen.getState().review!.saved[i],
  digest: sha256,
  label,
  async save(section, row) {
    const { review, busy } = useScreen.getState();
    if (busy || !review) throw Error();
    useScreen.setState({ busy: true });
    try {
      useScreen.setState({
        review: await invoke<Review>("choose", {
          section,
          row,
          revision: review.revision,
        }),
      });
    } catch (e) {
      useScreen.setState({ error: true });
      throw e;
    } finally {
      useScreen.setState({ busy: false });
    }
  },
};
function App() {
  const review = useScreen((s) => s.review);
  const error = useScreen((s) => s.error);
  const busy = useScreen((s) => s.busy);
  const [selected, open] = useState<number>();
  const section = selected ?? initialSection;
  const [dark, setDark] = useState(() =>
    window.bakTheme === "system"
      ? matchMedia("(prefers-color-scheme: dark)").matches
      : (window.bakTheme ?? localStorage.getItem("bak.mode")) !== "light",
  );
  const [workspace, show] = useState(false);
  const [preferences, settings] = useState(false);
  const [uiLanguage, retranslate] = useState(locale);
  const toolbar = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    document.documentElement.lang = uiLanguage;
  }, [uiLanguage]);
  function change(value: "ko" | "en" | "dark" | "light") {
    if (window.bakLanguage) void invoke("player_preference", { value });
    if (value === "ko" || value === "en") {
      setLocale(value);
      retranslate(value);
    } else {
      localStorage.setItem("bak.mode", value);
      setDark(value === "dark");
    }
  }
  const rows = [1, 2];
  const pending = rows.filter(
    (i) => !review?.saved[i]?.approved || review.saved[i]?.flag,
  );
  const start = review?.revision
    ? t("이어서 듣기", "Resume")
    : t("예제 들어보기", "Listen to example");
  return (
    <Theme theme={neutralTheme} mode={dark ? "dark" : "light"}>
      {error ? (
        <main role="alert">
          <h1>{t("선택 기록을 확인해 주세요", "Check your choices")}</h1>
          <p>
            {t(
              "변경을 저장하지 못했거나 기록을 읽을 수 없어요. 다른 창을 닫고 다시 열어 주세요.",
              "Cannot read or save your choices. Close other windows and reopen.",
            )}
          </p>
          <Button
            label={t("다시 열기", "Reopen")}
            clickAction={() => location.reload()}
          />
        </main>
      ) : !review ? null : section ? (
        <div className="player">
          <header>
            <Button
              label={t("‹ 구간 목록", "‹ Sections")}
              isDisabled={busy}
              clickAction={() => open(0)}
            />
            <span role="status">
              {busy
                ? t("저장 중…", "Saving…")
                : review.revision
                  ? t("✓ 이 Mac에 저장됨", "✓ Saved on this Mac")
                  : t("원본도 선택할 수 있어요", "You can choose the original")}
            </span>
          </header>
          <iframe
            title="Paper Lanterns"
            onLoad={() => {
              if (scope === "demo" && selected == null) {
                void invoke("player_ready").catch(() =>
                  useScreen.setState({ error: true }),
                );
              }
            }}
            src={"/demo/" + locale + ".html?" + section}
          />
        </div>
      ) : (
        <main className="shell">
          <header className="brandbar">
            <Wordmark dark={dark} />
            <div
              className="actions"
              ref={toolbar}
              onKeyDown={(event) => {
                if (event.key === "Escape" && preferences) {
                  settings(false);
                  toolbar.current?.querySelector("button")?.focus();
                }
              }}
            >
              <Button
                isIconOnly
                icon={preferences ? <X /> : <Settings />}
                label={preferences ? t("닫기", "Close") : t("설정", "Settings")}
                variant="ghost"
                clickAction={() => settings(!preferences)}
              />
              {preferences && (
                <div className="display-options">
                  <Button
                    variant="ghost"
                    icon={dark ? <Sun /> : <Moon />}
                    label={dark ? t("밝게", "Light") : t("어둡게", "Dark")}
                    clickAction={() => change(dark ? "light" : "dark")}
                  />
                  <Button
                    variant="ghost"
                    icon={<Languages />}
                    label={t("English", "한국어")}
                    clickAction={() =>
                      change(uiLanguage === "ko" ? "en" : "ko")
                    }
                  />
                </div>
              )}
            </div>
          </header>
          {scope !== "demo" && (
            <Songs
              initialFolder={scope}
              active={workspace}
              show={show}
              locale={uiLanguage}
              t={t}
            />
          )}
          {!workspace && (!scope || scope === "demo") && (
            <>
              <article className="example">
                <div className="song">
                  <div>
                    <div className="cluster">
                      <Status label={t("예제곡", "Demo")} />
                      120 BPM · 4/4
                    </div>
                    <h2>Paper Lanterns</h2>
                  </div>
                  <Completion pending={pending.length} total={2} t={t} />
                  <ListenButton
                    primary
                    label={start}
                    open={() => open(review.last)}
                  />
                </div>
                <div className="score" aria-hidden="true">
                  {rows.map((i) => (
                    <img key={i} alt="" src={"/demo/score-" + i + ".svg"} />
                  ))}
                </div>
                {rows.map((i) => {
                  const r = review.saved[i];
                  return (
                    <section key={i}>
                      <p>
                        {i === 1 ? "1–2" : "3–4"}
                        {t("마디", " bars")}
                      </p>
                      <b>{title(i)}</b>
                      <Status
                        flag={r?.flag}
                        done={!!r?.approved}
                        label={
                          r?.flag
                            ? t("다시 듣기", "Revisit")
                            : r?.approved
                              ? r.approved + " · " + label(i, r.approved)
                              : t("미선택", "Pending")
                        }
                      />
                      <ListenButton
                        label={title(i) + " · " + t("비교 듣기", "Compare")}
                        open={() => open(i)}
                      />
                    </section>
                  );
                })}
              </article>
            </>
          )}
        </main>
      )}
    </Theme>
  );
}
document.documentElement.lang = locale;
createRoot(document.getElementById("root")!).render(<App />);
void load();
