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
