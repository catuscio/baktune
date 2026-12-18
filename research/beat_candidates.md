# Optional beat tracking experiments

These are offline synthetic probes. No private recordings, approvals or exports
were used. Results describe this adapter, not an independent real-music benchmark.

## Candidates and provenance

- [Beat This!](https://github.com/CPJKU/beat_this/tree/b95c8ab0c58c2d9fcfd40508ae8dffbc05ac4f5c)
  publishes [small0 and final0 checkpoints](https://cloud.cp.jku.at/index.php/s/7ik4RrBKTS273gp).
  The converter pins both input digests and uses the official weights-only loader.
  Retain the [MIT notice](https://github.com/CPJKU/beat_this/blob/main/LICENSE)
  for the code and weights. Consult upstream's training data notes before distribution.
- [Masked Diffusion Enables Coherent Beat Tracking](https://github.com/fosfrancesco/md_beat_this#available-models)
  offers [official releases](https://github.com/fosfrancesco/md_beat_this/releases/tag/v1.0)
  including run ensembles and individual folds. The authors' [research-only
  notice](https://github.com/fosfrancesco/md_beat_this#license) covers code, weights,
  predictions and activations under CC BY-NC 4.0. Their [inference code](https://github.com/fosfrancesco/md_beat_this/blob/main/md_beat_this/inference.py)
  loads .ckpt files. No diffusion assets were downloaded or run for this product.
  A separate authorized noncommercial evaluation could use the same generated
  inputs. Published activations alone cannot reproduce iterative decoding. No
  performance comparison with diffusion is claimed.

## Conversion and fit

Run in a separate Python 3.12 research environment with the pinned upstream
revision, torch and torchaudio 2.11.0, ONNX, ONNX Runtime 1.32.0 and SciPy.
Provide the two official local checkpoint files. Run each probe in a fresh process.

```sh
export PYTHONPATH=scripts
python research/export_beat_this.py "$CHECKPOINTS" "$OUTPUT" --tile
python research/beat_candidates.py "$OUTPUT/small0.onnx"
python research/beat_candidates.py "$OUTPUT/final0.onnx"
```

The fixed ONNX input contains 1,500 frames of 128 Slaney mel bands at 50 fps.
Tiling divides the queries into 12 groups while retaining all keys. Each
window discards six edge frames on both sides. Short excerpts receive additional
zero padding, so model parity on them is not implied. The adapter uses SciPy
resampling and filters unsupported downbeats. The parity check at 22,050 Hz
covers logits on one 29.74-second pattern and excludes resampling.

| Tiled model | ONNX bytes | Max abs logit error, same features | Max error with adapter features | Adapter + inference |
|---|---:|---:|---:|---:|
| small0 | 9,985,560 | 0.00005055 | 0.00005723 | 0.292 s |
| final0 | 82,592,618 | 0.00002194 | 0.00002194 | 0.401 s |

On macOS arm64, CPU provider, two intra-op threads, the three probes below
peaked at 516 MB (small0) and 596 MB (final0) process RSS. Untiled exports
peaked at 1,050 and 1,127 MB. Disabling the runtime CPU arena and memory pattern
on tiled exports reduced these to 380 and 498 MB in one additional run.
RSS includes Python, runtime and libraries. Single-run timings exclude loading.

## Synthetic ambiguity and recovery

Eight bars of 4/4 with accents and eighth notes include one silent bar
(bar four). Ground truth continues through silence. Match events one-to-one
within 70 ms. Recovery counts missed beats from the first sounding beat of
bar five. Tempo is derived from the median inter-beat interval.

| Model | Target BPM | Reported BPM | Beat F1 | Downbeat F1 | Missed on return | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| small0 | 72 | 142.86 | 0.674 | 0.667 | 0 | 0.286 |
| small0 | 120 | 120 | 0.985 | 1.000 | 0 | 0.280 |
| small0 | 144 | 142.86 | 0.985 | 1.000 | 0 | 0.273 |
| final0 | 72 | 142.86 | 0.660 | 0.615 | 0 | 0.401 |
| final0 | 120 | 120 | 1.000 | 1.000 | 0 | 0.412 |
| final0 | 144 | 142.86 | 0.985 | 1.000 | 0 | 0.386 |

Both models recovered the first audible beat yet chose double time at 72 BPM.
The 20 ms frame clock quantizes the median interval near 144 BPM to 420 ms.
Keep half/double-time alternatives visible and preserve musician-defined tempo
and meter. This small probe cannot establish a preferred model for live bands.
