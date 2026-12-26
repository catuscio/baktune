"""Assemble the private signal-processing subset of the locked macOS wheels.

Only the embedded interpreter uses this profile. The CLI and research
environment keep upstream SciPy. Both the full input tree and the final
runtime have independent pins. Never apply these changes to a user's venv.
"""

import py_compile
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

# Public imports needed by the app. Keep complete upstream implementations
# for these operations, including precision, filter state and boundary rules.
_EXPORTS = {
    "optimize": "from ._lsap import linear_sum_assignment\n",
    "ndimage": (
        "from ._filters import gaussian_filter1d, maximum_filter1d, "
        "median_filter, uniform_filter1d\n"
    ),
    "special": "from ._special_ufuncs import expit, i0\n",
    "signal": (
        "from ._filter_design import butter\n"
        "from ._signaltools import correlate, sosfilt, sosfiltfilt, resample_poly\n"
        "from ._peak_finding import find_peaks\n"
        "from . import windows\n"
    ),
}

# These imports belong to operations outside the above interface, e.g.
# continuous wavelets, arbitrary transfer functions, elliptic filters and
# FFTLog. Removing their eager imports avoids a second, LP64 BLAS runtime.
# Preserve the NumPy ILP64 backend and all native wheel signatures.
_TEST_RUNNER = (
    "from scipy._lib._testutils import PytestTester\n"
    "test = PytestTester(__name__)\ndel PytestTester\n"
)
_EDITS = {
    "__init__.py": {_TEST_RUNNER: "", "    'test',\n": ""},
    "_lib/__init__.py": {_TEST_RUNNER: ""},
    # The adapter's wildcard import eagerly loads NumPy's test runner and
    # Fortran compiler in every audio worker. Forward on first access and
    # retain SciPy's own explicit aliases, FFT and linear algebra wrappers.
    "_external/array_api_compat/numpy/__init__.py": {
        "from .._internal import clone_module\n": "",
        '__all__ = clone_module("numpy", globals())': (
            '__all__ = sorted(set(numpy.__all__) | {k for k in dir(numpy) if not k.startswith("_")})\n'
            "def __getattr__(name):\n"
            "    if name in __all__:\n"
            "        return getattr(numpy, name)\n"
            "    raise AttributeError(name)"
        ),
    },
    "signal/_signaltools.py": {
        "from scipy.spatial import cKDTree\n": "",
        "from ._ltisys import dlti\n": "",
        "from scipy.special import lambertw\n": "",
        "from scipy import linalg, fft as sp_fft": "from scipy import fft as sp_fft",
    },
    "signal/_filter_design.py": {"from scipy.special import comb\n": ""},
    "signal/windows/_windows.py": {
        "from scipy import linalg, special, fft as sp_fft": "from scipy import special, fft as sp_fft"
    },
    "signal/_fir_filter_design.py": {
        "from scipy.linalg import (toeplitz, hankel, solve, LinAlgError, LinAlgWarning,\n"
        "                          lstsq)\n": ""
    },
    "signal/_peak_finding.py": {"from scipy.stats import scoreatpercentile\n": ""},
    "fft/__init__.py": {
        "from ._fftlog import fht, ifht, fhtoffset\n": "",
        "    'fht', 'ifht',\n    'fhtoffset',\n": "",
    },
    "fft/_backend.py": {"from . import _fftlog_backend": "_fftlog_backend = None"},
}


def _replace(path: Path, edits: dict[str, str]):
    source = path.read_text(encoding="utf-8")
    for before, after in edits.items():
        if source.count(before) != 1:
            raise ValueError(f"Review SciPy import dependency in {path.name}")
        source = source.replace(before, after)
    path.write_text(source, encoding="utf-8")


