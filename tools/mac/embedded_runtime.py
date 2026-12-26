"""Build a relocatable arm64 CPython tree with hashed production wheels."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUT = Path(__file__).with_name("runtime-input.sha256")
PIN = Path(__file__).with_name("runtime.sha256")
PYTHON = "3.12.13"
STDLIB = Path("lib/python3.12")
SITE = STDLIB / "site-packages"


def fingerprint(runtime):
    digest = hashlib.sha256()
    for file in sorted(runtime.rglob("*")):
        if file.is_symlink():
            raise ValueError("Embedded runtime cannot contain links")
        if file.is_file():
            digest.update(str(file.relative_to(runtime)).encode() + b"\0")
            with file.open("rb") as stream:
                digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def verify_runtime(runtime):
    actual = fingerprint(runtime)
    if actual != PIN.read_text().strip():
        raise ValueError(f"Review embedded runtime before updating its pin: {actual}")
    # Resources are sealed as data by the outer application signature. Verify
    # the Mach-O signatures independently, including every native wheel.
    native = [path for path in runtime.rglob("*") if path.suffix in {".so", ".dylib"}]
    subprocess.run(
        ["/usr/bin/codesign", "--verify", "--strict", runtime / "bin/python3", *native],
        check=True,
    )


def install_wheels(site):
    # Choose wheels compatible with our oldest Mac, including OpenBLAS.
    with tempfile.TemporaryDirectory() as scratch:
        requirements = Path(scratch) / "requirements.txt"
        with requirements.open("wb") as output:
            subprocess.run(
                [
                    "uv",
                    "export",
                    "--no-config",
                    "--prerelease",
                    "disallow",
                    "--locked",
                    "--no-dev",
                    "--extra",
                    "mcp",
                    "--no-emit-project",
                ],
                cwd=ROOT,
                stdout=output,
                check=True,
            )
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--no-config",
                "--target",
                site,
                "--python-platform",
                "aarch64-apple-darwin",
                "--python-version",
                PYTHON,
                "--only-binary=:all:",
                "--require-hashes",
                "--link-mode",
                "copy",
                "--quiet",
                "-r",
                requirements,
            ],
            cwd=ROOT,
            env={**os.environ, "MACOSX_DEPLOYMENT_TARGET": "13.0"},
            check=True,
        )
    # Console wrappers contain absolute build-machine paths.
    shutil.rmtree(site / "bin")
    (site / ".lock").unlink(missing_ok=True)
    for folder in site.glob("**/tests"):
        if folder.is_dir():
            shutil.rmtree(folder)
    for path in site.glob("*.dist-info/RECORD"):
        # Preserve licenses and package metadata, omit stale installer records.
        path.unlink()


def build(runtime):
    prefix = Path(sys.base_prefix)
    if (
        sys.version.split()[0] != PYTHON
        or (prefix / "BUILD").read_text().strip() != "20260310"
    ):
        raise ValueError(f"Expected uv managed Python {PYTHON} build 20260310")
    runtime.mkdir()
    (runtime / "bin").mkdir()
    shutil.copyfile(prefix / "bin/python3.12", runtime / "bin/python3")
    (runtime / "bin/python3").chmod(0o755)
    shutil.copytree(
        prefix / STDLIB,
        runtime / STDLIB,
        ignore=shutil.ignore_patterns(
            "site-packages",
            "__pycache__",
            "*.pyc",
            "ensurepip",
            "idlelib",
            "tkinter",
            "turtledemo",
            "_tkinter.*",
            "config-3.12-darwin",
        ),
    )
    config = runtime / STDLIB / "_sysconfigdata__darwin_darwin.py"
    config.write_text(config.read_text().replace(str(prefix), "/install"))
    library = runtime / "lib/libpython3.12.dylib"
    shutil.copyfile(prefix / "lib/libpython3.12.dylib", library)
    subprocess.run(
        ["/usr/bin/install_name_tool", "-id", "@rpath/libpython3.12.dylib", library],
        check=True,
    )
    subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", library], check=True)
    install_wheels(runtime / SITE)
    if fingerprint(runtime) != INPUT.read_text().strip():
        raise ValueError("Review locked wheel inputs before profiling the runtime")
    if __package__:
        from .runtime_profile import apply_profile, compact_stdlib, probe
    else:
        from runtime_profile import apply_profile, compact_stdlib, probe

    reference = probe(runtime)
    apply_profile(runtime / SITE)
    compact_stdlib(runtime / STDLIB)
    # Only the relocatable copy of libpython is re-signed. Preserve every
    # externally visible symbol used by native extensions and optional packs.
    subprocess.run(["/usr/bin/strip", "-x", library], check=True)
    subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", library], check=True)
    if probe(runtime) != reference:
        raise ValueError("Embedded audio operations differ from full wheels")
    verify_runtime(runtime)


def smoke(runtime):
    # Use a clean home and no external packages. Exercise native BLAS and signal processing.
    with tempfile.TemporaryDirectory() as home:
        subprocess.run(
            [
                runtime / "bin/python3",
                "-EsB",
                "-c",
                """
import sys
from pathlib import Path
import numpy, scipy.signal, mcp.server.fastmcp, ssl, sqlite3
runtime = Path(sys.executable).resolve().parents[1]
import os
assert os.environ.get("OPENBLAS_NUM_THREADS") == "1"
assert Path(sys.prefix).resolve() == runtime
assert all(Path(m.__file__).resolve().is_relative_to(runtime)
           for m in (numpy, scipy.signal, mcp.server.fastmcp, ssl))
assert scipy.signal.find_peaks([0,1,0])[0].tolist() == [1]
assert numpy.allclose(numpy.linalg.solve([[2.]], [8.]), [4.])
""",
            ],
            cwd=home,
            env={"HOME": home, "PATH": "/usr/bin:/bin"},
            check=True,
        )


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve()
    build(target)
    smoke(target)
