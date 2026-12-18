# Real guitar and pulse checks

This paired check uses [GuitarSet v1.1.0](https://zenodo.org/records/3371780)
by Qingyang Xi, Rachel M. Bittner, Johan Pauwels, Xuzhou Ye and Juan Pablo Bello
([dataset description](https://guitarset.weebly.com/),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
One accompaniment and one solo from each of six players share a progression
and tempo. The script fixes all six pairs before scoring. They span five
styles and 84–142 BPM. Scores describe this sample only. We excluded previous
IDMT development takes and used no private recordings. The first run used
fresh material for BakTune. This rerun uses the same takes.
[Basic Pitch's paper, Table 1](https://arxiv.org/pdf/2203.09893)
includes GuitarSet training material. We have no evidence these particular
recordings are unseen by the upstream models.

Run on a supported Mac with the four pinned packs and the two local archives.

```sh
PYTHONPATH=scripts .venv/bin/python -B research/real_model_validation.py \
  /path/to/packs /path/to/annotation.zip /path/to/audio_mono-mic.zip
```

No network access is needed. The benchmark uses a disposable home and
the product's pack imports, hash checks and isolated inference processes.
Our run checked the annotation archive against Zenodo's MD5
`b39b78e63d3446f2e54ddb7a54df9b10` and read only the 12 selected mono mic
entries with ZIP CRC verification. It used runtime 1.32.0, small0-1,
final0-1 and Basic Pitch 0.4.0. Each take appears once per method, without
noise variants, repeats or parameter searches.

## Tempo and beat positions

Each recording became a single `Guitar.wav` in its own folder. DSP had no
tempo hint. Both Beat This packs saw the product's central 16-second excerpt,
while DSP could sample multiple passages. We checked that neither pack changed
the DSP candidates. The strict score accepts a BPM within 3% of JAMS tempo.
Octave scoring also accepts half or double. We matched reported beat and
downbeat positions to in-window JAMS beat positions one-to-one within 70 ms.
The grid is metronomic. These metrics do not measure free-tempo tracking.

| Group | Method | Strict | Octave | Beat micro F1 | Downbeat micro F1 |
| --- | --- | ---: | ---: | ---: | ---: |
| Accompaniment | Small | 6/6 | 6/6 | 96.24% | 93.48% |
| Accompaniment | Full | 5/6 | 5/6 | 88.43% | 81.19% |
| Solo | Small | 4/6 | 5/6 | 73.47% | 35.66% |
| Solo | Full | 2/6 | 3/6 | 64.37% | 36.59% |
| Combined | Small | 10/12 | 11/12 | 84.55% | 59.73% |
| Combined | Full | 7/12 | 8/12 | 74.97% | 53.58% |

DSP abstained on all 12 recordings, with no downbeat cues. A diagnostic
replay of its 20 windows found four without enough onsets to score.
The best remaining peak was 0.308, below the 0.32 cutoff. The model
outputs above therefore all carry an unknown DSP agreement status.
Neither pack fell back. On the 108 BPM solo Small suggested 214.29 BPM
and Full 333.33 BPM. Neither suggestion warrants automatic grid changes.
The 12 central excerpts contain 368 labeled beats and 88 downbeats.
Small matched 323 of 396 predicted beats and 66 of 133 predicted downbeats.
Full matched 331 of 515 and 71 of 177 respectively.

## Guitar landmarks

For this separate whole-take check we supplied the annotated tempo, used
`strum` for accompaniment and `picked` for solo, and applied the product's
35 ms matching between DSP and Basic Pitch. We grouped note_midi labels across
strings within 35 ms of each group's first onset. This produced 1,218 proxy
attacks. A strum, ornament or slide can disagree with this grouping. The mic
and string measurements also need not share an exact acoustic attack time.
All scores are one-to-one micro F1 with no timing offset correction.

| Group | Landmarks | Count | ±5 ms | ±10 ms | ±30 ms |
| --- | --- | ---: | ---: | ---: | ---: |
| Accompaniment | DSP | 739 | 19.25% | 42.66% | 76.87% |
| Accompaniment | Supported subset | 571 | 21.00% | 45.30% | 77.90% |
| Solo | DSP | 567 | 9.63% | 63.33% | 85.56% |
| Solo | Supported subset | 496 | 10.31% | 67.79% | 90.78% |
| Combined | DSP | 1,306 | 15.13% | 51.51% | 80.59% |
| Combined | Supported subset | 1,067 | 16.28% | 55.23% | 83.59% |

The previous picked detector produced 536 solo landmarks and scored
4.96%, 49.57% and 89.23% at the same tolerances. The Preview 12 picked
detector improved the two tighter scores but lost 3.67 percentage points
at ±30 ms. Accompaniment and beat scores stayed unchanged. The paired
rerun adds no independent recordings. After adding the hard-release guard,
a DSP-only replay returned identical sample positions for all 1,306
landmarks. The corroboration inputs therefore stayed unchanged.

The product preserves all DSP landmarks. Restricting the analysis to
corroborated landmarks would increase ±30 ms precision from 77.87% to
89.50% and lower recall from 83.50% to 78.41%, losing 62 matches.
The worst take falls from 70.69% to 63.64% F1. Matched DSP onsets
averaged 7.80 ms early at this tolerance. Treat support as review evidence.
The low ±5 ms scores leave precision editing unvalidated.

## Local processing time

In the paired rerun, a monotonic clock around each enabled
`models.runtime.beats` or `models.runtime.guitar` call measured elapsed
seconds. Each call reads local audio and starts a fresh inference process,
including runtime extraction and model loading. Guitar also matches the
result to the supplied landmarks. These timings exclude pack installation
and the initial DSP pass.

| Pack | Audio per call | Calls | Median seconds | Range |
| --- | --- | ---: | ---: | ---: |
| Small | 16 s | 12 | 1.267 | 1.222–1.348 |
| Full | 16 s | 12 | 1.450 | 1.403–1.519 |
| Basic Pitch | 22.32–45.71 s | 12 | 1.229 | 1.132–1.354 |

This is one run on an Apple silicon Mac, always in the order Small, Full,
Basic Pitch per take. File caches and concurrent work can affect the times.
The three rows cover different tasks and audio lengths.
