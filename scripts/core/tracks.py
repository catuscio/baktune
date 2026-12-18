"""Track roles describe observations. Only explicit selection links a performance."""

import re
import unicodedata
from itertools import pairwise

MICS = {"kick", "snare", "bottom", "hat", "ride", "tom", "oh", "room", "drum"}
REFERENCES = ("rhythm", "lead", "bass", "guitar", "backing", "vocal")
BACKING = set(REFERENCES)
ROLES = MICS | BACKING | {"other", "skip"}
TARGETS = {
    "drums": MICS | {"other"},
    "guitar": {"guitar", "rhythm", "lead", "other"},
    "bass": {"bass", "other"},
}
STYLES = {
    "guitar": ("picked", "strum", "arpeggio", "legato", "slide"),
    "bass": ("finger", "picked", "slap", "slide"),
}


def performance(data):
    """Legacy projects without an instrument describe a single drum take."""
    name = data.get("instrument", "drums")
    if not isinstance(name, str) or name not in TARGETS:
        raise ValueError("드럼, 기타, 베이스 중 작업할 악기를 선택하세요.")
    return name


def playing_style(data):
    name = performance(data)
    if name == "drums":
        return None
    options = STYLES[name]
    style = data.get("style") or options[0]
    if style not in options:
        raise ValueError("이 악기의 연주 방식을 다시 선택하세요.")
    return style


def accompaniment(name):
    """Return eligible listening roles. Never add any file to the edit group."""
    return BACKING if name == "drums" else BACKING | MICS


# These are suggestions for the import form, never a source of edit membership.
_HINTS = {
    "bottom": r"bottom|btm|snrb|snb|sn(?:are|r)(?:bottom|btm)|스네어하단|스네어바텀|바텀",
    "kick": r"(?:kick|bd)(?:in|out|sub)?|킥|킥인|킥아웃|bassdrum",
    "drum": r"drums?|drumkit|드럼|드럼킷",
    "snare": r"snare|snaretop|snr|snrt|snrtop|sntop|sd|sn|snt|스네어|스네어탑",
    "hat": r"hh|hihats?|hats?|하이햇|하이헷",
    "ride": r"ride|ridecymbal|라이드|라이드심벌",
    "tom": r"tom|toms|floor|탐|플로어",
    "oh": r"(?:oh|overheads?)(?:l|r|left|right)?|오버헤드",
    "room": r"rooms?(?:l|r|left|right)?|ambience|룸|앰비언스",
    "bass": r"bass(?:di|amp)?|베이스",
    "guitar": r"(?:guitars?|gtr|gt)(?:di|amp)?|기타",
    "lead": r"lead|solo|리드|리드기타",
    "rhythm": r"rhythms?|리듬|리듬기타",
    "vocal": r"vox|vocals?|보컬|코러스",
}


def suggest_role(name):
    tokens = re.split("[^a-z가-힣]+", unicodedata.normalize("NFC", name).lower())
    matches = {
        role
        for role, pattern in _HINTS.items()
        if any(re.fullmatch(pattern, t) for t in tokens)
    }
    if any(a in {"snr", "snare", "sn", "sd"} and b == "b" for a, b in pairwise(tokens)):
        matches.add("bottom")
    if "bottom" in matches:
        matches.discard("snare")
    if "vocal" in matches:
        matches.discard("lead")
    if matches & {"lead", "rhythm", "bass"}:
        matches.discard("guitar")
    if any(a == "bass" and b == "drum" for a, b in pairwise(tokens)):
        matches.discard("bass")
        matches.add("kick")
    if (matches & MICS) - {"drum"}:
        matches.discard("drum")
    return matches.pop() if len(matches) == 1 else "other"


def monitor_matrix(widths):
    """Equal weight per recording. Stereo sides stay separate during playback."""
    if not widths or any(width not in (1, 2) for width in widths):
        raise ValueError("Select mono or stereo recordings")
    gain = 1 / len(widths)
    if 2 not in widths:
        return [[gain] for _ in widths]
    rows = []
    for width in widths:
        if width == 1:
            rows.append([gain, gain])
        else:
            rows.extend(([gain, 0], [0, gain]))
    return rows


def channel_groups(tracks, instrument="drums"):
    """Map chosen recordings to zero-based columns of the linked sample array."""
    groups = {}
    offset = 0
    for track in tracks:
        stop = offset + track["channels"]
        role = instrument
        if instrument == "drums":
            role = track["role"] if track["role"] in MICS else "drum"
        groups.setdefault(role, []).extend(range(offset, stop))
        offset = stop
    return groups


def checked_groups(groups, channels):
    """Check flat channel indices. A signal may support several measurements."""
    if not isinstance(groups, dict):
        raise ValueError("Expected channel groups")
    result = {}
    for key, indices in groups.items():
        if (
            not isinstance(key, str)
            or not key.strip()
            or not isinstance(indices, (tuple, list))
            or any(type(c) is not int or not 0 <= c < channels for c in indices)
            or len(indices) != len(set(indices))
        ):
            raise ValueError("Invalid channel group")
        if indices:
            result[key] = list(indices)
    return result


def drum_groups(groups, channels):
    """Adapt confirmed roles to the legacy drum measurements, never file positions."""
    out = checked_groups(groups, channels)
    if "close" not in out:
        close = {
            c
            for key in ("kick", "snare", "bottom", "hat", "ride")
            for c in out.get(key, [])
        }
        if close:
            out["close"] = sorted(close)
    return out


def fade_groups(groups, channels, rate):
    """Use available drum profiles and keep uncovered channels at full bandwidth."""
    known = drum_groups(groups, channels)
    selected = {
        name: known[name]
        for name in ("tom", "oh", "close")
        if name in known and (name != "oh" or rate > 30000)
    }
    covered = {c for ids in selected.values() for c in ids}
    remaining = [i for i in range(channels) if i not in covered]
    if remaining:
        selected["full"] = remaining
    return selected
