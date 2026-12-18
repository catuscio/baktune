"""Build a listening-only A/B for one guitar performance."""

from core.events import detect
from core.phrase import phrase as phrase
from strings_review import main
from strings_review import review as review
from studio import audio_io as audio_io


def picks(x, rate):
    """Estimate attacks from spectral changes without summing stereo to mono."""
    return detect(x, rate, 120, 16, "picked", instrument="guitar")


if __name__ == "__main__":
    main("guitar")
