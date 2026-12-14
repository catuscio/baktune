"""Expose the standalone player modules to the command-line tools."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets" / "player"))

import audio_io
from build import StudioProject, render
from section import write_section

__all__ = ["StudioProject", "audio_io", "render", "write_section"]
