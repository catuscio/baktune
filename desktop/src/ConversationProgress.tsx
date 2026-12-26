import { ArrowLeft } from "lucide-react";
import { Button } from "@astryxdesign/core/Button";

type Translate = (ko: string, en: string) => string;

function session(t: Translate) {
  const steps = {
    tempo: t("템포 찾기", "Find tempo"),
    recordings: t("녹음 선택", "Recordings"),
    setup: t("트랙과 템포", "Tracks & tempo"),
    analyzing: t("타이밍 분석", "Timing"),
    comparison: t("비교 듣기", "Compare"),
  };
  const stages = {
    tempo: [
      "tempo",
      t("템포를 찾고 있어요", "Finding the tempo"),
      t(
        "녹음의 여러 구간에서 박자를 확인하고 있어요.",
        "Checking the pulse in different parts of the recording.",
      ),
    ],
    recordings: [
      "recordings",
      t("녹음을 불러왔어요", "Your recordings are ready"),
      t(
        "악기나 템포를 묻는 경우에만 대화에서 알려 주세요.",
        "Confirm the instrument or tempo in chat if asked.",
      ),
    ],
    setup: [
      "setup",
      t("트랙 구성이 준비됐어요", "Your tracks are ready"),
      t(
        "플레이어가 열리면 트랙과 템포를 확인하세요.",
        "Check the tracks and tempo when the player opens.",
      ),
    ],
    player: [
      "setup",
      t("트랙과 템포를 확인해 주세요", "Check the tracks and tempo"),
      t(
        "같은 연주의 트랙을 묶고 저장하면 분석 결과가 AI에 연결돼요.",
        "Group tracks from one take and save. The results will be available to your assistant.",
      ),
    ],
    analyzing: [
      "analyzing",
      t("타이밍을 분석하고 있어요", "Measuring timing"),
      t(
        "각 음이 시작되는 순간을 박자와 비교하고 있어요.",
        "Comparing the start of each note with the beat grid.",
      ),
    ],
    interrupted: [
      "analyzing",
      t("분석이 중단됐어요", "Analysis stopped"),
      t(
        "AI 대화나 플레이어에서 안내를 확인하고 다시 시도하세요.",
        "Check your conversation or the player and try again.",
      ),
    ],
    measured: [
      "analyzing",
      t("타이밍 분석을 마쳤어요", "Timing analysis is ready"),
      t(
        "결과를 보고 더 살펴볼지, 원본과 비교할지 정하세요.",
        "Review the results and decide whether to look closer or compare takes.",
      ),
    ],
    shared: [
      "analyzing",
      t("분석 결과를 공유했어요", "Analysis shared"),
      t(
        "대화가 멈춰 있다면 AI에게 공유했다고 알려 주세요.",
        "If the conversation has paused, tell your assistant you shared the song.",
      ),
    ],
    proposed: [
      "comparison",
      t("비교 제안이 도착했어요", "A proposal has arrived"),
      t(
        "듣는 중이면 일시정지하세요. 편집을 마치면 새 비교본이 열려요.",
        "Pause playback and finish editing. The latest proposal opens automatically.",
      ),
    ],
    preparing: [
      "comparison",
      t("비교본을 만들고 있어요", "Preparing the comparison"),
      t(
        "원본은 그대로 두고 선택한 구간의 비교본을 만들어요.",
        "Preparing the selected passages while keeping your originals intact.",
      ),
    ],
    comparison_stopped: [
      "comparison",
      t("비교본 준비가 중단됐어요", "Comparison stopped"),
      t(
        "AI 대화나 플레이어에서 안내를 확인하고 다시 시도하세요.",
        "Check your conversation or the player and try again.",
      ),
    ],
    preview: [
      "comparison",
      t("미리 듣기가 준비됐어요", "Your preview is ready"),
      t(
        "이 Mac에서 AI 대화의 임시 링크를 열어 비교하세요.",
        "Open the temporary link from your conversation on this Mac.",
      ),
    ],
    comparison: [
      "comparison",
      t("원본과 비교해 보세요", "Compare with the original"),
      t(
        "플레이어에서 번갈아 듣고 마음에 드는 버전만 승인하세요.",
        "Switch between takes in the player. Only approve a version you like.",
      ),
    ],
  } as const satisfies Record<
    string,
    readonly [keyof typeof steps, string, string]
  >;
  return { steps, stages };
}

export type Activity = {
  stage: keyof ReturnType<typeof session>["stages"];
  at: number;
};

export function ConversationProgress({
  stage,
  t,
  back,
}: {
  stage: Activity["stage"];
  t: Translate;
  back: () => void;
}) {
  const { steps, stages } = session(t);
  const [step, title, hint] = stages[stage];
  return (
    <div className="conversation" data-stage={stage}>
      <div
        className="session-status"
        role="status"
        aria-live="polite"
        aria-atomic="true"
      >
        <h1>{title}</h1>
        <div className="orb-space" aria-hidden="true" />
        <p className="session-hint">{hint}</p>
      </div>
      <ol aria-label={t("작업 단계", "Session progress")}>
        {Object.entries(steps).map(([key, label]) => (
          <li key={key} aria-current={key === step ? "step" : undefined}>
            {label}
          </li>
        ))}
      </ol>
      <Button
        icon={<ArrowLeft />}
        variant="ghost"
        label={t("시작 화면으로", "Back to start")}
        clickAction={back}
      />
    </div>
  );
}
