import { useState, type ComponentProps } from "react";
import { instrumentLabel } from "./sessionTypes";
import { sha256 } from "@noble/hashes/sha2.js";
import { Group, Status } from "./Workspace";
import { ListenButton } from "./ListenButton";
import { choiceLabel } from "./locale";
import StringsExport from "./StringsExport";
import "./forms.css";

type Obj = Record<string, any>;
type Props = ComponentProps<typeof StringsExport> & {
  loading: (value: boolean) => void;
  locale: string;
  legacy: Obj[];
};

// Recovery only. Every new comparison uses the shared project workflow.
export default function StringsPanel(props: Props) {
  const { api, run, btn, t, pick, locale, legacy } = props;
  const [view, review] = useState<Obj>();
  const [external, showExternal] = useState(false);
  const [output, showOutput] = useState("");
  const [url, listen] = useState("");
  const [error, fail] = useState("");
  const [saving, save] = useState(false);
  function newView(r: Obj) {
    review(r);
    showOutput("");
    fail("");
  }
  function open(r: Obj, i = 1) {
    let state = r;
    const id = { review: r.review };
    window.songHost = {
      loading: props.loading,
      player: { ...r.player, locale },
      timing: r.timing,
      digest: sha256,
      read: (n: number) => state.saved[n],
      label: (n: number, k: string) => choiceLabel(state.labels[n][k]),
      data: (section: number) => api("take_data", { ...id, section }),
      save: async (section: number, row: Obj) => {
        save(true);
        props.loading(true);
        fail("");
        try {
          state = await api("take_save", {
            ...id,
            section,
            row,
            revision: state.revision,
          });
          newView(state);
        } catch (e) {
          fail(String(e));
          throw e;
        } finally {
          save(false);
          props.loading(false);
        }
      },
    };
    const template = r.player.instrument === "bass" ? "bass" : "guitar";
    listen(`/demo/${template}.html?${i}`);
  }
  if (url)
    return (
      <div className="player live">
        <header>
          {btn(
            t("‹ 작업으로", "‹ Session"),
            () => {
              listen("");
              delete window.songHost;
            },
            false,
            saving,
          )}
          <span role="status">
            {error ||
              (saving
                ? t("저장 중", "Saving")
                : view?.complete
                  ? t("선택 완료", "Complete")
                  : t("선택 자동 저장", "Autosave"))}
          </span>
        </header>
        <iframe title={view?.player.song} src={url} />
      </div>
    );
  if (external)
    return (
      <>
        {btn(t("‹ 이전 비교", "‹ Earlier reviews"), () => showExternal(false))}
        <StringsExport {...props} />
      </>
    );
  if (view)
    return (
      <div className="take-view">
        <Group
          title={view.player.song}
          action={
            <Status
              done={view.complete}
              label={
                view.complete
                  ? t("선택 완료", "Complete")
                  : t("비교 중", "In review")
              }
            />
          }
        >
          {view.player.ranges.map((bars: string, i: number) => {
            const row = view.saved[i + 1];
            return (
              <div className="setting" key={i}>
                <b>
                  {bars}
                  {t("마디", " bars")}
                </b>
                <span>
                  {row?.flag
                    ? t("다시 듣기", "Revisit")
                    : row?.approved
                      ? row.approved +
                        " · " +
                        choiceLabel(view.labels[i + 1][row.approved])
                      : t("선택 전", "Pending")}
                </span>
                <ListenButton
                  label={t("비교 듣기", "Listen to comparison")}
                  open={() => open(view, i + 1)}
                />
              </div>
            );
          })}
          <div className="setting">
            <div>
              <b>{t("출력할 연주", "Export tracks")}</b>
              {view.tracks.map((p: string) => (
                <p key={p}>{p}</p>
              ))}
              {view.backing.length > 0 && (
                <details>
                  <summary>{t("청취용 반주", "Listening only")}</summary>
                  {view.backing.map((p: string) => (
                    <p key={p}>{p}</p>
                  ))}
                </details>
              )}
            </div>
            {btn(
              t("WAV 내보내기", "Export WAVs"),
              () =>
                run(
                  t("출력 및 검증 중", "Exporting and verifying"),
                  async () => {
                    const output = await pick("folder");
                    if (!output) return;
                    const result = await api("take_export", {
                      review: view.review,
                      revision: view.revision,
                      tracks: view.tracks,
                      confirmed: true,
                      output,
                    });
                    showOutput(result.folder);
                  },
                ),
              true,
              !view.complete,
            )}
          </div>
          {output && (
            <div className="setting">
              <div role="status">
                <b>{t("출력 WAV 확인 완료", "Exported WAVs verified")}</b>
                <p>{output}</p>
              </div>
              {btn(t("폴더 열기", "Show folder"), () =>
                window.__TAURI__.core.invoke("reveal", { folder: output }),
              )}
            </div>
          )}
        </Group>
        {btn(t("‹ 이전 비교", "‹ Earlier reviews"), () => review(undefined))}
      </div>
    );
  return (
    <div className="take-view session-form">
      <Group
        title={t("저장된 비교", "Saved reviews")}
        action={btn(t("외부 승인본 출력", "Export external review"), () =>
          showExternal(true),
        )}
      >
        {!legacy.length && (
          <p>
            {t(
              "이 Mac에서 이전 버전으로 저장한 비교가 없어요.",
              "No reviews from earlier versions on this Mac.",
            )}
          </p>
        )}
        {legacy.map((r) => (
          <div key={r.review} className="setting">
            <div>
              <b>{r.name}</b>
              <p>
                {instrumentLabel(r.instrument, t)} ·{" "}
                {r.ranges.map((v: number[]) => v.join("–")).join(", ")}
              </p>
            </div>
            {btn(t("열기", "Open"), () =>
              run(t("여는 중", "Opening review"), async () =>
                newView(await api("take_open", { review: r.review })),
              ),
            )}
          </div>
        ))}
      </Group>
    </div>
  );
}
