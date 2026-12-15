# Guitar phrase pilot

Use this listening experiment for a single isolated mono or stereo guitar phrase with quiet space before and after it. Establish a shared sample origin and fixed 4/4 tempo. Choose a shift by comparing a repeat and the backing. Negative milliseconds move the phrase earlier. Keep separate performances independent. For linked DI and amp files, continuous playing and internal note shifts, see [local transitions](strings.md). Pitch changes and dry delivery are outside this example.

Save a manifest outside the repository. Paths are absolute. Bar 1 starts at sample zero unless all files in a section start at another bar specified with `source_first`. Use a fresh storage key per session.

```json
{
  "song": "Example",
  "storage": "guitar-session-01",
  "bpm": 120,
  "sections": [{
    "first": 5, "last": 6, "title": "Chorus answer",
    "target": "/audio/fill.wav", "ms": -12,
    "backing": {"Band": "/audio/band-without-fill.wav"}
  }]
}
```

```sh
uv run --locked scripts/guitar.py /audio/session.json /audio/new-studio
uv run --locked assets/player/serve_studio.py /audio/new-studio --port 18775
```

Open http://127.0.0.1:18775/index.html?1 locally. Keep the studio private. Compare A and B in context and solo. Check both ends, the next downbeat, stereo and mono. Listen for a rushed pickup or hesitation. A is a valid choice.

Windows up to 20 seconds are supported. Leave quiet audio for the full shift. Both channels share a sample shift and two 12 ms complementary fades in quiet handles. The guard checks each channel for peak amplitude below both 0.00001 and 0.1% of its peak over the shift plus 37 ms at each end. The entire interior moves together, including any other sounds present. No stretching or note-level edits occur.

The analysis file records sample indexes relative to each window and the source start separately. Spectral changes can detect pick noise, individual strings or effects, and miss legato. Markers reference the nearest sixteenth. They never drive the edit. The player applies shared monitoring gain and PCM16 encoding. Keep source WAVs for any future render.

To display a reviewed note grouping, set `marker_samples` in a section to strictly increasing zero-based sample offsets within that window. Preserve the raw candidates in `estimated_picks`. Never infer a note count from spectral changes alone.
