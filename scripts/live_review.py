"""Session-scoped listening cues. No playback, decision or export authority."""

import secrets
import unicodedata
from contextlib import contextmanager
from pathlib import Path

from project_link import HOME, atom, current_share, read
from timing_map import song_grid
from track_index import TrackIndex, identity


def shared(home, token, project=None):
    record = current_share(home)
    binding = record.get("binding") or {}
    if (
        not token
        or not binding
        or record.get("data", {}).get("token") != token
        or (project and binding.get("project") != project)
    ):
        raise ValueError("The shared project changed. Refresh the player.")
    return record


def window(data, first, last):
    if (
        type(first) is not int
        or type(last) is not int
        or not 1 <= first <= last <= 10000
    ):
        raise ValueError("Check the bar numbers.")
    rate, frames = data["rate"], data["frames"]
    grid = song_grid(data, rate, frames)

    def sample(bar):
        return grid.sample(bar) if grid else round(rate * 240 / data["bpm"] * (bar - 1))

    start, end = sample(first), min(sample(last + 1), frames)
    if not 0 <= start < end or sample(last) >= frames or end - start > rate * 20:
        raise ValueError("Select up to 20 seconds within the song.")
    return start, end, [sample(bar) - start for bar in range(first, last + 1)]


def take_arguments(active):
    data = active["data"]
    index = TrackIndex(Path(active["scope"]))
    keys = {}
    for path in index.files():
        name = unicodedata.normalize("NFC", str(path.relative_to(index.root)))
        if name in keys:
            raise ValueError("Ambiguous recording.")
        if str(path) in active["binding"]["files"]:
            keys[name] = identity(path)
    roles = {t["name"]: t["role"] for t in data["tracks"]}
    return {
        "instrument": data["instrument"],
        "bpm": data["bpm"],
        "recordings": [keys[name] for name in data["targets"]],
        "reference": keys[data["reference"]] if data.get("reference") else None,
        "roles": [roles[name] for name in data["targets"]],
        "style": data.get("style"),
        "tempo_changes": data.get("tempoChanges"),
        "downbeat_frame": data.get("downbeatFrame") or 0,
        "confirmed": True,
    }


@contextmanager
def measuring(home, token, first, last):
    snapshot = shared(home, token)
    window(snapshot["data"], first, last)
    activity = {
        "token": token,
        "id": secrets.token_hex(12),
        "first": first,
        "last": last,
    }
    path = home / "DesktopLink/activity.json"
    atom(path, {**activity, "stage": "measuring"})
    try:
        yield snapshot
        shared(home, token)
    except BaseException:
        if read(path).get("id") == activity["id"]:
            atom(path, {**activity, "stage": "failed"})
        raise
    else:
        if read(path).get("id") == activity["id"]:
            atom(path, {**activity, "stage": "measured"})


def envelope(req, home=HOME):
    """Read one bounded passage locally. Never send waveform samples to MCP."""
    import numpy as np

    from studio import audio_io

    active = shared(home, req["token"], req["project"])
    path = home / "DesktopLink/activity.json"
    cue = read(path)
    if not cue.get("id") or cue["id"] != req["id"] or cue["token"] != req["token"]:
        return {}
    data = active["data"]
    start, end, markers = window(data, cue["first"], cue["last"])
    take = take_arguments(active)
    index = TrackIndex(Path(active["scope"]))
    target = index.resolve(take["recordings"][0])
    samples, rate = audio_io.read(
        target, start=start, stop=end, dtype="float32", always_2d=True
    )
    if (
        len(samples) != end - start
        or rate != data["rate"]
        or not np.isfinite(samples).all()
    ):
        raise ValueError("The selected recording changed.")
    # Across channels, retain the larger peak even in opposite polarity.
    step = max(1, (len(samples) + 639) // 640)
    peaks = np.maximum.reduceat(
        np.abs(samples).max(axis=1), np.arange(0, len(samples), step)
    )
    peaks /= max(float(peaks.max()), 1e-9)
    shared(home, req["token"], req["project"])
    if read(path).get("id") != req["id"]:
        return {}
    return {
        "peaks": np.rint(100 * peaks).astype(int).tolist(),
        "source": data["targets"][0],
        "markers": [k / len(samples) for k in markers],
    }


def validate_reply(req, home=HOME):
    """A comparison may consume only the unmodified current proposal.

    Called with the project locked. Never acquire the desktop share lock here.
    """
    if "proposal" not in req:
        return
    snapshot = shared(home, req.get("token"), req["project"])
    reply = read(home / "DesktopLink/reply.json")
    if (
        not req["proposal"]
        or req["proposal"] != reply.get("id")
        or req["token"] != reply.get("token")
        or req.get("sections") != reply.get("sections")
        or req.get("revision") != snapshot["data"]["revision"]
    ):
        raise ValueError("The proposal changed. Check the latest suggestion.")
