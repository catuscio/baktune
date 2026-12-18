# Drum model feasibility and time-resolution probe

Research only. No third-party checkpoint downloaded, deserialized, converted or shipped. No model accuracy, memory or runtime was measured. Public metadata checked 2026-12-19.

## ADTOF

The [official repository at b3968fb](https://github.com/MZehren/ADTOF/tree/b3968fb332f69b65ee07c089fc62f436503755db) identifies its license as CC BY-NC-SA 4.0. Its [models directory](https://github.com/MZehren/ADTOF/tree/b3968fb332f69b65ee07c089fc62f436503755db/adtof/models) has a TensorFlow checkpoint with a 5,419,973-byte data shard for Frame_RNN_adtofAll_0. This is a shard size, excluding index, dependencies and runtime. The [inference notebook](https://github.com/MZehren/ADTOF/blob/b3968fb332f69b65ee07c089fc62f436503755db/bin/drumTranscriptor.ipynb) selects that fold. [Prediction settings](https://github.com/MZehren/ADTOF/blob/b3968fb332f69b65ee07c089fc62f436503755db/adtof/model/hyperparameters.py) use 100 Hz. The separately maintained [PyTorch port](https://github.com/xavriley/ADTOF-pytorch/tree/85c192e78f716ea0b111cc8a5ee4a8f6a3a4f8a9) has a 3,617,805-byte PTH file. A port does not establish permission for commercial distribution of derived weights. Keep both out of the catalog. Before any authorized evaluation, check permissions and exact preprocessing, match class posteriors and frame origin against the original fold, and test whether close-mic bleed causes simultaneous class errors. Require a reviewed data-only interchange format.

## Noise-to-Notes

The [authors' paper](https://arxiv.org/html/2509.21739v1) describes diffusion over simultaneous onsets and velocities, a 441-sample hop at 44.1 kHz and 50 ms scoring tolerance. Inference timing uses an A100 and five-second segments. No official weight package or commercial weight terms were confirmed from the paper or title/author searches. The article license alone cannot qualify a checkpoint. Require provenance for any feature encoder as well as the denoiser, then measure seed variance, 1/5/10-step latency and segment-boundary effects on local hardware. Test without high-level conditioning separately. Velocity labels cannot determine edit eligibility.

## Independent synthetic sensitivity experiment

Run `.venv/bin/python research/drum_frame_probe.py`. For each exponential decay coefficient, reuse the same ten schedules (seeds 7300–7309, 18 snare hits per schedule, 48 kHz). Round every true timestamp to the nearest 10 ms frame, optionally shift it one frame late, then optionally refine on the waveform by the strongest 1 ms rise in mean absolute amplitude within ±6 ms. Table cells count proposals within ±2/5/10 ms out of 180. Every method gets 180/180 at ±50 ms. There is one proposal per truth by construction, so these are paired timing errors, **not detector F1**.

| Decay | Oracle frame | Oracle + rise | One frame late | Late + rise |
|---|---|---|---|---|
| 42 | 79 / 180 / 180 | 179 / 179 / 180 | 0 / 0 / 85 | 25 / 60 / 131 |
| 20 | 79 / 180 / 180 | 168 / 178 / 180 | 0 / 0 / 85 | 20 / 49 / 112 |
| 14 | 79 / 180 / 180 | 157 / 175 / 180 | 0 / 0 / 85 | 20 / 44 / 104 |

A frame offset can dominate the entire refinement window. Even with perfect frame assignment, refinement worsened ±5 ms counts on long tails despite improving ±2 ms counts. Evaluate timestamp calibration and confidence-based abstention before using an auxiliary detector. These fixtures omit missing or duplicated events, real bleed, human labels and listening tests.
