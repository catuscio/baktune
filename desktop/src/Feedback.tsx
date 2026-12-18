import { Button } from "@astryxdesign/core/Button";
import { Dialog } from "@astryxdesign/core/Dialog";
import { TextArea } from "@astryxdesign/core/TextArea";
import { TextInput } from "@astryxdesign/core/TextInput";
import { MessageSquare, CheckCircle2 } from "lucide-react";
import { useEffect, useState, useRef, useCallback } from "react";
import "./feedback.css";

export function useFeedback(
  en: boolean,
  settings: (state: false) => void,
  setup = false,
) {
  const [mode, enable] = useState<"local" | "live" | "off">("off");
  const enabled = mode !== "off";
  const [draft, setDraft] = useState<string>();
  const show = useCallback(
    (text: string) => {
      document
        .querySelector<HTMLButtonElement>(
          '.orb-control > button[aria-expanded="true"]',
        )
        ?.focus({ preventScroll: true });
      settings(false);
      setDraft((previous) => previous ?? text);
    },
    [settings],
  );
  useEffect(() => {
    if (window.__TAURI__)
      void window.__TAURI__.core
        .invoke<"local" | "live" | "off">("feedback_enabled", {})
        .then(enable)
        .catch(() => enable("off"));
    if (setup && window.__TAURI__)
      void window.__TAURI__.core
        .invoke<string | null>("feedback_draft", {})
        .then((text) => {
          if (text) show(text);
        })
        .catch(() => {});
  }, [show, setup]);
  return {
    open: draft !== undefined,
    button: enabled && (
      <div className="feedback-entry">
        <Button
          variant="ghost"
          icon={<MessageSquare />}
          label={en ? "Send feedback" : "피드백 보내기"}
          aria-haspopup="dialog"
          clickAction={() => show("")}
        />
      </div>
    ),
    dialog: draft !== undefined && (
      <Feedback
        en={en}
        initial={draft}
        enabled={enabled}
        live={mode === "live"}
        close={() => setDraft(undefined)}
      />
    ),
  };
}

function requestId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) =>
    b.toString(16).padStart(2, "0"),
  ).join("");
}