def apply_profile(site: Path):
    scipy = site / "scipy"
    for name, edits in _EDITS.items():
        _replace(scipy / name, edits)
    for name, exports in _EXPORTS.items():
        (scipy / name / "__init__.py").write_text(exports, encoding="utf-8")
    for folder in scipy.iterdir():
        if folder.is_dir() and folder.name not in {
            *_EXPORTS,
            "_lib",
            "_external",
            "fft",
        }:
            shutil.rmtree(folder)
    for module, stem in (("optimize", "_lsap"), ("special", "_special_ufuncs")):
        (extension,) = (scipy / module).glob(f"{stem}.*.so")
        for path in (scipy / module).iterdir():
            if path.is_dir():
                shutil.rmtree(path)
            elif path != extension and path.name != "__init__.py":
                path.unlink()
    for package in ("numpy", "scipy"):
        for file in (site / package).rglob("*"):
            if file.suffix in {".pyi", ".pxd", ".h", ".hpp", ".a"} and file.is_file():
                file.unlink()
    # The engine already fans out over tracks. Its small matrices do not
    # justify a machine-wide pool per process (including optional workers).
    with (site / "sitecustomize.py").open("x", encoding="utf-8") as output:
        output.write('import os\nos.environ.setdefault("OPENBLAS_NUM_THREADS", "1")\n')


# CPython already checks lib/python312.zip before the stdlib on disk.
# Include bytecode only for packages used by the worker and MCP at startup.
# The source stays alongside it for tracebacks, introspection and licensing.
_STARTUP_PACKAGES = """
    _compat_pickle _compression _osx_support _weakrefset argparse ast asyncio
    base64 bisect bz2 calendar collections concurrent contextlib contextvars copy
    copyreg csv dataclasses datetime decimal dis email enum fnmatch fractions
    functools gettext hashlib heapq hmac html http inspect ipaddress json keyword
    linecache locale logging lzma mimetypes multiprocessing numbers opcode operator
    pathlib pickle pkgutil platform pprint pydoc queue quopri random re reprlib
    secrets selectors shlex shutil signal socket socketserver ssl statistics string
    struct subprocess tempfile textwrap threading timeit token tokenize traceback
    types typing urllib uuid warnings weakref zipfile
    """
_STARTUP = frozenset(_STARTUP_PACKAGES.split())


def compact_stdlib(stdlib: Path):
    # Keep Python's prefix landmarks, boot encodings and packages with
    # native libraries, configuration or filesystem resources on disk.
    keep = {
        "site-packages",
        "lib-dynload",
        "os.py",
        "site.py",
        "importlib",
        "encodings",
        "sysconfig.py",
        "_sysconfigdata__darwin_darwin.py",
        "ctypes",
        "lib2to3",
        "zoneinfo",
        "venv",
        "unittest",
    }
    modules = [
        path
        for path in sorted(stdlib.rglob("*.py"))
        if path.relative_to(stdlib).parts[0] not in keep
    ]
    with (
        tempfile.TemporaryDirectory() as scratch,
        ZipFile(stdlib.parent / "python312.zip", "x") as archive,
    ):
        compiled = Path(scratch) / "module.pyc"
        for source in modules:
            relative = source.relative_to(stdlib)
            name = relative.as_posix()
            archive.writestr(ZipInfo(name), source.read_bytes(), ZIP_DEFLATED)
            if Path(relative.parts[0]).stem in _STARTUP:
                # Only the exact pinned archive is accepted by the package
                # checks. Avoid build-machine timestamps and absolute paths.
                py_compile.compile(
                    str(source),
                    str(compiled),
                    f"/lib/python312.zip/{name}",
                    doraise=True,
                    invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH,
                )
                archive.writestr(
                    ZipInfo(name + "c"), compiled.read_bytes(), ZIP_DEFLATED
                )
    for path in modules:
        path.unlink()


def probe(runtime: Path) -> bytes:
    """Hash representative engine operations before and after profiling."""
    with tempfile.TemporaryDirectory() as home:
        return subprocess.check_output(
            [
                runtime / "bin/python3",
                "-EsB",
                Path(__file__).with_name("runtime_probe.py"),
            ],
            cwd=home,
            env={"HOME": home, "PATH": "/usr/bin:/bin", "OPENBLAS_NUM_THREADS": "1"},
            timeout=45,
        )
