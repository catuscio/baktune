"""Paired finger-bass screening, no edits. Store per-take results locally."""

import argparse
import io
import itertools
import json
from collections import Counter, defaultdict
from contextlib import nullcontext
from pathlib import Path
from time import process_time
from unittest.mock import patch

import numpy as np
from bass_change import add_inputs
from bass_change_nn import inputs
from bass_release import cases
from groove_transfer import match
from scipy.io.wavfile import write

import performance_analysis as pa
from core import bass_contact
from core.quantize import _playable, plan
from evaluate_onsets import pair
from studio import audio_io


def overlaps(seed):
    """A weak note over an earlier coincident, detuned or changing pitch."""
    rng = np.random.default_rng(seed + 715091)
    rate = (16000, 24000, 44100, 48000)[seed % 4]
    q = rate // 5
    start = [q]
    for _ in range(9):
        start.append(start[-1] + round(rate * rng.uniform(0.15, 0.32)))
    y = np.zeros(start[-1] + rate)
    f = rng.uniform(39, 136)
    for i, p in enumerate(start):
        same = (seed // 4) % 3
        freq = (
            f
            if same == 0
            else f * 2 ** (rng.normal(0, 0.15) / 12)
            if same == 1
            else f * 2 ** (rng.integers(-3, 10) / 12)
        )
        length = round(rate * rng.uniform(0.28, 0.85))
        t = np.arange(length) / rate
        phase = (
            2 * np.pi * freq * t
            + rng.uniform(-np.pi, np.pi)
            + rng.uniform(0, 0.1) * np.sin(2 * np.pi * t * rng.uniform(3, 12))
        )
        tone = sum(
            rng.uniform(0.75, 1.25) * np.sin(k * phase) * k**-1.8
            for k in range(1, rng.integers(3, 12))
        )
        note = (
            tone
            * (1 - np.exp(-t / rng.uniform(0.001, 0.016)))
            * np.exp(-rng.uniform(1, 6) * t)
            * np.minimum(1, (length / rate - t) / 0.06)
        )
        y[p : p + length] += note * (rng.uniform(0.025, 0.35) if i % 2 else 0.9)
    y += rng.normal(0, rng.uniform(0, 0.0004), len(y))
    return "overlap", y, rate, np.array(start) / rate


def decoy(seed):
    rng = np.random.default_rng(510901 + seed)
    r = [16000, 24000, 44100, 48000, 96000][seed % 5]
    p = np.rint(r * np.cumsum(rng.uniform(0.165, 0.34, 9))).astype(int)
    u = np.arange(round(0.31 * r)) / r
    x = np.zeros(p[-1] + r)
    same = seed % 2 == 0
    f0 = rng.uniform(45, 110)
    volume = rng.uniform(0.002, 0.04)
    for q in p:
        f = f0 if same else f0 * 2 ** (rng.integers(-5, 8) / 12)
        phase = 2 * np.pi * f * u
        note = sum(np.sin(i * phase + rng.uniform(0, 6)) / i**1.6 for i in range(1, 10))
        note *= (
            np.minimum(1, u / rng.uniform(0.001, 0.008))
            * np.exp(-rng.uniform(4, 9) * u)
            * np.minimum(1, (u[-1] - u) / 0.05)
        )
        note += rng.normal(0, 0.03, len(u)) * np.exp(-u / 0.003)
        x[q : q + len(u)] += note
        # unpitched string squeak 5-25ms before clean pluck
        at = q - round(r * rng.uniform(0.005, 0.025))
        x[at : at + len(u)] += rng.normal(0, volume, len(u)) * np.exp(
            -u / rng.uniform(0.0005, 0.004)
        )
    x += rng.normal(0, 0.0005, len(x))
    return "decoy", x, r, p / r


def measure(g, k, path, t, plans=False, *, later=False):
    info = audio_io.info(path)
    r = info.samplerate
    n = info.frames
    rec = []

    # Replay the prior curvature experiment independently of late edges.
    def unchanged(y, r, points, accepted):
        return accepted

    ablation = patch.object(
        bass_contact, "_later" if later else "_supplement", unchanged
    )
    original = []
    old = None
    for mode, context in enumerate((ablation, nullcontext())):
        origins = {}
        if isinstance(path, io.BytesIO):
            path.seek(0)
        prior = (
            nullcontext() if later else patch.object(bass_contact, "_later", unchanged)
        )
        with context, prior:
            a = process_time()
            data = pa._measure(path, 100, None, "bass", "finger", origins=origins)
            cost = process_time() - a
        p = data[0]
        rows, _ = pa._measurements(
            data, [], "bass", r, n, 100, None, n, start=0, style="finger"
        )
        eligible = [i["editable"] for i in rows]
        raw = [origins.get(q, q) for q in p]
        if mode == 0:
            old = (raw, eligible)
            original = list(p)
        assert old == (raw, eligible)
        assert p == sorted(set(p))
        assert all(a in (b, body) for a, b, body in zip(original, p, raw, strict=True))
        stats = defaultdict(
            float,
            labels=len(t),
            moves=sum(i != j for i, j in zip(p, original, strict=True)),
            cpu=cost,
        )
        linked = {i for _, i in match(t, np.asarray(p) / r, 0.05 + 1e-11)}
        stats["nearby"] = sum(
            i not in linked
            and (
                (i > 0 and a - p[i - 1] < 0.12 * r)
                or (i + 1 < len(p) and p[i + 1] - a < 0.12 * r)
            )
            for i, a in enumerate(p)
        )
        for pre, v in [
            ("t", p),
            ("e", [a for a, b in zip(p, eligible, strict=True) if b]),
        ]:
            stats[pre] = len(v)
            for ms in [2, 5, 10, 20, 30, 50]:
                stats[pre + str(ms)] = len(pair(t, np.array(v) / r, ms))
        if plans:
            links = {i: j for j, i in match(t, np.array(raw) / r, 0.05 + 1e-11)}
            for delay in [0, 20]:
                refs = [
                    round((s + 0.001 * delay * (-1) ** i * (i % 5 == 0)) * r)
                    for i, s in enumerate(t)
                ]
                moves = plan(rows, refs, r, n, require_match=True, origins=origins)
                for i, (ref, _, shift) in enumerate(moves):
                    d = shift
                    if not d or not _playable(rows[i], d, r, n, 100, None):
                        d = 0
                    key = str(delay)
                    if d:
                        stats[key + "moved"] += 1
                        stats[key + "unpaired"] += int(i not in links)
                        stats[key + "other"] += int(
                            i in links and ref != refs[links[i]]
                        )
                        assert (
                            abs(p[i] - ref) * 1000 > 7 * r
                            and abs(raw[i] - ref) * 1000 > 7 * r
                        )
                    if i not in links:
                        continue
                    stats[key + "n"] += 1
                    err = p[i] - refs[links[i]]
                    stats[key + "pre"] += abs(err) * 1000 / r
                    stats[key + "post"] += abs(err + d) * 1000 / r
                    stats[key + "worse"] += int(abs(err + d) > abs(err))
                    stats[key + "near"] += int(bool(d) and abs(err) * 1000 <= 7 * r)
        rec.append(stats)
    return [g, k, *rec]


def stream(a):
    if a.synthetic:
        a.stops = a.damped = True
        if any(
            [
                a.first,
                a.fresh,
                a.confirm,
                a.final,
                a.holdout,
                a.retest,
                a.idmt,
                a.urmp,
                a.cello,
            ]
        ):
            raise ValueError("Run the controls separately")
        for key, y, r, t in itertools.chain(
            cases(a), map(overlaps, range(960)), map(decoy, range(360))
        ):
            w = io.BytesIO()
            write(w, r, y.astype("f"))
            w.seek(0)
            yield "synth", key, w, t
    else:
        yield from inputs(a)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    add_inputs(cli)
    for key in ("urmp", "cello", "yr"):
        cli.add_argument("--" + key, type=Path)
    for key in ("synthetic", "plans", "later"):
        cli.add_argument("--" + key, action="store_true")
    cli.add_argument("--report", type=Path, nargs="+")
    a = cli.parse_args()
    if a.report:
        groups = {}
        for path in a.report:
            for line in path.read_text().splitlines():
                g, k, before, after = json.loads(line)
                for name in (g, "filo48") if g in ("filo", "final") else (g,):
                    base, cur = groups.setdefault(name, (Counter(), Counter()))
                    base.update(before)
                    cur.update(after)
        print(json.dumps(groups, indent=2))
        raise SystemExit
    for g, k, path, t in stream(a):
        print(json.dumps(measure(g, k, path, t, a.plans, later=a.later)), flush=True)
