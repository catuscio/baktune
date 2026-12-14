"""Build a listening-only A/B for an isolated guitar phrase in fixed 4/4."""

from core.events import detect
from core.phrase import phrase as phrase
from strings_review import main
from strings_review import review as review
from studio import audio_io as audio_io


def picks(x, rate):
    """Estimate attacks from spectral changes without summing stereo to mono."""
    return detect(x, rate, 120, 16, "picked")


if __name__ == "__main__":
    main("guitar")
