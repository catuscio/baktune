"""Read-only check of selection manifests, actual version keys and player state."""

import json
import sys
from pathlib import Path


def section_data(text):
    """Read the two JSON values by offset without copying the encoded WAVs."""
    decoder = json.JSONDecoder()

    def skip_space(pos):
        while pos < len(text) and text[pos] in " \t\r\n":
            pos += 1
        return pos

    prefix, marker = "const info=", ",audio="
    start = len(prefix) if text.startswith(prefix) else 0
    info, end = decoder.raw_decode(text, skip_space(start))
    end = skip_space(end)
    if not text.startswith(marker, end):
        raise ValueError("Missing section audio")
    audio, end = decoder.raw_decode(text, skip_space(end + len(marker)))
    if (
        skip_space(end) != len(text)
        or not isinstance(info, dict)
        or not isinstance(audio, list)
    ):
        raise ValueError("Invalid section data")
    return info, audio


def audit(choices, available, saved, confirmed=None):
    confirmed = confirmed or {}
    issues = []
    expected = {}
    for choice in choices:
        version = choice["version"]
        members = choice["sections"] if "sections" in choice else [choice["section"]]
        if not members:
            raise ValueError("Empty selection")
        for section in members:
            key = str(section)
            if key in expected and expected[key] != version:
                issues.append([section, "conflicting_choices", expected[key], version])
            expected[key] = version
            if version not in available.get(key, []):
                issues.append([section, "missing_audio", version])
            entry = saved.get(key)
            if entry is None and key not in confirmed:
                issues.append([section, "unverified", version])
                continue
            actual = entry.get("approved") if entry is not None else confirmed[key]
            if actual != version:
                issues.append([section, "approval_mismatch", version, actual])
            if entry and entry.get("flag"):
                issues.append([section, "flagged"])
    return issues


def check_studio(root, paths, state):
    root = Path(root)

    def load(path):
        return json.loads(Path(path).read_text())

    available = {}
    extra = []
    for p in root.glob("*/data.js"):
        if not p.parent.name.isdecimal():
            continue
        meta, audio = section_data(p.read_text())
        tracks = meta["tracks"]
        if len(tracks) != len(audio):
            raise ValueError(
                f"Track count differs from audio in section {p.parent.name}"
            )
        available[str(int(p.parent.name))] = [
            t["key"]
            for t, b in zip(tracks, audio, strict=True)
            if t.get("version") and b
        ]
        entry = state["saved"].get(str(int(p.parent.name))) or {}
        if entry.get("approved") and (entry.get("sha256") or state.get("schema") == 2):
            import base64
            import hashlib

            for t, b in zip(tracks, audio, strict=True):
                if t["key"] == entry["approved"] and hashlib.sha256(
                    base64.b64decode(b, validate=True)
                ).hexdigest() != entry.get("sha256"):
                    extra.append([p.parent.name, "saved_audio_changed"])
    return extra + audit(
        [load(p) for p in paths], available, state["saved"], state.get("confirmed")
    )


if __name__ == "__main__":
    issues = check_studio(
        sys.argv[1], sys.argv[3:], json.loads(Path(sys.argv[2]).read_text())
    )
    print(json.dumps(issues, ensure_ascii=False, indent=2))
    sys.exit(int(bool(issues)))
