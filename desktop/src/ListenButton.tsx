import { IconButton } from "@astryxdesign/core/IconButton";

export function ListenButton({
  label,
  primary = false,
  disabled = false,
  open,
}: {
  label: string;
  primary?: boolean;
  disabled?: boolean;
  open: () => void;
}) {
  return (
    <span className="listen-button">
      <IconButton
        label={label}
        tooltip={label}
        isDisabled={disabled}
        variant={primary ? "primary" : "secondary"}
        size={primary ? "lg" : "md"}
        clickAction={open}
        icon={
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="currentColor">
            <path d="M6 5.6a1.4 1.4 0 0 1 2.12-1.2l11 6.4a1.4 1.4 0 0 1 0 2.4l-11 6.4A1.4 1.4 0 0 1 6 18.4Z" />
          </svg>
        }
      />
    </span>
  );
}
