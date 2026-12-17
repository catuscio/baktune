"""Track roles describe observations. Only explicit selection links a performance."""

import re
import unicodedata
from itertools import pairwise

MICS = {"kick", "snare", "bottom", "hat", "tom", "oh", "room", "drum"}
REFERENCES = ("rhythm", "lead", "bass", "guitar", "backing", "vocal")
BACKING = set(REFERENCES)
ROLES = MICS | BACKING | {"other", "skip"}

# These are suggestions for the import form, never a source of edit membership.
_HINTS = {
    "bottom": r"bottom|btm|snb|스네어하단|바텀",
    "kick": r"kick|bd|킥|bassdrum",
    "snare": r"snare|sd|sn|snt|스네어",
    "hat": r"hh|hihat|hat|하이햇",
    "tom": r"tom|toms|floor|탐|플로어",
    "oh": r"oh|overheads?|ohl|ohr|오버헤드",
    "room": r"rooms?|ambience|룸|앰비언스",
    "bass": r"bass|베이스",
    "guitar": r"guitars?|gtr|gt|기타",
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
    if "bottom" in matches:
        matches.discard("snare")
    if "vocal" in matches:
        matches.discard("lead")
    if matches & {"lead", "rhythm", "bass"}:
        matches.discard("guitar")
    if any(a == "bass" and b == "drum" for a, b in pairwise(tokens)):
        matches.discard("bass")
        matches.add("kick")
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


def channel_groups(tracks):
    """Map chosen recordings to zero-based columns of the linked sample array."""
    groups = {}
    offset = 0
    for track in tracks:
        stop = offset + track["channels"]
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
            c for key in ("kick", "snare", "bottom", "hat") for c in out.get(key, [])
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
