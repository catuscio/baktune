# Timing and optional analysis checklist

Preview 11 baseline `2aedac1`. Phases 1–2 use no external weights. Keep musician approval and dry audio independent of all analysis results.

## Phase 1

- [x] Shared sample events, purpose filters, adaptive dual-resolution flux, envelope, retrigger and refinement
- [x] Multi-mic lag evidence, duplicate/bleed handling, flam/roll/ghost protection
- [x] Bass periodicity and harmonic evidence, guitar attacks and slide guards
- [x] Whole-song, detail, tempo, splice protection and cache integration
- [x] Independent synthetic generator with separate development and evaluation splits
- [x] Baseline comparison at ±5 ms including decay stress and timing cost

## Phase 2

- [x] Monotone reference matching with skips and per-source groove estimates
- [x] No-move option, constrained group timing path and risk rejection
- [x] Experimental perceptual landmark comparison
- [x] Joint fade search with correlation and multiband cancellation scoring
- [x] Surface proposals separately from measurements in project and agent paths
- [x] TLA+ invariants with negative controls and executable regression tests
- [x] Lint, types, suite and local multitrack smoke check

## Validation beyond synthetic evidence

- [x] [AG-PT-set held-out guitar recordings](../research/precise_guitar.md) and [IDMT development data](../research/strings_transfer.md)
- [x] Two local drum takes, instrument previews and original-file checks
- [x] [Whole-song timing, peak memory and repeatability](../research/drum_cost.md)
- [ ] Musician blind listening and onset labels for the local band performances

## Phase 3 — optional analysis

- [x] Local add-on registry, explicit downloads, verified import, enable, disable and remove
- [x] Separate ONNX Runtime, Small, Full and guitar artifacts
- [x] Tempo disagreement, guitar corroboration, DSP fallback and cache invalidation
- [x] Setup controls, offline child and synthetic model probes
- [x] [Published pack downloads and native setup checks with the packaged engine](verification.md#preview-12-package-checks)
- [x] [Real annotated beat and guitar accuracy comparison](../research/real_model_validation.md) on 12 recordings, with upstream training overlap disclosed
