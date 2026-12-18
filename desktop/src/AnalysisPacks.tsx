import { Button } from "@astryxdesign/core/Button";
import { ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";

const names = {
  runtime: "ONNX Runtime",
  small: "Beat This! Small",
  full: "Beat This! Full",
  guitar: "Basic Pitch",
};
type Pack = {
  key: keyof typeof names;
  file: string;
  size: number;
  version: string;
  enabled: boolean;
  state: "installed" | "invalid" | "absent";
  download: boolean;
};
type Listing = { supported: boolean; packs: Pack[] };

export function AnalysisPacks({
  en,
  disabled,
}: {
  en: boolean;
  disabled: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<Listing>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const [removing, setRemoving] = useState("");
  const t = (ko: string, english: string) => (en ? english : ko);
  const ready = data?.packs.some(
    (p) => p.key === "runtime" && p.state === "installed",
  );
  async function request(op: string, key = "") {
    if (disabled || busy) return;
    setBusy(true);
    setError(false);
    setRemoving("");
    try {
      const reply = await window.__TAURI__.core.invoke<
        Listing | { cancelled: true }
      >("setup_request", {
        action: "analysis_packs",
        clients: [op, key],
        en,
        prompt: "",
      });
      if (!("cancelled" in reply)) setData(reply);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }
  const locked = disabled || busy;
  return (
    <div className="analysis-packs">
      <Button
        label={t("선택 분석 팩", "Optional analysis packs")}
        icon={open ? <ChevronDown /> : <ChevronRight />}
        aria-expanded={open}
        variant="ghost"
        isDisabled={locked}
        clickAction={() => {
          setOpen(!open);
          if (!open) void request("list");
        }}
      />
      {open && (
        <>
          <p>
            {t(
              "기본 분석은 팩 없이 작동해요. 모델을 켜려면 먼저 ONNX Runtime을 다운로드하거나 가져오세요. 다운로드를 누른 파일만 GitHub에서 받아요. 박자 모델은 한 번에 하나만 사용할 수 있어요.",
              "Built-in analysis works without packs. Download or import ONNX Runtime first. Only files you choose to download are fetched from GitHub. Enable one beat model at a time.",
            )}
          </p>
          {data && !data.supported && (
            <p>
              {t(
                "Apple Silicon과 macOS 14 이상이 필요해요.",
                "Requires Apple Silicon and macOS 14 or later.",
              )}
            </p>
          )}
          {busy && <p role="status">{t("처리 중…", "Working…")}</p>}
          {error && (
            <p role="alert">
              {t(
                "작업을 완료하지 못했어요. 파일 버전과 다운로드 상태를 확인하세요.",
                "Operation failed. Check the file version and download status.",
              )}
            </p>
          )}
          {data?.packs.map((p) => {
            const installed = p.state === "installed";
            const enabled = p.enabled && installed && ready;
            return (
              <div className="manage-row" key={p.key}>
                <div>
                  <strong>{names[p.key]}</strong>
                  <p>
                    {p.key === "runtime"
                      ? t("로컬 실행", "Local inference")
                      : p.key === "guitar"
                        ? t("기타 음표 후보", "Guitar notes")
                        : t("박자와 첫 박", "Beat and downbeat")}{" "}
                    · {p.version} · {(p.size / 1e6).toFixed(2)} MB
                  </p>
                  <p>
                    {p.file} ·{" "}
                    {p.state === "invalid"
                      ? t("검증 실패", "Invalid")
                      : enabled
                        ? t("사용 중", "Enabled")
                        : installed
                          ? t("설치됨", "Installed")
                          : t("미설치", "Not installed")}
                  </p>
                </div>
                <div className="terminal">
                  {!installed && data.supported && (
                    <>
                      <Button
                        label={t("가져오기", "Import")}
                        variant="secondary"
                        isDisabled={locked}
                        clickAction={() => void request("import", p.key)}
                      />
                      {p.download && (
                        <Button
                          label={t("다운로드", "Download")}
                          variant="secondary"
                          isDisabled={locked}
                          clickAction={() => void request("download", p.key)}
                        />
                      )}
                    </>
                  )}
                  {installed && p.key !== "runtime" && (
                    <Button
                      label={
                        p.enabled ? t("끄기", "Disable") : t("켜기", "Enable")
                      }
                      variant="secondary"
                      isDisabled={
                        locked || (!p.enabled && (!data.supported || !ready))
                      }
                      clickAction={() =>
                        void request(p.enabled ? "disable" : "enable", p.key)
                      }
                    />
                  )}
                  {p.state !== "absent" && (
                    <>
                      {removing === p.key && (
                        <Button
                          label={t("취소", "Cancel")}
                          variant="ghost"
                          isDisabled={locked}
                          clickAction={() => setRemoving("")}
                        />
                      )}
                      <Button
                        label={
                          removing === p.key
                            ? t("삭제 확인", "Confirm removal")
                            : t("삭제", "Remove")
                        }
                        variant="ghost"
                        isDisabled={locked}
                        clickAction={() =>
                          removing === p.key
                            ? void request("remove", p.key)
                            : setRemoving(p.key)
                        }
                      />
                    </>
                  )}
                </div>
              </div>
            );
          })}
        </>
      )}
    </div>
  );
}
