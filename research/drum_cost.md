# Whole-song drum analysis cost

Run from the repository root, with each frozen tree containing its own
`scripts/` and `assets/` directories.

```sh
.venv/bin/python research/drum_cost.py "$preview11/scripts" "$frozen/scripts" "$memoized/scripts" --minutes 1 5 15
```

Build 0 was 2aedac1. Build 1 used scripts manifest SHA-256
`70224d3b0eb98a7ce71e571b2e31c9d08f24719cd889635f8b1bf67679ec219b`.
Build 2 used the release candidate (Preview 12). The time-critical paths are identified by these SHA-256 prefixes.

- `scripts/analyze.py` — `e1da3f36e2ef`
- `scripts/core/quantize.py` — `d9ef50f13afe`
- `scripts/core/flux.py` — `725c64ea5f61`
- `scripts/core/spill.py` — `137f3a9cb680`

Apple M4 Pro, 14 CPU cores, 48 GB, Python 3.12.13, NumPy 2.5.5, SciPy 1.18.1.
No optional model weights or runtime were loaded (0 bytes of extra models).
This covers drum analysis only. Tempo estimation, reference instruments, the
desktop interface, rendering, playback and export are outside the clock.

Each fixture is synthetic PCM24 at 44.1 kHz, generated two seconds at a time
with jittered kick, snare and hat hits, occasional fills, and delayed spill.
The two-mic case uses kick and snare. Six adds snare bottom, hat and two
overheads. Twelve adds another kick, two toms, ride under the common hat role
and two rooms. These are nested subsets of the same timeline. Only one
fixture is on disk at a time (maximum 1,428,840,000 bytes of audio payload).
Generation time and parent memory are excluded. Each worker has a temporary
home, a five-minute timeout and no network requirement.

**Cold** starts immediately before launching Python, ends after `analyze`
writes the reports, and includes module imports. **Warm** repeats that call
using the same in-process `attack_cache()`, writing fresh reports. Both
`hits.csv` and `summary.json` must match byte for byte between calls. **Regrid** changes the tempo from
120 to 137 BPM and requests the same audio with the same connection cache.
Both CSV and summary SHA-256 values agreed between builds 1 and 2 on every
fixture at both tempos. The CSV changed with tempo in every fixture. This
measures cached analysis work, not the desktop shortcut for a complete report
cache hit. Filesystem caches were not flushed. Peak RSS is the worker's
cumulative high-water mark after each pass. RTF divides wall time in seconds
by source duration in seconds. Lower is faster.

## Results

Triples are cold / warm / regrid. One trial per configuration in build order
on a shared machine. These figures are indicative, not a performance guarantee.

