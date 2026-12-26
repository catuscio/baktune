"""Offline synthetic paired preference + ABX study. Protocol in listening.md."""

import argparse
import hashlib
import io
import json
import os
import platform
import random
import secrets
import subprocess
import sys
from pathlib import Path

import numpy as np
import scipy
from scipy.io import wavfile
from scipy.stats import binomtest

BASE = "2af9c1126a110c1321de6fe4821025d4ea2aa0b678d57a1ee8210fd2a386430e"
FINAL = "e8d2928f1eab480dd93f59553e2486ab3633661f6ca86b399c2c8bd86050ef43"
FIXTURE = "689ec8cccb8df4c6e6ca796d77ec728b639e15711a6755f72c387d8d32b713b2"
STIMULI = {
    BASE: "1c071c2335fa50e84e9a4c75c03a86f159a3e079bce62e826e00d69c62c9d195",
    FINAL: "5e79abed659c1ad63fded64ea692522b02f89b29364074990c788a27aa60ad24",
}
RATE = 48000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return json.dumps(data, sort_keys=True, allow_nan=False).encode()


def save(path, data):
    with path.open("xb") as handle:
        handle.write(encode(data) + b"\n")


def load(path):
    return json.loads(path.read_bytes())


def wave(x):
    # Shared fixed gain, no individual loudness normalization or processing.
    require(
        x.shape == (RATE, 1) and np.isfinite(x).all() and abs(x).max() <= 1,
        "Invalid mono",
    )
    buf = io.BytesIO()
    wavfile.write(buf, RATE, np.rint(x * 16384).astype("<i2"))
    return buf.getvalue()


def render(root):
    import joins_transfer as fixture

    import adaptive_joins as engine

    build = digest(Path(engine.__file__).read_bytes())
    require(build in (BASE, FINAL), "Unexpected adaptive_joins revision")
    root.mkdir(mode=0o700)
    cases = []
    for index, (inst, rate, hits, x, edits) in enumerate(fixture.schedules("reserve")):
        if rate != RATE or x.shape[1] != 1:
            continue
        x.flags.writeable = False
        spec = [index, inst, hits.tolist(), edits]
        source = digest(encode(spec) + x.tobytes())
        chosen, y, review = engine.refine(
            x, edits, rate, hits, inst, rate // 2, tempo=240, with_audio=True
        )
        require(
            review["integrity"] == "PASS"
            and not review["newFullScale"]
            and [e[1] for e in chosen] == [e[1] for e in edits],
            "Unsafe render",
        )
        files = {}
        for name, data in (("R", wave(x)), ("Y", wave(y))):
            (root / f"{index}-{name}.wav").write_bytes(data)
            files[name] = digest(data)
        cases.append(
            {
                "spec": spec,
                "source": source,
                "files": files,
                "chosen": chosen,
                "status": review["status"],
                "warnings": review["warnings"],
            }
        )
    # Record imported engine and player source, without local paths.
    parent = Path(engine.__file__).resolve().parents[1]
    modules = {}
    for mod in tuple(sys.modules.values()):
        path = getattr(mod, "__file__", None)
        if path and path.endswith(".py"):
            file = Path(path).resolve()
            for folder in ("scripts", "assets/player"):
                if file.is_relative_to(parent / folder):
                    modules[str(file.relative_to(parent))] = digest(file.read_bytes())
    save(
        root / "render.jsonl",
        {
            "build": build,
            "modules": modules,
            "cases": cases,
            "protocol": protocol(),
            "fixture": digest(Path(fixture.__file__).read_bytes()),
        },
    )


def protocol():
    return [
        digest(Path(__file__).read_bytes()),
        platform.python_version(),
        np.__version__,
        scipy.__version__,
    ]


def paired(old, new):
    require([old["build"], new["build"]] == [BASE, FINAL], "Wrong build pair")
    require(
        old["protocol"] == new["protocol"] == protocol()
        and old["fixture"] == new["fixture"] == FIXTURE,
        "Different environment",
    )
    require(len(old["cases"]) == 24, "Expected 24 reserve cases")
    for arm in (old, new):
        require(
            digest(encode(arm["cases"])) == STIMULI[arm["build"]],
            "Unrecognized stimulus set",
        )
    eligible, excluded = {}, {}
    for first, last in zip(old["cases"], new["cases"], strict=True):
        require(
            first["source"] == last["source"]
            and first["spec"] == last["spec"]
            and first["files"]["R"] == last["files"]["R"],
            "Unpaired source",
        )
        i = first["spec"][0]
        require(i not in eligible and str(i) not in excluded, "Duplicate case")
        if any(item["status"] != "PASS" or item["warnings"] for item in (first, last)):
            excluded[str(i)] = "non-pass"
        elif first["files"]["Y"] == last["files"]["Y"]:
            excluded[str(i)] = "identical"
        else:
            eligible[i] = (first, last)
    require(eligible, "No eligible pairs")
    return eligible, excluded


def schedule(pairs, seed):
    rng = random.Random(seed)
    ids = sorted(pairs)
    rng.shuffle(ids)
    return [(i, rng.choice("AB"), rng.choice("AB")) for i in ids]


def mapping(pair, new, x):
    files = {"R": pair[0]["files"]["R"]}
    for letter in "AB":
        files[letter] = pair[int(letter == new)]["files"]["Y"]
    files["X"] = files[x]
    return files


