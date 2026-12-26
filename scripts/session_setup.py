"""Turn scoped inventory IDs into a proposal for the musician's import form."""

import hashlib
import json
import re
import secrets
from pathlib import Path

from core.tracks import ROLES, TARGETS, accompaniment, playing_style
from models import registry
from project_link import atom, folder, read
from track_index import TrackIndex, identity


def fingerprint(scanned):
    return {t["id"]: identity(Path(t["path"])) for t in scanned["tracks"]}


def beat_settings():
    """Only a selected beat mode and its runtime affect a pulse estimate."""
    signature, generation = registry.snapshot()
    beats = tuple(row for row in signature if row[0] in registry.BEATS)
    if beats:
        beats += tuple(row for row in signature if row[0] == "runtime")
    return beats, generation


def _beat_key(signature):
    return hashlib.sha256(json.dumps(signature).encode()).hexdigest()


def retire_estimate(home):
    """The connection serializes setup writers. A retry can change the verdict
    even without any preference change, for example after a worker timeout.
    """
    path = home / "DesktopLink/setup.json"
    if read(path).get("hint", {}).get("estimated"):
        atom(path, {})


def suggest(
    home,
    instrument,
    recordings,
    bpm,
    reference=None,
    roles=None,
    style=None,
    *,
    estimated_from=(),
    settings=None,
):
    from projects import scan

    scope = folder(home)
    if not scope:
        raise ValueError("Select recordings before proposing a setup.")
    index = TrackIndex(Path(scope))
    if instrument not in TARGETS or not 30 <= bpm <= 300:
        raise ValueError("Confirm the instrument and recording tempo (30–300 BPM).")
    if instrument == "drums" and style:
        raise ValueError("Omit the playing style for drums.")
    technique = playing_style({"instrument": instrument, "style": style})
    roles = roles or {}
    keys = [*recordings, *([reference] if reference else [])]
    if not recordings or any(
        not re.fullmatch("@[a-f0-9]{12}", k) for k in [*keys, *roles]
    ):
        raise ValueError("Use @IDs from this song's compact inventory.")
    if not set(roles.values()) <= ROLES:
        raise ValueError("Choose a known track role.")
    scanned = scan(scope)
    snapshot = fingerprint(scanned)
    by_key = {snapshot[t["id"]]: t for t in scanned["tracks"]}
    if (
        len(by_key) != len(snapshot)
        or not {*keys, *roles, *estimated_from} <= by_key.keys()
    ):
        raise ValueError("The recordings changed. Refresh the inventory.")
    index.known.update({k: Path(t["path"]) for k, t in by_key.items()})
    index.check(keys)
    for k, role in roles.items():
        by_key[k]["role"] = role
    anchor = by_key[recordings[0]]
    for key in recordings:
        t = by_key[key]
        if t["role"] not in TARGETS[instrument] or (
            t["role"] == "other" and key not in roles
        ):
            raise ValueError("Confirm this recording's role with the musician first.")
        if not t["eligible"] or (t["rate"], t["frames"]) != (
            anchor["rate"],
            anchor["frames"],
        ):
            raise ValueError("Use matching full-length 24-bit or float WAVs.")
    if reference:
        ref = by_key[reference]
        if (
            ref["role"] not in accompaniment(instrument)
            or ref["rate"] != anchor["rate"]
            or ref["channels"] not in (1, 2)
        ):
            raise ValueError("Choose a separate reference at the same sample rate.")
    hint = {
        "id": secrets.token_hex(16),
        "instrument": instrument,
        "microphones": [by_key[key]["id"] for key in recordings],
        "roles": {t["id"]: t["role"] for t in scanned["tracks"]},
        "reference": by_key[reference]["id"] if reference else "",
        "bpm": bpm,
        "estimated": bool(estimated_from),
        "style": technique or "",
    }
    if folder(home) != scope or fingerprint(scanned) != snapshot:
        raise ValueError("The recordings changed. Refresh the inventory.")
    record = {"tracks": snapshot, "hint": hint}
    if estimated_from:
        if settings is None or settings != beat_settings():
            raise ValueError("Beat settings changed. Retry the setup suggestion.")
        record["beat_key"] = _beat_key(settings[0])
    atom(home / "DesktopLink/setup.json", record)
    return {
        "requires_confirmation": True,
        "recordings": len(recordings),
        "instrument": instrument,
    }


def proposal(home, scanned):
    """A hint never confirms grouping and expires if any file changes."""
    return matching_hint(home, scanned["folder"], fingerprint(scanned))


def matching_hint(home, scope, snapshot):
    """Poll metadata only. Creation checks every recording identity again."""
    if not scope or not snapshot or scope != folder(home):
        return None
    record = read(home / "DesktopLink/setup.json")
    if record and record.get("tracks") == snapshot:
        hint = record["hint"]
        if hint.get("estimated"):
            # Older automatic drafts lack provenance. Manual drafts still work.
            settings = beat_settings()
            if (
                record.get("beat_key") != _beat_key(settings[0])
                or settings != beat_settings()
            ):
                return None
        return hint
    return None
