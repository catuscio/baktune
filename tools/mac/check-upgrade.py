"""Offline, two-build upgrade test for a disposable home and synthetic songs.

Run with two trusted, locally built .app paths. Nothing is installed for the caller.
"""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

INSTRUMENTS = ("drums", "guitar", "bass")


def files(root):
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file() and not p.is_symlink()
    }


def songs(phase, scripts):
    # This branch runs in each release's bundled Python with the same HOME.
    home = Path.home().resolve()
    if (
        home != Path.cwd()
        or not home.name.startswith("baktune-upgrade-")
        or not (home / ".upgrade-probe").is_file()
    ):
        raise RuntimeError("Use a disposable upgrade home")
    sys.path.insert(0, scripts)
    from demo import make_demo
    from projects import comparison_draft, dispatch
    from test_song_review import SongOperations

    folder = home / "example" / "raw"
    if phase == "create":
        make_demo(folder.parent)
    baseline = home / "songs.json"
    prior = {} if phase == "create" else json.loads(baseline.read_text())
    ids = [
        t["id"] for t in dispatch({"action": "scan", "folder": str(folder)})["tracks"]
    ]
    for name in INSTRUMENTS:
        review = SongOperations()
        review.project = str(home / f"{name}.baktune")
        if phase == "create":
            primary = {"drums": "kick", "guitar": "guitar", "bass": "bass"}[name]
            guide = "guitar" if name == "drums" else "kick"
            song = review.call(
                "create",
                folder=str(folder),
                instrument=name,
                confirmed=True,
                microphones=ids[:2],
                reference=ids[3],
                roles=dict(zip(ids, [primary, "other", "other", guide], strict=True)),
                embed=name == "bass",
                bpm=120,
            )
            sections = [
                {"first": 1, "last": 2, "bar": 1, "beat": 4, "ms": -26},
                {"first": 3, "last": 4, "bar": 3, "beat": 3, "ms": 19},
            ]
            view = review.call(
                "song_prepare", revision=song["revision"], sections=sections
            )
            view = review.save(view, 1, "B")
            if name == "drums":
                view = review.save(view, 2, "A")
                assert review.export(view, output=str(home))["verified"]
            song = review.call("open")
            view = review.call("song_open")
            draft = comparison_draft(
                {
                    "project": review.project,
                    "id": song["id"],
                    "revision": song["revision"],
                    "draftToken": None,
                    "sections": [dict(sections[0], ms=-21)],
                }
            )
            assert draft.get("draftToken")
            draft = comparison_draft({"project": review.project, "id": song["id"]})
            prior[name] = {
                "id": song["id"],
                "microphones": song["microphones"],
                "bpm": song["bpm"],
                "draft": draft,
                "review": view["review"],
                "saved": view["saved"],
                "revision": view["revision"],
                "hashes": view["player"]["hashes"],
                "pending": view["pending"],
            }
        else:
            old = prior[name]
            song = review.call("open")
            assert all(song[k] == old[k] for k in ("id", "microphones", "bpm"))
            draft = comparison_draft({"project": review.project, "id": song["id"]})
            assert draft == old["draft"]
            view = review.call("song_open")
            assert all(
                view[k] == old[k] for k in ("review", "saved", "revision", "pending")
            )
            assert view["player"]["hashes"] == old["hashes"]
            data = review.call("song_data", review=view["review"], section=1)
            assert data["info"]["dryHashes"]["B"] == view["saved"]["1"]["drySha256"]
            if name == "drums":
                assert view["delivery"]["verified"]
            else:
                assert not view["complete"] and view["pending"] == [2]
                continued = review.save(view, 2, "A")
                assert (
                    continued["complete"]
                    and continued["saved"]["1"] == old["saved"]["1"]
                )
                assert review.export(continued, output=str(home))["verified"]
    if phase == "create":
        baseline.write_text(json.dumps(prior))


def check(old_app, new_app):
    with tempfile.TemporaryDirectory(prefix="baktune-upgrade-") as temp:
        home = Path(temp).resolve()
        (home / ".upgrade-probe").touch()
        env = {
            "HOME": str(home),
            "CFFIXED_USER_HOME": str(home),
            "TMPDIR": str(home),
            "PATH": "/usr/bin:/bin",
            "LANG": "en_US.UTF-8",
            "UV_OFFLINE": "1",
        }
        support = home / "Library/Application Support/BakTune"
        target = home / "BakTune.app"
        resources = target / "Contents/Resources"

        def run(*args):
            subprocess.run(args, cwd=home, check=True, env=env, timeout=120)

        def stage(app):
            run("codesign", "--verify", "--deep", "--strict", app)
            run("ditto", app, target)

        def setup(*args):
            run("/bin/bash", resources / "setup.sh", *args)

        def fixture(mode):
            run(
                resources / "runtime/bin/python3",
                "-EsB",
                Path(__file__).resolve(),
                "--fixture",
                mode,
                resources / "source/scripts",
            )

        def active():
            return Path((support / "active").read_text())

        stage(old_app)
        for client in ("codex", "desktop", "claude"):
            setup("--connect", client)
        fixture("create")
        before = active()
        protected = [
            home / ".codex/config.toml",
            home / ".claude.json",
            home / "Library/Application Support/Claude/claude_desktop_config.json",
            support / "folder.txt",
        ]
        configs = [f.read_bytes() for f in protected]
        sources = files(home / "example")
        projects = {p: files(p) for p in home.glob("*.baktune")}
        assert len(projects) == len(INSTRUMENTS)
        target.rename(home / "prior")
        stage(new_app)
        setup("--repair")
        after = active()
        assert before != after and after.is_dir()
        setup("--repair")
        assert after == active()
        # Live connection changes may reuse a matching runtime, never replace
        # one underneath an open player. Simulate a stale receipt in this home.
        live = {**env, "BAKTUNE_REUSE_ONLY": "1"}
        connect = ["/bin/bash", resources / "setup.sh", "--connect", "codex"]
        subprocess.run(connect, cwd=home, check=True, env=live, timeout=120)
        assert active() == after
        receipt = after / ".player.json"
        previous = receipt.read_bytes()
        try:
            receipt.write_text("{}")
            stale = subprocess.run(
                connect, check=False, cwd=home, env=live, timeout=120
            )
            assert stale.returncode != 0 and active() == after
        finally:
            receipt.write_bytes(previous)
        assert [f.read_bytes() for f in protected] == configs
        assert all(files(p) == expected for p, expected in projects.items())
        skill = ".agents/skills/baktune/SKILL.md"
        assert (home / skill).read_bytes() == (after / "SKILL.md").read_bytes()
        assert not (support / "AnalysisPacks").exists()
        fixture("continue")
        assert files(home / "example") == sources
        run("codesign", "--verify", "--deep", "--strict", target)
        print(
            "PASS · existing connections, skills, 3 projects, drafts, approvals and exports"
        )


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--fixture":
        songs(*sys.argv[2:])
    elif len(sys.argv) == 3:
        check(*(Path(p).resolve(strict=True) for p in sys.argv[1:]))
    else:
        raise SystemExit("Pass the old and new BakTune.app paths.")