def pack(old, new, root):
    data = [load(p / "render.jsonl") for p in (old, new)]
    pairs, excluded = paired(*data)
    seed = secrets.token_hex(32)
    root.mkdir(mode=0o700)
    desk = root / "desk"
    desk.mkdir(mode=0o700)
    key = {"seed": seed, "renders": data, "excluded": excluded}
    save(root / "private.jsonl", key)
    for n, (i, arm, x) in enumerate(schedule(pairs, seed)):
        expected = mapping(pairs[i], arm, x)
        for letter in "RABX":
            path = new if (x if letter == "X" else letter) == arm else old
            source = path / f"{i}-{'R' if letter == 'R' else 'Y'}.wav"
            buf = source.read_bytes()
            require(digest(buf) == expected[letter], "Render changed")
            (desk / f"{n:02d}-{letter}.wav").write_bytes(buf)
    manifest = {"count": len(pairs), "commit": digest(encode(key))}
    save(desk / "session.jsonl", manifest)
    print(json.dumps(manifest))


def verify(root):
    key = load(root / "private.jsonl")
    desk = root / "desk"
    manifest = load(desk / "session.jsonl")
    pairs, excluded = paired(*key["renders"])
    require(
        encode(excluded) == encode(key["excluded"])
        and manifest == {"count": len(pairs), "commit": digest(encode(key))},
        "Broken commitment",
    )
    plan = schedule(pairs, key["seed"])
    for n, (i, arm, x) in enumerate(plan):
        for letter, expected in mapping(pairs[i], arm, x).items():
            require(
                digest((desk / f"{n:02d}-{letter}.wav").read_bytes()) == expected,
                "Changed stimulus",
            )
    return plan, manifest["commit"]


def ask(desk, n, letters, prompt, allowed, heard):
    while True:
        choice = input(prompt).strip().upper()
        if choice in allowed and set(letters) - {"R"} <= heard:
            return choice
        if choice in set(letters):
            subprocess.run(
                ["/usr/bin/afplay", str((desk / f"{n:02d}-{choice}.wav").resolve())],
                check=True,
            )
            heard.add(choice)


def listen(desk):
    info = load(desk / "session.jsonl")
    print(
        "Low volume first. R = unmoved reference. / 낮은 음량으로 시작하세요. R은 이동 전 원본입니다."
    )
    with (desk / "answers.jsonl").open("xb") as out:
        for i in range(info["count"]):
            print(f"{i + 1}/{info['count']}")
            heard = set()
            pref = ask(
                desk,
                i,
                "RAB",
                "Play/재생 R A B | Prefer/선호 1=A 2=B 0=tie/동률 > ",
                {"1", "2", "0"},
                heard,
            )
            row = {"commit": info["commit"], "index": i, "pref": pref}
            out.write(encode(row) + b"\n")
            out.flush()
            guess = ask(
                desk,
                i,
                "RABX",
                "Play/재생 R A B X | X matches/같은 소리 1=A 2=B > ",
                {"1", "2"},
                heard,
            )
            out.write(encode({"index": i, "guess": guess}) + b"\n")
            out.flush()
    print("Receipt / 응답 해시", digest((desk / "answers.jsonl").read_bytes()))


def audit(root):
    # A mechanical byte comparator only. Never read or write any answers.
    plan, commit = verify(root)
    rows = []
    for n in range(len(plan)):
        a, b, x = ((root / "desk" / f"{n:02d}-{c}.wav").read_bytes() for c in "ABX")
        require(a != b and x in (a, b), "Invalid ABX triplet")
        rows.extend(
            [
                {"commit": commit, "index": n, "pref": "0"},
                {"index": n, "guess": "1" if x == a else "2"},
            ]
        )
    result = stats(plan, commit, rows)
    require(
        result["abx_correct"] == result["ties"] == len(plan),
        "Synthetic observer failed",
    )
    print("Synthetic audit OK / 모의 검증 통과", len(plan), commit)


def stats(plan, commit, rows):
    count = len(plan)
    require(count and len(rows) == 2 * count, "Incomplete or repeated run")
    correct = wins = ties = 0
    for n, (_, arm, x) in enumerate(plan):
        p, g = rows[2 * n : 2 * n + 2]
        require(
            p == {"commit": commit, "index": n, "pref": p["pref"]}
            and g == {"index": n, "guess": g["guess"]},
            "Session or order changed",
        )
        require(
            p["pref"] in ("0", "1", "2") and g["guess"] in ("1", "2"), "Invalid choice"
        )
        correct += int("-AB"[int(g["guess"])] == x)
        ties += int(p["pref"] == "0")
        wins += int("-AB"[int(p["pref"])] == arm)
    decisive = count - ties
    pref = binomtest(wins, decisive).pvalue if decisive else 1.0
    abx = binomtest(correct, count, alternative="greater").pvalue

    # Two-test Holm adjusted p-values. Retain every preference, even ABX misses.
    def holm(p):
        return min(1.0, max(p, 2 * min(pref, abx)))

    return {
        "n": count,
        "abx_correct": correct,
        "new": wins,
        "old": decisive - wins,
        "ties": ties,
        "abx_holm": holm(abx),
        "preference_holm": holm(pref),
    }


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    for name in ("render", "pack", "listen", "score", "audit"):
        cmd = commands.add_parser(name)
        if name == "pack":
            cmd.add_argument("old", type=Path)
            cmd.add_argument("new", type=Path)
        if name == "score":
            cmd.add_argument("--receipt", required=True)
        cmd.add_argument("root", type=Path)
    args = parser.parse_args()
    if args.cmd == "render":
        render(args.root)
    elif args.cmd == "pack":
        pack(args.old, args.new, args.root)
    elif args.cmd == "listen":
        listen(args.root)
    elif args.cmd == "audit":
        audit(args.root)
    else:
        plan, commit = verify(args.root)
        raw = (args.root / "desk/answers.jsonl").read_bytes()
        require(digest(raw) == args.receipt, "Changed answers")
        rows = [json.loads(line) for line in raw.splitlines()]
        print(json.dumps(stats(plan, commit, rows)))


if __name__ == "__main__":
    main()
