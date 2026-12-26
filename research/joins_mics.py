"""Isolated CC BY multi-mic splice comparison. See joins_mics.md."""

import argparse
import hashlib
import json
from collections import defaultdict
from importlib import import_module
from itertools import islice
from pathlib import Path

import kit_articulations as art
import kit_external as kit
import numpy as np
from scipy.signal import butter, sosfiltfilt

from adaptive_joins import refine
from group_edits import sections

sf = import_module("soundfile")

CRO_DIGEST = "b1e14d07e8221a243604bfda26f683b2f97918a740e72f34d9f8471caa6c969d"
BANDS = ((38, 215), (290, 3300), (4200, 15500))
ACTIVE = 10 ** (-65 / 10)


def crocell(root):
    kit.verify(root.glob("*.wav"), CRO_DIGEST)
    samples = defaultdict(list)
    for path in sorted(root.glob("*.wav")):
        x, rate = sf.read(path, dtype="float32")
        if rate != 48000 or x.shape[1] != 15:
            raise ValueError("Expected original 15-channel recordings")
        role = art.CRO[path.stem.split("-", 1)[1]]
        ref = {
            "kick": 5,
            "snare": 12,
            "tom": 13,
            "ride": 10,
            "bell": 10,
            "crash": 9,
        }.get(role, 4)
        v = abs(x[:, ref])
        onset = int(np.argmax(v >= 0.10 * v.max()))
        # Room L/R, overhead L/R, snare top/bottom, kick inside, hat, tom.
        samples[role].append(
            (v.max(), onset, x[: rate * 2, [0, 1, 8, 9, 12, 11, 5, 4, 13]].T.copy())
        )
    return {k: sorted(v, key=lambda r: r[0]) for k, v in samples.items()}


def scene(notes, bank, rate):
    # Prefer a snare near 10 s with no close neighbours except near-unisons.
    times = np.array([t for t, _, _ in notes])
    eligible = [
        i
        for i, t in enumerate(times)
        if 2 <= t <= 19
        and not np.any((abs(times - t) > 0.010) & (abs(times - t) < 0.080))
    ]
    target = min(eligible, key=lambda i: (notes[i][1] != "snare", abs(times[i] - 10)))
    channels = bank["snare"][0][2].shape[0]
    x = np.zeros((rate, channels), dtype="f")
    hits = []
    for pos, (time, instrument, v) in enumerate(notes):
        role = instrument
        if role not in bank:
            if role not in art.HATS:
                continue
            role = "hat"
        rows = bank[role]
        _, lead, y = rows[round((v - 1) * (len(rows) - 1) / 126)]
        at = round((time - times[target]) * rate) + rate // 2
        if 0 <= at < rate:
            hits.append(at)
        start = at - lead
        lo, hi = max(0, start), min(rate, start + min(y.shape[1], 2 * rate))
        if hi <= lo:
            continue
        audio = y[:, lo - start : hi - start].T
        if role == "open":
            choke = next(
                (t for t, k, _ in notes[pos + 1 :] if k in ("closed", "pedal")), None
            )
            if choke is not None:
                stop = at + round((choke - time) * rate)
                audio = (
                    audio
                    * np.clip(1 - (np.arange(lo, hi) - stop) / (0.018 * rate), 0, 1)[
                        :, None
                    ]
                )
        x[lo:hi] += audio
    return x, np.unique(hits)


