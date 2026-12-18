import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@astryxdesign/core/Button";
import { Dialog } from "@astryxdesign/core/Dialog";
import { Kbd } from "@astryxdesign/core/Kbd";
import { ChevronDown, ChevronUp, X } from "lucide-react";
import "./shortcuts.css";

// Each item describes one action. A pipe separates alternative shortcuts.
type Row = readonly [keys: string, ko: string, en: string];
type ShortcutGroup = {
  name: readonly [string, string];
  rows: readonly Row[];
};
const groups: readonly ShortcutGroup[] = [
  {
    name: ["재생과 비교", "Playback & comparison"],
    rows: [
      ["Space", "재생 · 일시정지", "Play or pause"],
      ["left|right", "이전 · 다음 구간", "Previous or next section"],
      [
        "shift+left|shift+right",
        "이전 · 다음 변경 지점",
        "Previous or next edit",
      ],
      ["A–Z", "표시된 버전으로 전환", "Switch by version letter"],
      ["V", "보컬 켜기 · 끄기", "Toggle vocals if available"],
    ],
  },
  {
    name: ["저장과 탐색", "Saving & navigation"],
    rows: [
      ["meta+S|ctrl+S", "비교안 초안 저장", "Save comparison draft"],
      ["tab|shift+tab", "다음 · 이전 항목", "Next or previous control"],
      ["enter|Space", "선택한 버튼 실행", "Activate a button"],
      ["up|down", "입력 중인 숫자 조절", "Adjust a number"],
      ["?", "단축키 보기", "Show shortcuts"],
      ["esc", "메뉴 · 창 닫기", "Dismiss menu or dialog"],
    ],
  },
  {
    name: ["밀어서 비교", "Swipe comparison"],
    rows: [
      ["tab", "비교 경계선 선택", "Focus the divider"],
      ["left|right", "경계선 1%p 이동", "Move by 1 percentage point"],
      [
        "shift+left|shift+right",
        "경계선 10%p 이동",
        "Move by 10 percentage points",
      ],
      ["Home|End", "왼쪽 · 오른쪽 끝", "Left or right edge"],
    ],
  },
  {
    name: ["Mac 플레이어", "Mac player"],
    rows: [
      ["meta+W|meta+Q", "창 닫기 · 앱 종료", "Close window or quit"],
      ["meta+M", "창 최소화", "Minimize window"],
      ["ctrl+meta+F", "전체 화면 전환", "Toggle full screen"],
      ["meta+H|alt+meta+H", "앱 · 다른 앱 가리기", "Hide app or hide others"],
    ],
  },
];

const editing: readonly ShortcutGroup[] = [
  {
    name: ["텍스트 편집", "Text editing"],
    rows: [
      ["meta+A", "전체 선택", "Select all"],
      ["meta+X|meta+C", "잘라내기 · 복사", "Cut or copy"],
      ["meta+V", "붙여넣기", "Paste"],
      ["meta+Z|shift+meta+Z", "실행 취소 · 다시 실행", "Undo or redo"],
    ],
  },
  {
    name: ["가로 탭과 숫자 입력", "Tabs & number fields"],
    rows: [
      ["left|right", "이전 · 다음 탭", "Previous or next tab"],
      ["Home|End", "첫 탭 · 마지막 탭", "First or last tab"],
      ["enter|tab", "입력한 숫자 확정", "Commit a number"],
    ],
  },
];

function Group({ name, rows, en }: ShortcutGroup & { en: boolean }) {
  return (
    <section>
      <h3>{name[en ? 1 : 0]}</h3>
      <dl>
        {rows.map(([keys, ko, english]) => (
          <div key={keys} data-keys={keys}>
            <dt>{en ? english : ko}</dt>
            <dd>
              {keys.split("|").map((combination) => (
                <Kbd key={combination} keys={combination} />
              ))}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function useShortcuts(en: boolean, settings: (open: false) => void) {
  const [open, setOpen] = useState<boolean>();
  const [more, setMore] = useState(false);
  const extra = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (more) extra.current?.scrollIntoView({ block: "nearest" });
  }, [more]);
  const show = useCallback(() => {
    if (document.querySelector("dialog:modal")) return;
    // The originating menu will unmount. Restore focus to its orb on close.
    document
      .querySelector<HTMLButtonElement>(
        '.orb-control > button[aria-expanded="true"]',
      )
      ?.focus({ preventScroll: true });
    settings(false);
    setMore(false);
    setOpen(true);
  }, [settings]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (
        e.key !== "?" ||
        e.repeat ||
        e.defaultPrevented ||
        e.metaKey ||
        e.ctrlKey ||
        e.altKey ||
        e.isComposing ||
        (e.target instanceof Element &&
          e.target.closest("input,select,textarea,[contenteditable],summary"))
      )
        return;
      e.preventDefault();
      show();
    };
    window.addEventListener("keydown", key);
    window.addEventListener("baktune-shortcuts", show);
    return () => {
      window.removeEventListener("keydown", key);
      window.removeEventListener("baktune-shortcuts", show);
    };
  }, [show]);

  const title = en ? "Keyboard shortcuts" : "단축키";
  return {
    show,
    open,
    dialog: open !== undefined && (
      <Dialog
        className="shortcut-dialog"
        aria-label={title}
        isOpen={open}
        onOpenChange={setOpen}
        width="min(732px, calc(100vw - 44px))"
        maxHeight="calc(100dvh - 44px)"
        purpose="info"
        padding={0}
      >
        <div className="shortcut-sheet">
          <div className="shortcut-heading">
            <h2>{title}</h2>
            <Button
              variant="ghost"
              label={en ? "Close shortcuts" : "단축키 닫기"}
              isIconOnly
              icon={<X />}
              clickAction={() => setOpen(false)}
            />
          </div>
          <div className="shortcut-content">
            <div className="shortcut-grid">
              {groups.map((group) => (
                <Group key={group.name[1]} {...group} en={en} />
              ))}
            </div>
            <div className="shortcut-more">
              <p>
                {en
                  ? "Use the player buttons to approve or export."
                  : "승인과 내보내기는 플레이어 버튼으로 직접 하세요."}
              </p>
              <Button
                size="sm"
                variant="ghost"
                aria-expanded={more}
                icon={more ? <ChevronUp /> : <ChevronDown />}
                label={en ? "Editing & tabs" : "편집과 탭 이동"}
                clickAction={() => setMore(!more)}
              />
            </div>
            {more && (
              <div className="shortcut-grid shortcut-extra" ref={extra}>
                {editing.map((group) => (
                  <Group key={group.name[1]} {...group} en={en} />
                ))}
              </div>
            )}
          </div>
        </div>
      </Dialog>
    ),
  };
}
