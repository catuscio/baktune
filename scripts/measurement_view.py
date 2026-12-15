"""Static HTML subset for optional visual explanations of a timing proposal."""

import html
import math
import re

from ui_language import preferences

TAGS = {"p", "strong", "em", "ol", "ul", "li", "h3", "small", "section"}
SLOT = re.compile(r"<move ([1-9][0-9]?|100)>")


def render(layout: str, rows: list[dict], *, language: str | None = None) -> str:
    """Accept balanced plain tags and one-based move IDs. Never forward attributes."""
    if not layout or len(layout) > 4096:
        return ""
    lang = preferences({"language": language})["language"]
    stack = []
    out = []
    for part in re.split(r"(<[^<>]*>)", layout):
        if match := SLOT.fullmatch(part):
            index = int(match[1]) - 1
            if index >= len(rows):
                return ""
            row = rows[index]
            ms = float(row["ms"])
            if not math.isfinite(ms) or not ms:
                return ""
            scale = max(50, abs(ms))
            out.append(
                f'<b dir="ltr">#{index + 1} · {ms:+g} ms</b> <meter min="-{scale}" max="{scale}" value="{ms}"></meter>'
            )
        elif part.startswith("<") and part.endswith(">"):
            tag = part[1:-1]
            if tag in TAGS and len(stack) < 8:
                stack.append(tag)
            elif not (tag.startswith("/") and stack and stack.pop() == tag[1:]):
                return ""
            out.append(part)
        else:
            out.append(html.escape(part))
    if stack:
        return ""
    return (
        f"""<!doctype html><html lang="{lang}" dir="auto"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'"><meta name="color-scheme" content="light dark">"""
        + "".join(out)
        + "</html>"
    )
