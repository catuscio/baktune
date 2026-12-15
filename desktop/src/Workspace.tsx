import type { ReactNode } from "react";
import { Heading } from "@astryxdesign/core/Heading";
import { ProgressBar } from "@astryxdesign/core/ProgressBar";
import { Badge } from "@astryxdesign/core/Badge";
import type { LucideIcon } from "lucide-react";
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
