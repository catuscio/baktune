# Guitar onset comparison

From the source root, use a trusted baseline only. Without the optional local argument the benchmark is synthetic. No audio is written.

```sh
tmp=$(mktemp -d)
git show 2aedac1:scripts/core/events.py > "$tmp/events11.py"
PYTHONPATH=scripts .venv/bin/python research/guitar_holdout.py "$tmp/events11.py"
# Optional local annotated development subset, same layout as evaluate_strings
PYTHONPATH=scripts .venv/bin/python research/guitar_holdout.py "$tmp/events11.py" --root "$IDMT_ROOT"
```

The unmodified interval detector in the working tree (SHA-256 prefix 3d0ffac212) is the base. The candidate calls it first. It checks early threshold crossings against sustained energy, and for strums also searches log spectra against a three-bin local maximum in a preceding frame. A sparse or excessive second peak list falls back to waveform landmarks. Slides and legato bypass the candidate. Apply only to guitar, since bass shares the picked style name. For whole-song markers the correction belongs before assigning each block's ownership. For window evidence apply the same rule before measuring the envelope. Neither the reference detector nor optional model corroboration sets the proposal's start here.

## Preview 12 rerun

The final picked path also uses spectral landmarks and retains fast
unmatched waveform attacks with a tenfold power rise in the next 8 ms.
Both guitar presets reject hard releases into silence. Applied to the
same 3,456 synthetic notes, the release detector scored .8250 / .8812 /
.9032 / .9249 at ±2 / 5 / 10 / 30 ms, with 203 false positives and
574 misses at ±5 ms. The picked sustained-sequence test scored .9386 /
.9990 / .9990 / .9990. Strum remained .7388 / .9040 / .9241 / .9241.
These are reused development fixtures. See [IDMT](strings_transfer.md)
and [AG-PT-set](precise_guitar.md) for separate streaming checks.

## Synthetic results from earlier candidates

Selected on separate development seeds and the annotated subset. Before running seeds 37001–37004, fixed the input generator (SHA-256 prefix a4502917be), candidate (f89a0dedc7) and primary metric (micro F1 at ±5 ms with the existing chronological matcher). Replacing the three-bin maximum filter with contiguous comparisons later preserved aggregate scores. The 288 clips contain 3,456 starts over 864 s. Variants reuse the same events. The generator uses 24, 44.1 and 48 kHz, randomized attack shape and tuning, a driven low-pass signal with two reflections, and white noise at 10 dB SNR. Chord truth is the first string of each stroke. These are variations of one synthesis family.

| Detector | F1 ±2 / 5 / 10 / 30 ms | Precision ±5 | FP / misses ±5 | Compute seconds |
|---|---|---:|---:|---:|
| Preview 11 | .326 / .631 / .654 / .756 | .701 | 844 / 1475 | 1.282 |
| Base | .682 / .768 / .875 / .922 | .811 | 589 / 934 | .711 |
| Hybrid | .816 / .873 / .898 / .925 | .923 | 240 / 595 | 1.336 |

| Group | Base F1 ±5 | Hybrid F1 ±5 |
|---|---:|---:|
| Dry | .905 | .990 |
| Noise | .727 | .815 |
| FX | .799 | .926 |
| FX with noise | .611 | .732 |
| Repeated picks | .787 | .899 |
| Arpeggio | .879 | .982 |
| 9 ms strum | .761 | .849 |
| 32 ms strum | .478 | .705 |
| Vibrato | .844 | .957 |
| Slide | .811 | .811 |

At ±10 ms, narrow strums dropped .907→.901 and dry plus noise dropped .871→.869. At ±30 ms the same groups dropped .917→.907 and .931→.922. Wide strums still have 240 misses at ±5 ms. Source-level matching does not test edits, end-to-end runtime or listening quality.

## Annotated development subset

Three local IDMT guitar takes totaling 86.4 s, 131 annotations, strum style at 100 BPM with 16 divisions. No new held-out performer test. This subset informed the candidate, so treat results as development evidence. Timings are single local runs of the detector only. Hybrid time includes the base call.

| Detector | F1 ±2 / 5 / 10 / 30 ms | Precision ±5 | FP / misses ±5 | Compute seconds |
|---|---|---:|---:|---:|
| Preview 11 | .203 / .444 / .609 / .812 | .437 | 76 / 72 | .123 |
| Base | .194 / .299 / .431 / .701 | .274 | 114 / 88 | .066 |
| Hybrid | .322 / .554 / .777 / .909 | .604 | 44 / 64 | .273 |

## Streamed follow-up

The tables above describe the initial hybrid (v1). In short blocks, several waveform landmarks can belong to one strummed chord. The original count gate sometimes discarded the entire spectral list in a block while keeping it on the full recording. The revised hybrid allows up to three waveform landmarks per spectral landmark and interpolates each local spectral maximum with a parabola. Its timing correction is bounded by half a hop. A fixed half-hop advance was rejected because it reduced synthetic ±2 ms F1 from .816 to .782.

