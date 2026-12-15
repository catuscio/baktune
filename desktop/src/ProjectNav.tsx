import { Button } from "@astryxdesign/core/Button";
import { Tab, TabList } from "@astryxdesign/core/TabList";
import {
  AudioLines,
  ChartNoAxesColumn,
  HardDrive,
  Download,
  MessagesSquare,
  type LucideIcon,
} from "lucide-react";

type Translate = (ko: string, en: string) => string;

export default function ProjectNav({
  tab,
  t,
  change,
  blocked,
}: {
  tab: string;
  t: Translate;
  change: (key: string) => void;
  blocked: boolean;
}) {
  const tabs: [string, string, LucideIcon][] = [
    ["ai", t("AI 제안", "Proposals"), MessagesSquare],
    ["compare", t("비교", "Compare"), AudioLines],
    ["analysis", t("분석", "Analysis"), ChartNoAxesColumn],
    ["export", t("내보내기", "Export"), Download],
  ];
  return (
    <div className="tabs" inert={blocked}>
      <TabList
        value={tab}
        size="lg"
        role="tablist"
        aria-label={t("작업 메뉴", "Session tools")}
        onChange={change}
      >
        {tabs.map(([value, label, Icon]) => (
          <Tab
            id={"tab-" + value}
            key={value}
            value={value}
            label={label}
            icon={<Icon size={16} />}
            panelId="session-panel"
          />
        ))}
      </TabList>
      <Button
        icon={<HardDrive />}
        variant="ghost"
        label={t("저장 공간", "Storage")}
        clickAction={() => change("storage")}
      />
    </div>
  );
}
