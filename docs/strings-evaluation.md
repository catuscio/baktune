# Onset evaluation

Development check on [IDMT-SMT-Bass Single Track](https://zenodo.org/records/7544099) and a subset of [IDMT-SMT-Guitar](https://zenodo.org/records/7544110). Recordings and annotations stay outside the repository. Follow each dataset's usage terms. Keep the bass archive as bass.zip in a private directory, with the first three Ibanez 2820 slow rock_blues 100 BPM WAVs and their matching onset TXT files alongside it. Run `uv run --locked scripts/evaluate_strings.py /path/to/directory`.

| Material | Annotated | Detected | Matched | Precision | Recall | Median absolute error of matches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bass, 17 tracks | 948 | 1041 | 776 | 74.5% | 81.9% | 10.5 ms |
| Guitar, 3 tracks | 131 | 135 | 108 | 80.0% | 82.4% | 4.6 ms |

The evaluator uses chronological one-to-one pairing within ±30 ms. The fixed 100 BPM parameter sets detector separation only. We tuned the bass window and thresholds on these recordings. This is a development measurement with no held-out validation. The 30 ms tolerance defines scoring, not a musical target. Bass release estimates were available on 303 matched notes with median absolute difference 34.8 ms. No guitar release annotations were used. Verify all markers, especially quiet attacks, legato, changes in tone and releases. There is no automatic correction based on these statistics.