Reproduce using the local labeled root and its five additional guitar takes. Both groups now count as development data because the follow-up consulted both. The direct call uses each take's BPM, the stream calls the production block reader, and both use strum mode. The synthetic benchmark above also remains runnable.

```sh
PYTHONPATH=scripts .venv/bin/python research/strings_transfer.py "$IDMT_ROOT" --more "$IDMT_ROOT/validation"
```

| Guitar subset | v1 F1 ±5 / 10 / 30 ms | Revised F1 ±5 / 10 / 30 ms | Revised TP / FP / misses ±5 | Seconds v1 → revised |
|---|---|---|---|---|
| 3 takes direct | .55372 / .77686 / .90909 | .57025 / .77686 / .90909 | 69 / 42 / 62 | .291 → .285 |
| 3 takes stream | .49811 / .70943 / .83019 | .55870 / .76113 / .89069 | 69 / 47 / 62 | .308 → .300 |
| 5 extra direct | .69478 / .76037 / .78179 | .70147 / .76305 / .78179 | 524 / 105 / 341 | .769 → .760 |
| 5 extra stream | .67529 / .73997 / .76326 | .68176 / .74256 / .76326 | 527 / 154 / 338 | .811 → .802 |

The streamed ±5 ms result on the additional takes barely exceeds Preview 11 (.68052). One take accounts for 196 of the 338 misses. Small single-run runtime differences are within expected variability. The synthetic replay scored .8242 / .8730 / .8980 / .9254 at ±2 / 5 / 10 / 30 ms with 239 false positives and 594 misses at ±5 ms. The six guitar cases of the independent onset generator's test split retained 54/54 at ±5 ms and zero false positives. A clipped-window regression also checks absolute timestamps and excludes the leading context. More independent performers are needed to establish transfer.

## Level control and sustained chords

The next revision (v3) compares two 32 ms Hann spectra separated by a 32 ms gap. For a picked guitar only, a rejected waveform peak can survive when sustained treble rises, the body remains audible and positive spectral change exceeds half of the new spectrum's norm. The strum count gate now considers the same spectral change. Weak waveform novelty favors sparse anchors and strong novelty supports dense anchors. It preserves isolated strong waveform changes when taking the sparse path. These are heuristics. A slide or an effect can also change the spectrum.

Run from the source root with the same NumPy and SciPy environment as above.

```sh
PYTHONPATH=scripts .venv/bin/python research/guitar_sustain.py
PYTHONPATH=scripts .venv/bin/python research/guitar_sustain.py --test
```

Development used seeds 11–13 at 44.1 kHz. The candidate and generator were fixed before testing seeds 88241–88245 at 24 and 48 kHz. Both splits share the same generator. The 501.2 s test set uses 80 twelve-attack sequences and 80 single attacks with 2.6 s tails. Dry, hard-clipped, RMS-compressed and driven two-reflection variants share note schedules. Each strum label is the first string. Sequence F1 uses the chronological onset matcher. The tail column separately counts detections more than 100 ms after the only attack in each isolated clip.

| Sequence | v2 → v3 F1 ±5 ms | v2 → v3 F1 ±10 ms | v2 → v3 tail count |
|---|---|---|---|
| Pick dry | .8957 → .9052 | .9304 → .9397 | 0 → 0 |
| Pick limited | .5595 → .7330 | .5714 → .7435 | 0 → 0 |
| Pick compressed | .8734 → .8734 | .9083 → .9083 | 0 → 0 |
| Pick driven | .6120 → .7610 | .6667 → .8098 | 0 → 0 |
| Strum dry | 1 → 1 | 1 → 1 | 36 → 8 |
| Strum limited | .1667 → .6383 | .1818 → .7234 | 2 → 6 |
| Strum compressed | .8658 → 1 | .8745 → 1 | 17 → 0 |
| Strum driven | .1972 → .9211 | .2254 → .9298 | 5 → 1 |

Picked sequence F1 at ±2 / 5 / 10 / 30 ms changed from .6667 / .7556 / .7901 / .8148 to .6814 / .8238 / .8565 / .8798. Strums changed from .5987 / .6577 / .6685 / .7060 to .7388 / .9040 / .9241 / .9241. Both revisions matched all 80 isolated first attacks within 5 ms. Hard clipping remains difficult. Strum sequence false positives increased from 1 to 8 in that condition and misses fell from 109 to 60. Dry picked F1 at ±2 ms decreased from .7826 to .7759. Detection took .815 and .843 seconds in one local paired run. These timings exclude signal generation, I/O and rendering.

The v2 results are historical measurements from local source snapshots (SHA-256 prefixes 2f874c33a1 for guitar_attack and 022672b11e for events). The revised production path retained the 864 s synthetic scores, both streamed IDMT group scores and all 54 independent guitar starts at ±5 ms. The new benchmark exercises the interval detector directly. None of these comparisons measures edit quality or human perceptual timing.
