"""Resolve player controls separately from a musician's preferred language for AI text."""

import locale
import os
import re


def tag(value):
    """Accept ordinary BCP 47 tags without allowing markup or locale modifiers."""
    if (
        not isinstance(value, str)
        or len(value) > 63
        or not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", value)
    ):
        return None
    primary, *rest = value.split("-")
    return "-".join([primary.lower(), *rest])


def system_locale():
    for key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        raw = os.environ.get(key)
        if raw:
            return "ko" if re.split(r"[-_.@]", raw)[0].lower() == "ko" else "en"
    try:
        language = locale.getlocale()[0] or "en"
    except ValueError:
        language = "en"
    return "ko" if language.lower().split("_")[0] == "ko" else "en"


def preferences(data, requested=None):
    """Use explicit player requests, then the shared desktop language, then the OS."""
    selected = tag(requested)
    if requested is not None and not selected:
        raise ValueError("Use a language tag such as ko-KR or en-US")
    language = (
        selected
        or tag(data.get("language"))
        or tag(data.get("locale"))
        or system_locale()
    )
    controls = selected or tag(data.get("locale")) or language
    locale_code = "ko" if controls.split("-")[0] == "ko" else "en"
    return {"locale": locale_code, "language": language}
