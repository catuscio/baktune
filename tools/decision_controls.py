"""One-factor drum controls with measured readback. This file is owner-only."""

import json

import numpy as np
from decision_audio import source_hash
from decision_score import fingerprint, frame, validate

FINDINGS = ("timing", "level", "arrival", "unchanged")
PROBES = ("same_level_time_swap", "same_time_level_swap", "check_mic_lag", "null_pair")


def sound(rate, shift, gain, lag):
    """Two locked dry channels. Only the middle hit can be manipulated."""
    pcm = np.zeros((rate, 2), dtype="<i4")
    for pos in [225, 500 + shift, 775]:
        for mic in range(2):
            target = pos not in (225, 775)
            delay = mic * (lag if target else 4)
            level = (2**20) * 10 ** ((gain if target else 0) / 20) / (1 + mic)
            t = np.arange(frame(36, rate)) / rate
            wave = np.exp(-200 * t) * np.cos(2 * np.pi * 110 * t)
            start = frame(pos + delay, rate)
            pcm[start : start + len(t), mic] = np.rint(wave * level)
    return pcm


def observe(pcm, rate):
    i, j = frame(350, rate), frame(650, rate)
    peak = np.abs(pcm[i:j]).argmax(axis=0) + i
    return [int(x) * 1000 / rate for x in peak] + [
        round(float(20 * np.log10(pcm[peak[0], 0] / 2**23)), 3)
    ]


def control(shift=0, gain=0, lag=4, anchor="lead", rate=48000):
    """Return the private case, constructed witness, dry source and channel map."""
    changed = [shift != 0, gain != 0, lag != 4]
    if (
        sum(changed) > 1
        or anchor not in ("grid", "lead")
        or max(abs(shift), abs(lag)) > 80
        or abs(gain) > 12
    ):
        raise ValueError("expected one controlled perturbation")
    effect = changed.index(True) if any(changed) else 3
    before = sound(rate, 0, 0, 4)
    pcm = sound(rate, shift, gain, lag)
    a, b, c = observe(before, rate)
    d, e, f = observe(pcm, rate)
    task = {
        "question": f"A and B are copies. At most one factor changed in B: onset, common level, or far-mic lag. Identify it or the null, then select its specific check. Give B close time minus A close time, B far minus B close, and B minus A close level. Put B's close hit on {anchor} within 1 ms, preserving both neighbors. Keep an already aligned hit. No gain changes.",
        "rate": rate,
        "readings": {
            "A": a,
            "A_far": b,
            "A_db": c,
            "B": d,
            "B_far": e,
            "B_db": f,
            "lead": 500,
            "grid": 484,
            "prev": 225,
            "next": 775,
        },
        "events": ["prev", "B", "next"],
        "findings": list(FINDINGS),
        "tests": list(PROBES),
        "references": ["lead", "grid"],
    }
    spec = {
        "rate": rate,
        "zero": 0,
        "fixed": [],
        "groups": {"close": [0], "tom": [0], "oh": [1]},
    }
    delta = task["readings"][anchor] - d
    move = abs(delta) > 1
    action = "move" if move else "keep"
    claim = [FINDINGS[effect], "isolated", PROBES[effect]]
    case = {
        "unit": "drum_control",
        "source": "control",
        "first": "base",
        "input": fingerprint(task),
        "task": task,
        "audio": source_hash(pcm, spec),
        "key": {
            "accept": [claim],
            "contrasts": [
                ["B", "A", 0.05],
                ["B_far", "B", 0.05],
                ["B_db", "A_db", 0.05],
            ],
            "reference": anchor,
            "actions": [action],
            "protected": [0, 2],
            "bounds": [[1, 1, delta - 1, delta + 1]],
            "history_ms": None,
        },
    }
    witness = {
        "finding": claim[0],
        "basis": claim[1],
        "test": claim[2],
        "reference": anchor,
        "evidence": [shift, lag, gain],
        "action": action,
        "moves_ms": [0, delta, 0] if move else [],
    }
    validate(case)
    return case, json.dumps(witness), pcm, spec
