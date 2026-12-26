import { Button } from "@astryxdesign/core/Button";
import { Dialog } from "@astryxdesign/core/Dialog";
import { ProgressBar } from "@astryxdesign/core/ProgressBar";
import { AudioLines, Cpu, Download, Drum, Guitar, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

const names = {
  runtime: "ONNX Runtime",
  small: "Beat This! Small",
  full: "Beat This! Full",
  guitar: "Basic Pitch",
  drums: "Drum Bleed",
};
const icons = {
  runtime: Cpu,
  small: AudioLines,
  full: AudioLines,
  guitar: Guitar,
  drums: Drum,
};
type FileKey = keyof typeof names;
type Mode = "ensemble" | "bass";
type Key = FileKey | Mode;
type Pack = {
  key: FileKey;
  file: string;
  size: number;
  version: string;
  enabled: boolean;
  state: "installed" | "invalid" | "absent";
  download: boolean;
};
type Listing = {
  supported: boolean;
  packs: Pack[];
  modes?: Record<Mode, boolean>;
};
type Action =
  | { op: "list"; key: "" }
  | { op: "download" | "import" | "remove"; key: FileKey }
  | { op: "enable" | "disable"; key: Exclude<Key, "runtime"> };

export function AnalysisPacks({
  en,
  open,
  close,
}: {
  en: boolean;
  open: boolean;
  close: () => void;
}) {
  const [data, setData] = useState<Listing>();
  const [busy, setBusy] = useState<Action>();
  const [error, setError] = useState<Action>();
  const [removing, setRemoving] = useState<FileKey>();
  const lock = useRef(false);
  const body = useRef<HTMLDivElement>(null);
  const t = (ko: string, english: string) => (en ? english : ko);
  const title = t("선택 분석 팩", "Optional analysis packs");
  const label = (key: Key) =>
    key === "bass"
      ? t("Basic Pitch 베이스", "Basic Pitch for bass")
      : key === "ensemble"
        ? "Beat This! Small + Full"
        : names[key];
  const has = (key: FileKey) =>
    data?.packs.some((p) => p.key === key && p.state === "installed");
  const ready = data?.supported && has("runtime");

  const request = useCallback(
    async (action: Action) => {
      if (lock.current) return;
      lock.current = true;
      setBusy(action);
      setError(undefined);
      setRemoving(undefined);
      try {
        const reply = await window.__TAURI__.core.invoke<
          Listing | { cancelled: true }
        >("setup_request", {
          action: "analysis_packs",
          clients: [action.op, action.key],
          en,
          prompt: "",
        });
        if (!("cancelled" in reply)) setData(reply);
      } catch {
        setError(action);
      } finally {
        lock.current = false;
        setBusy(undefined);
      }
    },
    [en],
  );

  // This is the sole automatic operation. It reads the local catalog on demand.
  useEffect(() => {
    if (!open) return;
    body.current?.scrollTo(0, 0);
    setData(undefined);
    void request({ op: "list", key: "" });
  }, [open, request]);

  function toggle(
    key: Exclude<Key, "runtime">,
    selected: boolean,
    available: boolean,
  ) {
    const text = {
      guitar: selected
        ? t("기타 끄기", "Disable guitar")
        : t("기타 켜기", "Enable guitar"),
      bass: selected
        ? t("베이스 끄기", "Disable bass")
        : t("베이스 켜기", "Enable bass"),
      ensemble: selected
        ? t("앙상블 끄기", "Disable ensemble")
        : t("앙상블 켜기", "Enable ensemble"),
    };
    const action =
      key in text
        ? text[key as Mode | "guitar"]
        : selected
          ? t("끄기", "Disable")
          : t("켜기", "Enable");
    return (
      <Button
        label={action}
        aria-label={label(key) + " · " + action}
        variant="secondary"
        isDisabled={!!busy || (!selected && !available)}
        clickAction={() =>
          void request({ op: selected ? "disable" : "enable", key })
        }
      />
    );
  }

  const descriptions = {
    runtime: t(
      "모든 팩을 이 Mac에서 실행하는 데 필요해요.",
      "Required to run any model on this Mac.",
    ),
    small: t(
      "적은 용량으로 박자와 마디 첫 박을 찾아요.",
      "A compact model for beats and downbeats.",
    ),
    full: t(
      "큰 모델로 박자와 마디 첫 박을 찾아요.",
      "A larger model for beats and downbeats.",
    ),
    guitar: t(
      "기타 어택을 확인하고 베이스에서 들어볼 위치를 찾아요.",
      "Check guitar attacks or find bass passages to hear.",
    ),
    drums: t(
      "실험용 · 킥, 스네어, 하이햇에 모노 근접 마이크가 하나씩 필요해요. 누음을 거를 때 실제 약한 타격도 가려질 수 있어요. 상세 정보와 편집 보호는 유지돼요.",
      "Experimental · Requires one mono close mic each for kick, snare and hi-hat. Filtering bleed can hide real soft hits. Details and edit protection stay intact.",
    ),
  };

  function fileRow(p: Pack) {
    const { key } = p;
    const Icon = icons[key];
    const installed = p.state === "installed";
    const selected = p.enabled && installed && ready;
    const state =
      p.enabled && !selected
        ? t("실행 불가", "Unavailable")
        : p.state === "invalid"
          ? t("검증 실패", "Invalid file")
          : selected
            ? t("사용 중", "Enabled")
            : installed
              ? t("설치됨", "Installed")
              : t("미설치", "Not installed");
    const canInstall = !installed && data?.supported;
    const confirm = removing === key;
    return (
      <section
        key={key}
        className="pack-row"
        data-pack={key}
        aria-label={names[key]}
      >
        <Icon aria-hidden="true" size={20} />
        <div>
          <h3>
            {names[key]}{" "}
            <span
              data-invalid={p.state === "invalid" || (p.enabled && !selected)}
            >
              {state}
            </span>
          </h3>
          <p>{descriptions[key]}</p>
          <p className="pack-file">
            {key === "drums" && "Drum-Bleed-1.zip / "}
            {p.file} · {(p.size / 1e6).toFixed(2)} MB · {t("버전", "Version")}{" "}
            {p.version}
          </p>
          {key === "drums" && !installed && (
            <p>
              {t(
                "원본 ZIP 또는 ONNX 가져오기 전용",
                "Import the original ZIP or ONNX file only.",
              )}
            </p>
          )}
          {installed && !ready && key !== "runtime" && data?.supported && (
            <p>
              {t(
                "ONNX Runtime을 먼저 설치하세요.",
                "Install ONNX Runtime to enable this model.",
              )}
            </p>
          )}
          {confirm && (
            <p role="status">
              {key === "runtime"
                ? t(
                    "삭제하면 모든 모델이 꺼져요.",
                    "Removing this turns off all models.",
                  )
                : t(
                    "삭제하면 이 파일을 사용하는 모드가 꺼져요.",
                    "Removing this turns off modes that use this file.",
                  )}
            </p>
          )}
        </div>
        <div className="pack-actions">
          {confirm ? (
            <>
              <Button
                label={t("취소", "Cancel")}
                variant="ghost"
                clickAction={() => setRemoving(undefined)}
              />
              <Button
                label={t("삭제 확인", "Confirm removal")}
                variant="secondary"
                clickAction={() => void request({ op: "remove", key })}
              />
            </>
          ) : (
            <>
              {canInstall && p.download && key !== "drums" && (
                <Button
                  label={t("다운로드", "Download")}
                  aria-label={names[key] + " · " + t("다운로드", "Download")}
                  icon={<Download />}
                  variant="secondary"
                  isDisabled={!!busy}
                  clickAction={() => void request({ op: "download", key })}
                />
              )}
              {canInstall && (
                <Button
                  label={t("가져오기", "Import")}
                  aria-label={names[key] + " · " + t("가져오기", "Import")}
                  variant={p.download ? "ghost" : "secondary"}
                  isDisabled={!!busy}
                  clickAction={() => void request({ op: "import", key })}
                />
              )}
              {(installed || p.enabled) &&
                key !== "runtime" &&
                toggle(key, p.enabled, !!ready && installed)}
              {p.state !== "absent" && (
                <Button
                  label={t("삭제", "Remove")}
                  aria-label={names[key] + " · " + t("삭제", "Remove")}
                  variant="ghost"
                  isDisabled={!!busy}
                  clickAction={() => setRemoving(key)}
                />
              )}
            </>
          )}
        </div>
      </section>
    );
  }

  function modeRow(key: Mode) {
    const ensemble = key === "ensemble";
    const selected = data?.modes?.[key] === true;
    const available = !!(
      ready && (ensemble ? has("small") && has("full") : has("guitar"))
    );
    return (
      <section
        key={key}
        className="pack-row pack-mode"
        data-pack={key}
        aria-label={label(key)}
      >
        <div>
          <h3>
            {label(key)}{" "}
            {selected && (
              <span>
                {available
                  ? t("사용 중", "Enabled")
                  : t("실행 불가", "Unavailable")}
              </span>
            )}
          </h3>
          <p>
            {ensemble
              ? t(
                  "두 모델을 차례로 실행해 시간이 더 걸려요. 기존 박자 모드는 꺼져요.",
                  "Runs both models in sequence. Takes longer and replaces the selected beat mode.",
                )
              : t(
                  "기타와 따로 켜요. 타이밍 이동 제안은 바뀌지 않아요.",
                  "Independent of guitar. Timing proposals stay unchanged.",
                )}
          </p>
          {!available && (
            <p>
              {ensemble
                ? t(
                    "ONNX Runtime, Small, Full이 필요해요.",
                    "Requires ONNX Runtime, Small and Full.",
                  )
                : t(
                    "ONNX Runtime과 Basic Pitch가 필요해요.",
                    "Requires ONNX Runtime and Basic Pitch.",
                  )}
            </p>
          )}
        </div>
        <div className="pack-actions">{toggle(key, selected, available)}</div>
      </section>
    );
  }
  const progress = !busy?.key
    ? t("설치 상태 확인 중", "Checking installed files")
    : label(busy.key) +
      " · " +
      (busy.op === "download"
        ? t("다운로드 및 검증 중", "Downloading and verifying")
        : t("처리 중", "Working"));
  function dismiss() {
    if (!lock.current) close();
  }
  return (
    <Dialog
      className="packs-dialog"
      aria-label={title}
      isOpen={open}
      onOpenChange={(next) => {
        if (!next) dismiss();
      }}
      width="min(716px, calc(100vw - 40px))"
      maxHeight="calc(100dvh - 40px)"
      purpose="info"
      padding={0}
    >
      <div className="pack-sheet">
        <div className="pack-heading">
          <div>
            <h2>{title}</h2>
            <p>
              {t(
                "기본 분석은 팩 없이도 돼요. 다운로드를 누른 파일만 GitHub에서 받아요.",
                "Built-in analysis needs no packs. Only files you choose to download are fetched from GitHub.",
              )}
            </p>
          </div>
          <Button
            variant="ghost"
            label={t("닫기", "Close")}
            isIconOnly
            icon={<X />}
            isDisabled={!!busy}
            clickAction={dismiss}
          />
        </div>
        <div className="pack-status">
          {busy ? (
            <div role="status">
              <ProgressBar label={progress} isIndeterminate />
            </div>
          ) : error ? (
            <div role="alert">
              <span>
                {error.key && label(error.key) + " · "}
                {error.op === "list"
                  ? t(
                      "팩 목록을 불러오지 못했어요. 다시 시도하세요.",
                      "Could not load packs. Try again.",
                    )
                  : error.op === "download"
                    ? t(
                        "다운로드 또는 검증에 실패했어요. 연결을 확인하거나 파일을 가져오세요.",
                        "Download or verification failed. Check your connection or import the file.",
                      )
                    : error.op === "import"
                      ? t(
                          "원본 파일의 이름과 버전을 확인하세요.",
                          "Check the original file and version.",
                        )
                      : t(
                          "상태를 새로 확인한 뒤 다시 시도하세요.",
                          "Refresh the list and try again.",
                        )}
              </span>
              <Button
                label={t("새로고침", "Refresh")}
                variant="ghost"
                clickAction={() => void request({ op: "list", key: "" })}
              />
            </div>
          ) : data && !data.supported ? (
            t(
              "Apple Silicon과 macOS 14 이상이 필요해요.",
              "Requires Apple silicon and macOS 14 or later.",
            )
          ) : (
            t(
              "ONNX Runtime과 원하는 모델을 설치한 뒤 직접 켜세요. 박자 모드는 하나만 켤 수 있어요.",
              "Install ONNX Runtime and a model, then enable it. Choose one beat mode at a time.",
            )
          )}
        </div>
        <div className="pack-body" ref={body}>
          {data?.packs.map(fileRow)}
          {data?.modes && (
            <>
              <h2>
                {t("설치한 팩으로 더 하기", "More ways to use installed packs")}
              </h2>
              {modeRow("ensemble")}
              {modeRow("bass")}
            </>
          )}
        </div>
      </div>
    </Dialog>
  );
}
