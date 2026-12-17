# Filling space after a delayed hit

A larger cumulative delay can replay material between the two arms of a cut. Start with the approved timing and search inside its existing fades. Use the session's [dry group and rules](fill-review.md) with verified attack lanes, mono or stereo PCM24 sources, and new output paths. A rate of 32 kHz or higher covers the full high band. If a role is absent, read `energy_channels` and `bands_hz` to see which signals were actually evaluated. A full-kit result cannot isolate a missing mic.

```sh
uv run --locked scripts/dry_report.py A/group.json rules.json > baseline.json
uv run --locked scripts/gap_fades.py A/group.json rules.json SEARCH mono.npy
uv run --locked scripts/gap_guard.py A/group.json SEARCH/group.json rules.json REVIEW
uv run --locked scripts/dry_report.py REVIEW/group.json rules.json > verified.json
uv run --locked scripts/gap_stress.py A/group.json REVIEW/group.json stereo.npy > stress.json
```

Inspect each result before continuing. A failed PCM map blocks further use. `mono.npy` contains one linear monitoring coefficient per physical channel. A stereo recording contributes two rows, left then right. `stereo.npy` is an N by 2 matrix in the same order. Defaults use an equal mean and duplicated mono. Use real coefficients for stereo checks. These simulated sums omit DAW processing.

## Interpret the search

1. Only increases in cumulative delay enter the search. Missing handles, excessive duration and a delay increase larger than the original fade can trigger `range_guard`. Protected attacks trigger `attack_guard`. Review these separately.
2. Compare candidates at a fixed center with the same source energy reference. In `search.json` the 60 and 100 ms measurements for a complete layout cover mono kit lows, tom lows, kit body, tom body, kit highs and overhead highs. The bands are 45–180 Hz, 130–350 Hz and 5–15 kHz. Small baseline deviations may need no change.
3. Keep the fade inside the original boundary and at least as long as the increase in delay. The search compares three curves, positions, pair sums, short tail energy and waveform slope. Nearby edits can influence the windows.
4. `gap_guard.py` reverts changed fades within 50 ms of detected attack changes. For reverted rows, `after` describes the rejected proposal. Recheck the rendered group for added or missing attacks, clipping, clicks, repeats and earlier warnings.
5. Stress results show candidate minus baseline at identical output times for kit, mono, overheads, compression, parallel compression and emphasized lows or highs. The simulation uses 1 ms RMS, a −24 dBFS threshold, 8:1 ratio, 2 ms attack, 80 ms release and 10 dB makeup. Parallel is a half blend. EQ adds three times the filtered signal above 5 kHz or below 160 Hz. `max_gr_delta_db` measures the maximum change in gain reduction around the seam.

Level-match each pair and listen at normal speed for repeats, pumping, gaps and stereo shifts. Preserve the baseline while the candidate is under review. A score alone never selects the release.
