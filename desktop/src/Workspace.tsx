import type { ReactNode } from "react";
import { Heading } from "@astryxdesign/core/Heading";
import { ProgressBar } from "@astryxdesign/core/ProgressBar";
import { Badge } from "@astryxdesign/core/Badge";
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

export function Group({
  title,
  action,
  children,
  description,
  icon: Icon,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
  description?: string;
  icon?: LucideIcon;
}) {
  return (
    <div className="group">
      <div className="group-heading">
        <div className="cluster">
          {Icon && <Icon size={19} aria-hidden />}
          <Heading level={3}>{title}</Heading>
        </div>
        {action}
      </div>
      {description && <p className="group-caption">{description}</p>}
      {children}
    </div>
  );
}

export function Status({
  done,
  flag,
  label,
}: {
  done?: boolean;
  flag?: boolean;
  label: string;
}) {
  return (
    <Badge
      label={label}
      variant={flag ? "warning" : done ? "success" : "neutral"}
    />
  );
}
export function Completion({
  pending,
  total,
  t,
}: {
  pending: number;
  total: number;
  t: Translate;
}) {
  return (
    <div className="completion">
      <ProgressBar
        value={total - pending}
        max={total}
        label={t("구간 선택", "Selections")}
        hasValueLabel
        formatValueLabel={(n, m) => n + " / " + m}
      />
    </div>
  );
}
export function ProjectNav({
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
    ["compare", t("비교", "Compare"), AudioLines],
    ["analysis", t("분석", "Analysis"), ChartNoAxesColumn],
    ["ai", t("AI 연결", "AI"), MessagesSquare],
    ["storage", t("저장 공간", "Storage"), HardDrive],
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
    </div>
  );
}
