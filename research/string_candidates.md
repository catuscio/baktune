# String model candidates and onset experiments

## Availability check, 2026-12-19

- [TART, modular version](https://arxiv.org/html/2609.11904v1)
  evaluates guitar transcription, technique recognition and tablature. Its
  note score allows 50 ms and includes pitch. A guitarist's strum may have
  several note starts. A successful transcription does not establish the
  position of a shared edit boundary to 5 ms. I could not verify an official
  checkpoint with inference instructions and redistribution terms from the
  paper, its [Hugging Face paper listing](https://huggingface.co/papers/2609.11904)
  or targeted GitHub and model searches. The [earlier TART paper](https://arxiv.org/abs/2510.02597)
  describes a different architecture. Do not substitute its scores.
- [PF2N](https://www.mdpi.com/2227-7390/13/11/1708) combines periodicity
  and frequency information inside multi-instrument transcription networks.
  The availability statement points to datasets. I could not verify official
  YPTF+PF2N or YMT3+PF2N inference weights from the paper or searches for
  project and model releases. A host network alone would not reproduce
  the PF2N experiment. The paper does not establish 5 ms bass attack accuracy.
- Neither search establishes that unpublished or unindexed files do not
  exist. Neither model was installed, run or added to a download catalog.
  Revisit when versioned weights, preprocessing, inference parity tests and
  model distribution terms are available. Evaluate technique and pitch
  separately from timing.

## Reproduce with synthetic audio only

Use a temporary isolated environment with Python 3.12, NumPy 2.5.5,
SciPy 1.18.1 and ONNX Runtime 1.32.0. Install the Basic Pitch 0.4.0
wheel separately with `--only-binary :all: --no-deps`. No TensorFlow or
PyTorch is loaded. No user recording is read.

```sh
python research/basic_pitch_pack.py "$(mktemp -d)/pack"
python research/string_candidates.py
```

The pack utility verifies the wheel's ONNX file against the digest of the
[Spotify v0.4.0 artifact](https://github.com/spotify/basic-pitch/blob/v0.4.0/basic_pitch/saved_models/icassp_2022/nmp.onnx).
The local copy and official raw URL matched at 230,444 bytes with SHA-256
`2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec`.
The experiment used one CPU thread and a 0.5 probability threshold.
On six synthetic guitar holdout tracks (24.459 s), session setup took
6.48 ms and median resampling plus inference and peak selection took
0.473 s over three runs. Peak RSS of the whole experiment was 187,875,328
bytes. Timing excludes dependency installation and import. At ±5 ms the
54 starts scored 1.000 DSP, .364 model and .578 with the previous
research refinement that retains unmatched model guesses. The latter
still produced 79 false positives.

## Noisy guitar test

Six new generated takes with 54 picked starts across 24, 44.1 and 48 kHz
per row. Variants reuse the same notes. FX applies saturation, a causal
low-pass and reflections at 38 and 91 ms. Noise is white at 12 dB SNR.
The independent corroboration test retains an existing DSP event only if
exactly one model event lies within 25 ms and the reverse is also unique.
The original DSP sample remains unchanged. Values are micro F1 at ±5 ms.

| Signal | DSP | Model | Corroborated | Corroborated misses / extra |
| --- | ---: | ---: | ---: | ---: |
| Clean | 1 | .527 | 1 | 0 / 0 |
| Noise | .889 | .352 | .889 | 6 / 6 |
| FX | .982 | .364 | 1 | 0 / 0 |
| FX and noise | .796 | .182 | .796 | 11 / 11 |

Corroboration removed two extra candidates in the FX
condition. There was no gain with noise. Keep evidence advisory. Do not
infer real guitar accuracy or automatically move audio from these results.

## Bass timing stress test

The research variant searches 35 ms before a detected onset for the last
outlier in absolute third differences of the waveform. The threshold is
the leading 10 ms median plus ten median absolute deviations, with a
numerical floor. This favors sharp changes in otherwise smooth sustained
signals. No new candidates are created. The first two rows use the
[survey phrase](survey_comparison.md). Each other row has 108 starts
across 12 new synthetic takes. Noisy overlap adds white noise with
standard deviation .00025 to the same overlapping notes.

| Signal | DSP F1 ±5 ms | Variant F1 ±5 ms |
| --- | ---: | ---: |
| 425 ms length, 45 ms ramp | .000 | .857 |
| 325 ms length, 25 ms ramp | .500 | .833 |
| New slow attacks | .921 | .912 |
| New overlapping notes | .370 | .787 |
| New overlapping notes and noise | .333 | .333 |

The variant recovers six of seven starts in the 425 ms case, loses one
match on the broader slow-attack set and provides no benefit under added
noise. It stays in research. These tests do not establish edit quality,
perceptual timing, generalization or subjective preference.