def cases(args):
    schedules = list(islice(art.schedules(args.midi, "reserve"), 24))
    for name, rate, layouts in (
        ("drs", 44100, [("snare", [2], {}), ("six", list(range(6)), {"tom": [5]})]),
        (
            "cro",
            48000,
            [
                ("snare", [4], {}),
                ("oh", [2, 3], {"oh": [0, 1]}),
                ("nine", list(range(9)), {"room": [0, 1], "oh": [2, 3], "tom": [8]}),
            ],
        ),
    ):
        bank = kit.library(args.drs) if name == "drs" else crocell(args.cro)
        for i, (notes, _) in enumerate(schedules):
            full, hits = scene(notes, bank, rate)
            for layout, ids, groups in layouts:
                x = full[:, ids].copy()
                x *= 0.65 / np.max(abs(x))
                x.flags.writeable = False
                for sign in (-1, 1):
                    shift = sign * (6, 11, 15, 19)[i % 4]
                    row = {
                        "first": 1,
                        "last": 1,
                        "beat": 3,
                        "sample": rate // 2,
                        "ms": shift,
                    }
                    edits = sections([row], 240, rate, rate, "en")["1"]["versions"]["B"]
                    yield f"{name}-{layout}/{i}/{shift}", x, hits, groups, rate, edits


def classic(x, edits, matched):
    """Fink-style tangent ratio with one correlation for the entire linked group."""
    z = np.empty_like(x)
    cursor = prev = 0
    for p, d, n, _ in edits:
        z[cursor:p] = x[cursor - prev : p - prev]
        a = x[p - prev : p - prev + n].astype(float)
        b = x[p - d : p - d + n].astype(float)
        theta = np.linspace(0, np.pi / 2, n)[:, None]
        u, v = np.cos(theta), np.sin(theta)
        rho = 0.0
        if matched:
            rho = np.sum(a * b) / max(1e-20, np.sqrt(np.sum(a * a) * np.sum(b * b)))
            rho = np.clip(rho, -0.95, 1)
        z[p : p + n] = (u * a + v * b) / np.sqrt(1 + 2 * rho * u * v)
        cursor, prev = p + n, d
    z[cursor:] = x[cursor:]
    return z


def errors(dry, out, edits, rate, half_ms):
    """Measure departure from interpolated dry-arm power at each seam."""
    prev = 0
    half = round(rate * half_ms / 1000)
    rows = []
    for p, d, n, _ in edits:
        idx = p + n // 2 + np.arange(-half, half)
        w = np.sin(np.pi / 2 * np.clip((idx - p) / (n - 1), 0, 1))[:, None] ** 2
        a, b = dry[idx - prev], dry[idx - d]
        expected = np.mean((1 - w) * a * a + w * b * b, axis=0)
        actual = np.mean(out[idx] ** 2, axis=0)
        delta = 10 * np.log10((actual + 1e-8) / (expected + 1e-8))
        rho = np.sum(a * b, axis=0) / np.maximum(
            1e-16, np.sqrt(np.sum(a * a, axis=0) * np.sum(b * b, axis=0))
        )
        rows.append(
            np.stack(
                (
                    np.where(expected >= ACTIVE, delta, np.nan),
                    10 * np.log10(np.maximum(expected, 1e-16)),
                    rho,
                )
            )
        )
        prev = d
    return np.stack(rows)


def detail(index, shape, levels, corr):
    b, j, c = map(int, np.unravel_index(index, shape))
    return {
        "hz": BANDS[b],
        "seam": j,
        "channel": c,
        "ref_db": levels[b, j, c],
        "cosine": corr[b, j, c],
    }


