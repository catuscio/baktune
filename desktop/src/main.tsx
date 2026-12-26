import { useFeedback } from "./Feedback";
import { locale, setLocale } from "./locale";
import {
  DisplayOptions,
  type DisplayPreference,
  type SettingsState,
  OrbSettings,
} from "./OrbSettings";
import { useOrbPalette } from "./useOrbPalette";
import { useShortcuts } from "./Shortcuts";
import { Wordmark } from "./Wordmark";
import { waveColors } from "./orbPalettes";
import { ListenButton } from "./ListenButton";
import { Completion, Status } from "./Workspace";
import { Songs } from "./Songs";
import { createRoot } from "react-dom/client";
import { useState, useLayoutEffect } from "react";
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
  loading: (value: boolean) => void;
  playback: (playing: boolean) => void;
  read: (i: number) => Entry | null;
  save: (section: number, row: Entry) => Promise<void>;
  digest: typeof sha256;
  label: (section: number, id: string) => string;
};
declare global {
  interface Window {
    bakHost: Host;
    bakHome?: boolean;
    bakResume?: () => void;
    bakDisplayChange?: (value: DisplayPreference) => void;
    __TAURI__: {
      core: { invoke: <T>(name: string, args?: object) => Promise<T> };
    };
  }
}
const invoke = window.__TAURI__.core.invoke;
const useScreen = create<{
  review?: Review;
  busy: boolean;
  loading: boolean;
  playing: boolean;
  error: boolean;
}>(() => ({ busy: false, loading: false, playing: false, error: false }));
const loading = (value: boolean) => useScreen.setState({ loading: value });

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
  loading,
  playback: (playing) => useScreen.setState({ playing }),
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
  const audioLoading = useScreen((s) => s.loading);
  const playing = useScreen((s) => s.playing);
  const [sessionBusy, setSessionBusy] = useState(false);
  const [selected, open] = useState<number>();
  const section = selected ?? initialSection;
  const [listening, listen] = useState("");
  const colors = useOrbPalette();
  const [dark, setDark] = useState(() =>
    window.bakTheme === "system"
      ? matchMedia("(prefers-color-scheme: dark)").matches
      : (window.bakTheme ?? localStorage.getItem("bak.mode")) !== "light",
  );
  const [workspace, show] = useState(false);
  const [homeError, failHome] = useState(false);
  const [openingHome, setOpeningHome] = useState(false);
  const [preferences, settings] = useState<SettingsState>(false);
  const [uiLanguage, retranslate] = useState(locale);
  const shortcuts = useShortcuts(uiLanguage === "en", settings);
  const feedback = useFeedback(uiLanguage === "en", settings);
  useLayoutEffect(() => {
    document.documentElement.lang = uiLanguage;
  }, [uiLanguage]);
  useLayoutEffect(() => {
    const pair = waveColors[colors.palette][dark ? "dark" : "light"];
    document.documentElement.dataset.waveColors = pair.join(" ");
  }, [colors.palette, dark]);
  // Only the example bypasses Songs, which owns the editor state for a real
  // project. A paused example can hand off to the user's recording folder.
  const demo = scope === "demo" && !!review;
  const demoIdle =
    demo &&
    !busy &&
    !error &&
    !colors.saving &&
    !preferences &&
    !feedback.open &&
    !shortcuts.open &&
    !openingHome &&
    (!section || (!audioLoading && !playing));
  useLayoutEffect(() => {
    if (!demo) return;
    void invoke("player_editor", {
      idle: demoIdle,
      open: false,
      canSave: false,
      en: uiLanguage === "en",
    }).catch(() => useScreen.setState({ error: true }));
  }, [demo, demoIdle, uiLanguage]);
  function applyDisplay(value: DisplayPreference) {
    if (value === "ko" || value === "en") {
      setLocale(value);
      retranslate(value);
    } else {
      localStorage.setItem("bak.mode", value);
      setDark(value === "dark");
    }
  }
  function changeDisplay(value: DisplayPreference) {
    if (window.bakLanguage) void invoke("player_preference", { value });
    applyDisplay(value);
  }
  useLayoutEffect(() => {
    window.bakDisplayChange = applyDisplay;
    window.bakResume = () => {
      setOpeningHome(false);
      window.dispatchEvent(new Event("focus"));
      document
        .querySelector<HTMLButtonElement>(".home-mark")
        ?.focus({ preventScroll: true });
    };
    return () => {
      delete window.bakDisplayChange;
      delete window.bakResume;
    };
  }, []);
  async function home() {
    if (openingHome) return;
    setOpeningHome(true);
    settings(false);
    failHome(false);
    try {
      document
        .querySelector("iframe")
        ?.contentWindow?.dispatchEvent(new Event("baktune-pause"));
      const restore =
        (await window.prepareBakTuneUpdate?.().catch(() => "blocked")) ??
        "blocked";
      await invoke("open_home", { en: uiLanguage === "en", dark, restore });
    } catch {
      failHome(true);
      setOpeningHome(false);
    }
  }
  const mark = (
    <>
      <Wordmark
        dark={dark}
        en={uiLanguage === "en"}
        palette={colors.palette}
        onHome={window.bakHome ? home : undefined}
      />
      {homeError && (
        <span role="alert">
          {t(
            "홈을 열지 못했어요. 다시 시도해 주세요.",
            "Couldn’t open home. Try again.",
          )}
        </span>
      )}
    </>
  );
  const actions = (
    <div className="actions">
      <OrbSettings
        working={busy || sessionBusy || audioLoading || colors.saving}
        covered={feedback.open || shortcuts.open || openingHome}
        state={preferences}
        palette={colors.palette}
        label={t("설정", "Settings")}
        closeLabel={t("닫기", "Close")}
        onChange={settings}
      >
        <DisplayOptions
          dark={dark}
          en={uiLanguage === "en"}
          onChange={changeDisplay}
          feedback={feedback.button}
          onShortcuts={shortcuts.show}
          colors={colors}
        />
      </OrbSettings>
    </div>
  );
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
            {mark}
            <div className="player-options">
              <span role="status">
                {busy
                  ? t("저장 중…", "Saving…")
                  : review.revision
                    ? t("✓ 이 Mac에 저장됨", "✓ Saved on this Mac")
                    : null}
              </span>
              <Button
                className="player-back"
                variant="ghost"
                label={t("곡 개요", "Song overview")}
                isDisabled={busy}
                onClick={() => open(0)}
              />
              {actions}
            </div>
          </header>
          <iframe
            aria-label="Paper Lanterns"
            onLoad={() => {
              if (scope === "demo" && selected == null) {
                void invoke("player_ready").catch(() =>
                  useScreen.setState({ error: true }),
                );
              }
            }}
            src={`/demo/example.html?${section}`}
          />
        </div>
      ) : (
        <main className="shell">
          {!listening && (
            <header className="brandbar">
              {mark}
              {actions}
            </header>
          )}
          {scope !== "demo" && (
            <Songs
              loading={loading}
              onBusy={setSessionBusy}
              initialFolder={
                scope === "sessions" ||
                scope === "recent" ||
                scope?.startsWith("restore:")
                  ? null
                  : scope
              }
              resumeLatest={
                scope === "recent" || scope?.startsWith("restore:")
                  ? scope
                  : undefined
              }
              listening={listening}
              listen={listen}
              actions={actions}
              mark={mark}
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
      {shortcuts.dialog}
      {feedback.dialog}
    </Theme>
  );
}
document.documentElement.lang = locale;
createRoot(document.getElementById("root")!).render(<App />);
void load();