function Feedback({
  en,
  initial,
  enabled,
  live,
  close,
}: {
  en: boolean;
  initial: string;
  enabled: boolean;
  live: boolean;
  close: () => void;
}) {
  const t = (ko: string, english: string) => (en ? english : ko);
  const [message, write] = useState(initial);
  const [category, select] = useState("");
  const [email, setEmail] = useState<string>();
  const [state, set] = useState<
    "edit" | "pending" | "sent" | "failed" | "unavailable"
  >("edit");
  const busy = state === "pending";
  const request = useRef("");
  const lock = useRef(false);
  function edit() {
    request.current = "";
    set("edit");
  }
  const address = email?.trim();
  const invalid =
    address &&
    (address.length > 254 ||
      !/^[a-zA-Z0-9._%+-]{1,64}@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$/.test(
        address,
      ));
  const text = message.trim();
  const badText =
    /[\u0000-\u0009\u000b-\u001f\u007f-\u009f\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069]/u.test(
      text,
    );
  const blocked =
    !enabled ||
    !!invalid ||
    !text ||
    text.length > 2000 ||
    badText ||
    busy ||
    state === "unavailable";
  async function send() {
    if (lock.current || blocked) return;
    lock.current = true;
    set("pending");
    try {
      request.current ||= requestId();
      await window.__TAURI__.core.invoke("submit_feedback", {
        key: request.current,
        data: {
          message: text,
          ...(category && { category }),
          ...(address && { email: address }),
        },
      });
      set("sent");
    } catch (e) {
      set(
        e === "cancelled"
          ? "edit"
          : e === "unavailable"
            ? "unavailable"
            : "failed",
      );
    } finally {
      lock.current = false;
    }
  }
  const title = t("피드백 보내기", "Send feedback");
  return (
    <Dialog
      aria-label={title}
      isOpen
      onOpenChange={(open) => {
        if (!open && !busy) close();
      }}
      width="min(456px, calc(100vw - 40px))"
      maxHeight="calc(100dvh - 40px)"
      purpose="info"
      padding={0}
    >
      <div className="feedback-sheet">
        {state === "sent" ? (
          <>
            <CheckCircle2 />
            <h2 role="status">
              {live
                ? t("피드백을 보냈어요", "Feedback sent")
                : t("로컬에서 접수했어요", "Received locally")}
            </h2>
            <p>
              {live
                ? t(
                    "의견을 남겨 주셔서 고마워요.",
                    "Thank you for your feedback.",
                  )
                : t(
                    "테스트용으로 이 Mac에만 저장했어요.",
                    "Saved on this Mac for testing only.",
                  )}
            </p>
            <Button label={t("닫기", "Close")} clickAction={close} />
          </>
        ) : (
          <>
            <header>
              <h2>{title}</h2>
              <p>
                {live
                  ? t(
                      "받는 곳 · 박튠 개발팀 · 접수 후 90일 뒤 자동 삭제",
                      "To · BakTune developers · Automatically deleted after 90 days",
                    )
                  : t(
                      "받는 곳 · 박튠 개발팀 (로컬 테스트 전용)",
                      "To · BakTune developers (local test only)",
                    )}
              </p>
            </header>
            <TextArea
              label={t("내용", "Message")}
              rows={4}
              hasAutoFocus
              htmlMaxLength={2000}
              value={message}
              width="100%"
              isDisabled={busy}
              placeholder={t(
                "어떤 점이 불편했거나 좋았나요?",
                "What worked well or got in your way?",
              )}
              onChange={(v) => {
                edit();
                write(v);
              }}
            />
            {badText && (
              <p role="alert">
                {t(
                  "숨은 제어 문자를 지워 주세요.",
                  "Remove hidden control characters.",
                )}
              </p>
            )}
            <div
              className="feedback-row"
              role="group"
              aria-label={t("분류 (선택)", "Category (optional)")}
            >
              {(
                [
                  ["issue", "문제", "Issue"],
                  ["idea", "제안", "Idea"],
                  ["other", "기타", "Other"],
                ] as const
              ).map(([key, ko, eng]) => (
                <Button
                  key={key}
                  size="sm"
                  aria-pressed={category === key}
                  isDisabled={busy}
                  variant={category === key ? "primary" : "ghost"}
                  label={t(ko, eng)}
                  clickAction={() => {
                    edit();
                    select(category === key ? "" : key);
                  }}
                />
              ))}
              <Button
                variant="ghost"
                size="sm"
                isDisabled={busy}
                aria-expanded={email !== undefined}
                label={
                  email === undefined
                    ? t("답장 받기", "Request a reply")
                    : t("답장 안 받기", "No reply")
                }
                clickAction={() => {
                  edit();
                  setEmail(email === undefined ? "" : undefined);
                }}
              />
            </div>
            {email !== undefined && (
              <TextInput
                label={t("이메일 (선택)", "Email (optional)")}
                autoComplete="off"
                width="100%"
                value={email}
                onChange={(v) => {
                  edit();
                  setEmail(v);
                }}
                isDisabled={busy}
                hasAutoFocus
              />
            )}
            {invalid && (
              <p role="alert">
                {t(
                  "이메일을 확인하거나 비워 주세요.",
                  "Check the email or leave it blank.",
                )}
              </p>
            )}
            <p>
              {t(
                "녹음과 로그는 첨부하지 않아요. 본문에 개인정보가 없는지 확인해 주세요.",
                "No recordings or logs are attached. Check the message for personal details.",
              )}
            </p>
            {state === "failed" && (
              <p role="alert">
                {t(
                  "접수를 확인하지 못했어요. 다시 시도해 주세요.",
                  "Receipt wasn’t confirmed. Please retry.",
                )}
              </p>
            )}
            {(!enabled || state === "unavailable") && (
              <p role="alert">
                {t(
                  "이 빌드에서는 피드백 전송을 지원하지 않아요.",
                  "Submission is unavailable in this build.",
                )}
              </p>
            )}
            <footer className="feedback-row">
              <Button
                variant="ghost"
                label={t("취소", "Cancel")}
                isDisabled={busy}
                clickAction={close}
              />
              <Button
                variant="primary"
                label={
                  state === "failed"
                    ? t("다시 보내기", "Retry")
                    : t("보내기", "Send")
                }
                isDisabled={blocked}
                isLoading={busy}
                clickAction={send}
              />
            </footer>
          </>
        )}
      </div>
    </Dialog>
  );
}