| Minutes | Mics | Build | Wall s | RTF | Peak RSS MiB |
|---:|---:|---|---:|---:|---:|
| 1 | 2 | 2aedac1 | 0.4612 / 0.0014 / 0.0014 | 0.007686 / 0.000024 / 0.000023 | 120.2 / 120.3 / 120.3 |
| 1 | 2 | Frozen | 0.5198 / 0.0608 / 0.0607 | 0.008663 / 0.001014 / 0.001011 | 135.8 / 135.8 / 135.8 |
| 1 | 2 | Preview 12 | 0.5147 / 0.0044 / 0.0046 | 0.008579 / 0.000074 / 0.000076 | 132.3 / 132.3 / 132.3 |
| 1 | 6 | 2aedac1 | 0.5721 / 0.0031 / 0.0031 | 0.009535 / 0.000051 / 0.000051 | 134.8 / 134.8 / 134.8 |
| 1 | 6 | Frozen | 0.7927 / 0.1934 / 0.1943 | 0.013211 / 0.003224 / 0.003238 | 177.2 / 177.3 / 177.4 |
| 1 | 6 | Preview 12 | 0.7233 / 0.0062 / 0.0062 | 0.012056 / 0.000103 / 0.000103 | 164.3 / 164.5 / 164.5 |
| 1 | 12 | 2aedac1 | 0.8113 / 0.0055 / 0.0052 | 0.013521 / 0.000091 / 0.000087 | 135.1 / 135.1 / 135.1 |
| 1 | 12 | Frozen | 1.1373 / 0.4175 / 0.4140 | 0.018955 / 0.006958 / 0.006900 | 204.8 / 205.0 / 205.1 |
| 1 | 12 | Preview 12 | 0.9676 / 0.0070 / 0.0073 | 0.016126 / 0.000116 / 0.000122 | 166.8 / 167.0 / 167.1 |
| 5 | 2 | 2aedac1 | 0.6755 / 0.0055 / 0.0053 | 0.002252 / 0.000018 / 0.000018 | 120.6 / 120.7 / 120.7 |
| 5 | 2 | Frozen | 0.9123 / 0.2694 / 0.2727 | 0.003041 / 0.000898 / 0.000909 | 153.0 / 153.2 / 153.2 |
| 5 | 2 | Preview 12 | 0.8424 / 0.0202 / 0.0278 | 0.002808 / 0.000067 / 0.000093 | 141.4 / 141.4 / 141.4 |
| 5 | 6 | 2aedac1 | 1.1126 / 0.0121 / 0.0119 | 0.003709 / 0.000040 / 0.000040 | 136.0 / 136.0 / 136.0 |
| 5 | 6 | Frozen | 2.1073 / 0.9067 / 0.9267 | 0.007024 / 0.003022 / 0.003089 | 197.5 / 198.0 / 198.1 |
| 5 | 6 | Preview 12 | 1.7976 / 0.0255 / 0.0273 | 0.005992 / 0.000085 / 0.000091 | 180.2 / 180.5 / 180.6 |
| 5 | 12 | 2aedac1 | 2.2944 / 0.0231 / 0.0227 | 0.007648 / 0.000077 / 0.000076 | 152.2 / 152.9 / 152.9 |
| 5 | 12 | Frozen | 4.1987 / 2.3201 / 2.3215 | 0.013996 / 0.007734 / 0.007738 | 210.0 / 210.6 / 210.8 |
| 5 | 12 | Preview 12 | 3.4952 / 0.0374 / 0.0310 | 0.011651 / 0.000125 / 0.000103 | 193.4 / 194.2 / 194.3 |
| 15 | 2 | 2aedac1 | 1.1614 / 0.0149 / 0.0149 | 0.001290 / 0.000017 / 0.000017 | 121.7 / 121.7 / 121.7 |
| 15 | 2 | Frozen | 1.8927 / 0.8081 / 0.7940 | 0.002103 / 0.000898 / 0.000882 | 173.6 / 173.6 / 173.8 |
| 15 | 2 | Preview 12 | 1.6944 / 0.0651 / 0.0688 | 0.001883 / 0.000072 / 0.000076 | 154.1 / 154.3 / 154.5 |
| 15 | 6 | 2aedac1 | 2.4994 / 0.0347 / 0.0343 | 0.002777 / 0.000039 / 0.000038 | 138.5 / 138.9 / 138.9 |
| 15 | 6 | Frozen | 5.4219 / 2.6773 / 2.6659 | 0.006024 / 0.002975 / 0.002962 | 221.2 / 221.8 / 222.1 |
| 15 | 6 | Preview 12 | 4.6266 / 0.0778 / 0.0825 | 0.005141 / 0.000086 / 0.000092 | 202.7 / 203.1 / 203.6 |
| 15 | 12 | 2aedac1 | 5.9864 / 0.0722 / 0.0659 | 0.006652 / 0.000080 / 0.000073 | 156.5 / 156.5 / 156.5 |
| 15 | 12 | Frozen | 11.7195 / 6.8682 / 6.8402 | 0.013022 / 0.007631 / 0.007600 | 242.1 / 243.1 / 243.1 |
| 15 | 12 | Preview 12 | 9.4356 / 0.0998 / 0.0900 | 0.010484 / 0.000111 / 0.000100 | 215.2 / 216.8 / 217.2 |

## Observations

A separate profiled warm 1-minute × 12-channel run attributed 0.665 of
0.682 seconds to fusion (0.331 to spill estimation and 0.326 to clustering,
2,975 SciPy correlation calls in the run). The memo holds one whole-song
fusion result up to 100,000 observations per live measurement cache. It checks
ordered mic identities, source revisions, rate, detector and model settings.
Windowed analysis bypasses it. Grid assignment and planning run again even
on a cache hit. Changes detected during fusion prevent publication.

For matched fixtures, wall-time ratios (Frozen divided by Preview 12)
were 1.0–1.2 for first analysis, 12.4–68.8 for repeat calls
and 9.8–76.0 for tempo changes. These ratios compare two
development builds of the adaptive detector. Preview 11 already had a simpler
cache and a cheaper detector.

For 15 minutes × 12 mics the release candidate used 9.44 s cold and 215 MiB
peak RSS on that pass. The earlier adaptive build used 11.72 s and 242 MiB.
Preview 11 used 5.99 s and 157 MiB. Repeat calls took 100 ms, 6,868 ms and
72 ms respectively. Results include the extra analysis and proposal work.
This exercise does not measure audio output, GUI latency or detection accuracy.

The updated FFT computes positive frequency differences as windows arrive,
retaining just the three predecessor frames and a seam for the two halves.
Changing batch boundaries altered two strengths in one 16 kHz probe. The
release keeps the same FFT batching and summation order. All 192 probes
across eight rates, one and two channels, and twelve frame counts matched
the earlier strength arrays exactly on the test Mac. Mono spill correlation
uses the same transform length as the reference FFT correlation. The tests
check its output as well as delayed inverted spill and independently mixed
tom attacks.
