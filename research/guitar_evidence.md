# Does Basic Pitch identify more accurate guitar attacks?

Use an existing verified analysis-pack directory. A private local IDMT development subset is optional. No network requests or registration in the app are needed. Run from the repository root with Python 3.12 on macOS arm64.

```sh
scratch=$(mktemp -d)
HOME="$scratch" TMPDIR="$scratch" PYTHONPATH=scripts .venv/bin/python -B research/guitar_evidence.py "$PACKS" --root "$IDMT_ROOT"
```

The program checks both runtime and model digests against the catalog, extracts ONNX Runtime 1.32.0 in a temporary directory, disables telemetry before import, and runs Basic Pitch 0.4.0 locally on CPU. All inputs use the same guitar strum detector at a 150 ms interval, including single notes in the synthetic test. Truth and DSP timestamps are paired once in chronological order before assigning support. DP35 uses the existing monotonic assignment within 35 ms. Unique25 requires mutual uniqueness within 25 ms. No DSP times are moved. Supported-only F1 is a hypothetical filter retaining the original one-to-one assignment.

## Annotated development subset

Three takes, 131 annotations, 111 DSP markers. Entries are precision at ±5 / 10 / 30 ms. The unsupported column is especially small.

| Method | Coverage | Supported precision | Unsupported precision | Supported-only F1 |
|---|---:|---:|---:|---:|
| All DSP | 111 / 111 | .604 / .847 / .991 | — | .554 / .777 / .909 |
| DP35 | 99 / 111 | .566 / .838 / 1.000 | .917 / .917 / .917 | .487 / .722 / .861 |
| Unique25 | 87 / 111 | .563 / .828 / 1.000 | .750 / .917 / .958 | .450 / .661 / .798 |

For each policy, supported precision was lower in all three takes at ±5 ms and ±10 ms. The two-sided exact sign test gives p=.25 for each comparison assuming independent takes. At ±30 ms two takes tied and one favored support (p=1). The tiny development set cannot establish a population effect, including harm. No event-level independence assumption or model selection based on these p-values is warranted.

## Noisy synthetic probes

Same [generator and seeds](guitar_holdout.md), restricted to noisy variants. Each condition has 864 starts from 72 clips. Seed-level comparisons group rates and techniques together. The fixed strum style differs from the technique-specific comparison.

| Signal and policy | Coverage | Supported precision | Unsupported precision | Supported-only F1 |
|---|---:|---:|---:|---:|
| Noise DP35 | 678 / 678 | .898 / .951 / .988 | — | .790 / .837 / .869 |
| Noise Unique25 | 669 / 678 | .900 / .954 / .991 | .778 / .778 / .778 | .785 / .832 / .865 |
| FX + noise DP35 | 607 / 607 | .944 / 1.000 / 1.000 | — | .779 / .825 / .825 |
| FX + noise Unique25 | 606 / 607 | .944 / 1.000 / 1.000 | 1.000 / 1.000 / 1.000 | .778 / .824 / .824 |

DP35 covered every noisy candidate. Unique25 separated only nine markers in noise (two of four seed groups favored support, p=1) and one in FX + noise. There is no demonstrated gain for strict timing. Keep corroboration descriptive only. Do not promote a model-supported marker to automatic movement or discard a marker lacking model evidence.
