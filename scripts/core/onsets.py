"""Measurements describe source frames, never instructions to move audio."""

from dataclasses import dataclass
from statistics import median

DETECTOR_VERSION = "dual-flux-5"
NORMAL_CONFIDENCE = 0.65


@dataclass(frozen=True, slots=True)
class OnsetEvent:
    sample: int
    instrument: str
    strength: float
    confidence: float
    uncertainty_ms: float
    sources: tuple[str, ...]
    articulation: str | None
    protected: bool
    editable: bool
    # Mean-square level over the first 24 ms. Zero means unavailable.
    power: float = 0.0
    # A display filter must not free a neighbour to move, even within 8 ms.
    guard_neighbors: bool = False


def accent_power(levels):
    """Robust close-mic reference even with many bleed candidates and few accents."""
    count = min(24, max(4, len(levels) // 15))
    return median(sorted(levels, reverse=True)[:count]) if levels else 0.0


def select(events, purpose):
    """Only unambiguous isolated strokes may become automatic anchors."""
    match purpose:
        case "detail":
            return list(events)
        case "protect":
            return [e for e in events if e.protected]
        case "edit":
            return [e for e in events if e.editable and e.confidence >= 0.8]
        case "tempo":
            return [
                e
                for e in events
                if e.strength >= 0.48 and e.confidence >= 0.7 and e.articulation is None
            ]
        case "normal":
            return [e for e in events if e.confidence >= NORMAL_CONFIDENCE]
        case _:
            raise ValueError("Unknown onset selection policy")