def metrics(x, renders, rate):
    # Append the equal mono fold and two extra channels for the first
    # pair's mid and side signals, used only to assess stereo balance.
    def expand(a):
        if a.shape[1] == 1:
            return a
        return np.column_stack(
            (a, a.mean(1), 0.5 * (a[:, 0] + a[:, 1]), 0.5 * (a[:, 0] - a[:, 1]))
        )

    expanded = [expand(a) for a in [x, *[z for _, z in renders.values()]]]
    tracks = np.column_stack(expanded)
    result = defaultdict(list)
    for low, high in BANDS:
        sos = butter(3, (low, high), fs=rate, btype="bandpass", output="sos")
        dry, *wet = np.split(sosfiltfilt(sos, tracks, axis=0), len(expanded), axis=1)
        for (method, (edits, _)), y in zip(renders.items(), wet, strict=True):
            result[method].append(errors(dry, y, edits, rate, 6))
    for (method, (edits, y)), out in zip(renders.items(), expanded[1:], strict=True):
        matrix, levels, corr = np.moveaxis(np.stack(result[method]), 2, 0)
        stereo = x.shape[1] > 1
        values = matrix[:, :, :-2] if stereo else matrix
        loss = max(0.0, -np.nanmin(values))
        gain = max(0.0, np.nanmax(values))
        # Change in mid/side energy balance, excluding inactive terms.
        balance = (
            abs(matrix[:, :, -2] - matrix[:, :, -1]) if stereo else np.array([np.nan])
        )
        tilt = abs(values[2] - values[0])
        tail = errors(expanded[0].astype(float), out.astype(float), edits, rate, 30)[
            :, 0
        ]

        loud = abs(values)[levels[:, :, : values.shape[2]] >= -50]
        yield (
            method,
            {
                "deepest": detail(np.nanargmin(values), values.shape, levels, corr),
                "highest": detail(np.nanargmax(values), values.shape, levels, corr),
                "loud": float(np.max(loud)) if loud.size else None,
                "peak": max(loss, gain),
                "loss": loss,
                "gain": gain,
                "tilt": float(np.nanmax(tilt)) if np.isfinite(tilt).any() else None,
                "balance": float(np.nanmax(balance))
                if np.isfinite(balance).any()
                else None,
                "tail": float(np.nanmax(abs(tail[:, : x.shape[1]]), initial=0)),
                "overload": int(np.max(abs(y)) >= 1),
            },
        )


def summary(rows):
    out = {"cases": len(rows), "overload": sum(v["overload"] for _, v in rows)}
    for field in ("peak", "loss", "gain", "tilt", "balance", "tail", "loud"):
        valid = [(k, v[field]) for k, v in rows if v[field] is not None]
        if not valid:
            continue
        values = np.array([v for _, v in valid])
        out[field] = {
            "median": np.median(values),
            "p90": np.quantile(values, 0.9),
            "max": values.max(),
            "case": valid[int(values.argmax())][0],
            "measured": len(values),
            "above3": int(sum(values > 3)),
        }
    return out


def run(args):
    digest = hashlib.sha256()
    groups = defaultdict(lambda: defaultdict(list))
    flags = defaultdict(int)
    audit = {}
    for key, x, hits, roles, rate, edits in cases(args):
        digest.update(
            x.tobytes() + json.dumps([key, hits.tolist(), roles, rate, edits]).encode()
        )
        chosen, z, review = refine(
            x,
            edits,
            rate,
            hits,
            "drums",
            rate // 2,
            tempo=240,
            groups=roles,
            with_audio=True,
        )
        if review["integrity"] != "PASS" or [e[1] for e in edits] != [
            e[1] for e in chosen
        ]:
            raise ValueError("Movement changed")
        flags[review["status"]] += 1
        for section in ("phase", "decay"):
            flags[section + "_" + review[section]["status"]] += 1
        renders = {"engine": (chosen, z)}
        for placement, plan in (("fixed", edits), ("same", chosen)):
            for matched in (False, True):
                renders[placement + ("_matched" if matched else "_power")] = (
                    plan,
                    classic(x, plan, matched),
                )
        for method, row in metrics(x, renders, rate):
            for scope in ("all", key.split("/")[0]):
                groups[scope][method].append((key, row))
            if method == "engine":
                audit[key] = {
                    **row,
                    "status": review["status"],
                    "warnings": review["warnings"],
                    "edits": chosen,
                }
            if method == "engine" and review["status"] == "PASS" and row["peak"] > 3:
                flags["pass_over3"] += 1
    return {
        "sha256": digest.hexdigest(),
        "review": flags,
        "engine_cases": audit,
        "results": {
            scope: {k: summary(v) for k, v in methods.items()}
            for scope, methods in groups.items()
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("drs", "cro", "midi"):
        p.add_argument(name, type=Path)
    print(json.dumps(run(p.parse_args()), indent=2, sort_keys=True))
