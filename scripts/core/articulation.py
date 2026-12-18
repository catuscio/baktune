"""Conservatively protect fast clusters regardless of precise playing technique."""

from dataclasses import replace

from core.onsets import accent_power


def classify(events, rate):
    # Compressed spectral flux can make a quiet stick contact look as strong
    # as an accent. Level may veto an edit, never veto detection.
    levels = [e.power for e in events if e.power > 0 and e.confidence >= 0.8]
    quiet = accent_power(levels) * 0.125 if len(levels) >= 8 else 0.0
    result = []
    start = 0
    while start < len(events):
        end = start + 1
        while (
            end < len(events)
            and events[end].sample - events[end - 1].sample <= rate * 0.083
        ):
            end += 1
        kind = None
        if end - start >= 3:
            kind = "roll"
        elif (
            end - start == 2
            and events[start + 1].sample - events[start].sample <= rate * 0.045
        ):
            kind = "flam"
        for event in events[start:end]:
            soft = event.strength < 0.42 or 0 < event.power < quiet
            label = kind or ("ghost" if soft else None)
            result.append(
                replace(
                    event, articulation=label, editable=event.editable and label is None
                )
            )
        start = end
    return result
