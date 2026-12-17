import { useState, type ReactNode } from "react";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { Download } from "lucide-react";
import { Group, Status } from "./Workspace";

type Obj = Record<string, any>;
type Props = {
  t: (ko: string, en: string) => string;
  run: (message: string, fn: () => Promise<void>) => Promise<void>;
  api: (action: string, args: Obj) => Promise<Obj>;
  pick: (kind: string) => Promise<string | null>;
  btn: (
    label: string,
    click: () => unknown,
    primary?: boolean,
    disabled?: boolean,
  ) => ReactNode;
};
type Input = "manifest" | "studio" | "snapshot";
type Summary = {
  instrument: "guitar" | "bass";
  tracks: string[];
  backing: string[];
  choices: { first: number; last: number; code: string; review: boolean }[];
  hashes: string[];
};

export default function StringsExport({ t, run, api, pick, btn }: Props) {
  const [files, setFiles] = useState<Partial<Record<Input, string>>>({});
  const [summary, setSummary] = useState<Summary>();
  const [confirmed, confirm] = useState(false);
  const [output, setOutput] = useState("");
  const fields: [Input, string][] = [
    ["manifest", t("비교 설정 파일", "Comparison settings") + " · JSON"],
    ["studio", t("비교본 폴더", "Comparison folder") + " · index.html"],
    ["snapshot", t("승인 기록", "Approval record") + " · snapshot.json"],
  ];
  async function request(action: string, args: Obj) {
    try {
      return await api(action, args);
    } catch (error) {
      if (String(error) === "INSTALL") throw error;
      const reason = String(error).replace(/^Error: /, "");
      if (reason.includes("Resolve section"))
        throw Error(
          t(
            "미승인 또는 다시 듣기 표시가 남은 구간을 확인하고 승인 기록을 다시 받아 주세요.",
            reason,
          ),
        );
      const help =
        action === "strings_inspect"
          ? t(
              "같은 비교본의 설정 파일, 폴더와 승인 기록을 다시 선택하세요.",
              "Choose settings, folder and decisions from the same comparison.",
            )
          : t(
              "원본과 승인을 다시 확인하고 다른 저장 위치를 선택해 보세요.",
              "Recheck sources and approvals, then try another destination.",
            );
      throw Error(help + " · " + reason);
    }
  }
  function choose(key: Input) {
    return run(t("입력 확인 중", "Checking inputs"), async () => {
      const selected = await pick(key === "studio" ? "folder" : "json");
      if (!selected) return;
      const next = { ...files, [key]: selected };
      setFiles(next);
      setOutput("");
      confirm(false);
      setSummary(undefined);
      if (fields.every(([field]) => next[field])) {
        const result = await request("strings_inspect", next);
        setSummary(result as Summary);
      }
    });
  }
  function deliver() {
    if (!summary || !confirmed) return;
    return run(t("출력 및 검증 중", "Exporting and verifying"), async () => {
      const parent = await pick("folder");
      if (!parent) return;
      const result = await request("strings_export", {
        ...files,
        hashes: summary.hashes,
        confirmed,
        output: parent,
      });
      setOutput(result.folder);
    });
  }
  if (output)
    return (
      <Group
        title={t("개별 WAV 내보내기 완료", "Individual WAVs exported")}
        action={
          <Status
            done
            label={t("출력 WAV 확인 완료", "Exported WAVs verified")}
          />
        }
      >
        <div className="setting">
          <div>
            <b>{summary?.tracks.length} WAV · receipt.json</b>
            <p>{output}</p>
          </div>
          {btn(
            t("폴더 열기", "Show folder"),
            () =>
              run(t("열기", "Opening"), async () => {
                await window.__TAURI__.core.invoke("reveal", {
                  folder: output,
                });
              }),
            true,
          )}
        </div>
        {btn(t("다른 연주 내보내기", "Export another performance"), () => {
          setFiles({});
          setSummary(undefined);
          confirm(false);
          setOutput("");
        })}
      </Group>
    );
  return (
    <>
      <Group
        title={t("승인한 비교본 불러오기", "Load an approved comparison")}
        description={t(
          "개별 출력용으로 준비한 비교본을 사용하세요. 승인 기록은 비교 플레이어의 상세 정보에서 내려받을 수 있어요.",
          "Use a comparison prepared for isolated export. Download the approvals from Details in the comparison player.",
        )}
      >
        {fields.map(([key, label]) => (
          <div className="setting" key={key} role="group" aria-label={label}>
            <div>
              <b>{label}</b>
              {files[key] && <p>{files[key]}</p>}
            </div>
            {btn(files[key] ? t("변경", "Change") : t("선택", "Choose"), () =>
              choose(key),
            )}
          </div>
        ))}
      </Group>
      {summary && (
        <Group
          title={
            summary.instrument === "bass"
              ? t("베이스 원본 확인", "Check bass sources")
              : t("기타 원본 확인", "Check guitar sources")
          }
          icon={Download}
        >
          <div className="setting">
            <div>
              <b>{t("출력할 트랙", "Tracks to export")}</b>
              {summary.tracks.map((source, i) => (
                <p key={i}>
                  {i + 1}. {source}
                </p>
              ))}
              {summary.backing.length > 0 && (
                <details>
                  <summary>
                    {t(
                      "검증에만 사용하는 반주",
                      "Backing used for verification only",
                    )}
                  </summary>
                  {summary.backing.map((path) => (
                    <p key={path}>{path}</p>
                  ))}
                </details>
              )}
            </div>
          </div>
          <div className="setting">
            <div>
              <b>{t("구간별 선택", "Section choices")}</b>
              <p>
                {summary.choices
                  .map(
                    (c) =>
                      c.first +
                      "–" +
                      c.last +
                      t("마디 ", " bars ") +
                      c.code +
                      (c.review
                        ? t(" ⚠ 접합부 청취 권장", " ⚠ Check joins")
                        : ""),
                  )
                  .join(" · ")}
              </p>
            </div>
          </div>
          <div className="setting">
            <div>
              <CheckboxInput
                label={t(
                  "출력할 트랙은 모두 같은 연주입니다.",
                  "All export tracks capture the same performance.",
                )}
                value={confirmed}
                onChange={confirm}
              />
              <p>
                {t(
                  "따로 연주한 더블은 분리하세요. 선택한 폴더 안에 검증된 WAV를 새 폴더로 저장합니다.",
                  "Export doubles separately. Verified WAVs go into a new subfolder at your destination.",
                )}
              </p>
            </div>
            {btn(
              t("저장 위치 선택 후 출력", "Choose folder and export"),
              deliver,
              true,
              !confirmed,
            )}
          </div>
        </Group>
      )}
    </>
  );
}
