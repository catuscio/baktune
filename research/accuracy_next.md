# Accuracy, timing and cost / 정확도·타이밍·처리 비용

2026-12-20 · Local development sources after Preview 12 `e955d16`.
The public release is unchanged. Each linked study identifies its inputs,
method and snapshot. Repeated experiments share instruments and sometimes
songs. Reported percentages cannot be added or compared across unlike tasks.
Only same-input comparisons support differences. No single leaderboard tests
this entire workflow. We have no evidence for an overall SOTA claim.

2026년 12월 20일 기준 Preview 12 이후의 로컬 개발 소스다. 공개 버전은
그대로다. 링크한 실험마다 입력·측정법·빌드가 다르며 악기와 곡이 겹치는
경우가 있다. 같은 입력에서 측정한 값끼리만 비교한다. 전체 작업 흐름을
같은 조건에서 평가하는 공통 순위는 없으며 전 분야 최고 성능은 입증하지 못했다.

## Built-in analysis / 기본 분석

The default app includes DSP, the player and the agent connection. No neural
weights, inference engine or model download is needed. Entries use pooled
one-to-one marker F1 unless labeled otherwise. A marker is a cue to listen.
Only the musician may approve a take.

기본 앱은 DSP·플레이어·에이전트 연결을 포함한다. 신경망 가중치나 추론
런타임을 포함하거나 자동으로 받지 않는다. 별도 설명이 없으면 악기별
일대일 대응 후 검출 수를 합친 F1이다. 마커는 들어 볼 위치를 안내하며
연주자만 테이크를 승인할 수 있다.

| Evidence / 근거 | Baseline / 기준 | Candidate / 후보 | Scope / 범위 |
|---|---:|---:|---|
| [Long snare decay / 긴 감쇠](snare_next.md) | 97.34% | 99.64% | Hardest synthetic, 560 labels, ±5 ms / 합성 최장 감쇠 |
| [Virtuosity](snare_next.md) | 73.64% | 88.37% | 992 clips from recorded strikes, ±5 ms / 녹음 타격 재조합 |
| [DRS and Muldjord snare](snare_next.md) | 84.01% | 87.52% | 1,100 clips, ±5 ms / 스네어 1,100구간 |
| [Five kits / 다섯 키트](kit_balance.md) | 74.35% | 87.95% | 44,706 labels, human MIDI + samples, ±20 ms / 연주 MIDI 합성 |
| [ENST-Drums](kit_balance.md) | 66.48% | 73.62% | 146 recorded close-mic triplets, ±20 ms / 실연 근접 마이크 |
| [AG-PT-set](guitar_next.md) | 82.63% / 92.02% | 89.53% / 93.30% | 319 additional clips, ±2 / ±5 ms / 기타 추가 녹음 |
| [FiloBass](bass_attack.md) | [38.29%](bass_change.md) | 40.35% | 48 isolated stems, ±5 ms / 베이스 48곡, 단계별 비교 |
| [IDMT bass](bass_attack.md) | 19.91% | 20.22% | 17 files, ±5 ms, last refinement / 마지막 정밀화 단계 |
| [Bass window stability / 베이스 구간](string_window.md) | 1,272 | 0 | Eligibility flips at shared markers after a 44-sample shift / 같은 위치의 편집 판정 반전 |
| [GuitarSet pulse / 템포](pulse_divisions.md) | 16 / 360 | 209 / 360 | Offered one or two candidates / 한 개 또는 두 개를 제시 |
| [Known-tempo downbeats / 첫 박](downbeat_next.md) | — | 16 / 17 | Only 17 of 77 WAVs offered a phase / 77개 중 17개만 제시 |

On GuitarSet two recordings received a single DSP suggestion. Of the 207
pairs, 205 contained the reference tempo. The other 151 remained unknown.
A correct member of a pair still requires a choice. Read the [alternative
trackers](tempo_reference.md), [rhythmic ambiguity](beat_sources.md),
[small-sample caveats](pulse_refine.md) and [label audit](guitar_refine.md).
Bass precision remains limited. A [dual-lag experiment](bass_teager.md)
improved the 14-song subset but lost overlapping notes in controls.
At ±50 ms FiloBass rises to 88.60% and IDMT
to 92.46%. A wide scoring window does not establish edit-point accuracy.
See [bass detector comparisons](bass_reference.md), [real recording sources](bass_sources.md)
and [guitar detector comparisons](guitar_reference.md).

GuitarSet의 단일 DSP 추천은 2개뿐이다. 두 후보를 제시한 207개 중 205개에
정답 템포가 있었고 151개는 보류했다. 복수 후보는 연주자 확인이 필요하다.
베이스 [이중 시차 후보](bass_teager.md)는 14곡에서 개선됐지만 겹치는 음이
있는 대조군에서 악화됐다. ±50ms F1은 FiloBass 88.60%, IDMT 92.46%지만 이 허용 폭으로
편집점의 정확도를 입증할 수 없다. 독립 추적기·주석 한계는 위 기록에 있다.

## Preserve the performance / 연주 보존

- [Grid and reference](pocket_next.md) group offsets by source, subdivision,
  beat within the bar, meter and section where supported. The three four-bar
  120 BPM examples (+12 throughout, 0/+20 alternating and +15/−15 alternating)
  gave 0/8/16 unwanted shifts before and 0/0/0 after, with and without a guide.
- In the first GMD test passage, 77 performances included 446 injected slips.
  Grid-only collateral moves fell from 2,486 to 33. Improved slips also fell
  from 304 to 70. With a simulated partner, collateral fell from 1,012 to
  38, improved slips from 365 to 349 and all-hit MAE from 1.700 to 0.602 ms.
  The later grid-only passage regressed slightly against the previous candidate.
- In [paired three-kit renders](kit_pocket.md), seven of 14,808 untouched
  attacks received proposals, down from 540. Only 23 of 606 injected slips
  improved. Mean error was 1.120 ms versus 1.139 ms for doing nothing.
  These proposals do not establish that an original deviation was a mistake.

마디·박자표·섹션을 고려한 [그루브 추정](pocket_next.md)에서 사용자가 제시한
4마디 패턴 세 가지의 불필요한 이동은 기준 악기 유무와 관계없이 0/8/16회에서
0/0/0회가 됐다. GMD 첫 시험 77개에서 그리드만 사용한 부수 이동은
2,486→33회였고 주입 오류 446건 중 개선도 304→70건으로 줄었다. 가상 기준
악기를 쓰면 부수 이동 1,012→38회, 개선 365→349건, 전체 오차
1.700→0.602ms였다. 후반 그리드 구간은 직전 개발본보다 소폭 악화됐다.
[세 키트](kit_pocket.md) 원본 14,808타에서 제안은 540→7건으로 줄었다.
주입 오류 606건 중 23건만 개선됐고 그대로 둘 때와 전체 오차 차이는
0.019ms였다. 실제 연주자의 의도는 이 시험으로 확정할 수 없다.

## Optional packs / 선택 팩

Only the musician can enable a use. The [Mac guide](../docs/free-preview.md#packs)
separates published downloads from source experiments. Import and activation
are independent. Removing or repairing a broken dependency disables affected
modes. Failures retain DSP and must be retried before reusing model evidence.

[설치 안내](../docs/free-preview.ko.md#packs)에서 공개 파일과 실험 기능을
구분한다. 가져오기와 사용 동의는 별개다. 파일 삭제·손상 복구 후에는
필요한 모드만 다시 켠다. 실행이 실패하면 기본 분석으로 돌아가며 실패한
결과는 모델 근거로 재사용하지 않는다.

| Mode / 모드 | Result / 결과 | Constraint / 제한 |
|---|---|---|
| [Beat This! Small, Full, Ensemble](beat_ensemble.md) | GuitarSet ±3% BPM 253, 211, 278 / 360. Ensemble beat / downbeat F1 83.07% / 64.95% | Model-only timing study. Both weights and a separate choice required for ensemble / 모델 출력 평가, 두 파일과 별도 선택 필요 |
| [Basic Pitch guitar](guitar_pack.md) | 13,416 of 14,810 AG markers supported / AG 마커 중 모델 일치 | Evidence only. Filtering by agreement loses hits / 일치만 요구하면 누락 증가 |
| [Basic Pitch bass](bass_pack.md) | 23,940 of 24,105 supported FiloBass markers matched at ±50 ms. Only 181 of 470 extra cues matched at ±5 ms | Listening cues only. Separate opt-in / 기타와 따로 켜는 청취 안내 |
| [Drum Bleed 1](drum_bleed.md) | Five-kit F1 87.95→91.10%, ENST 73.62→78.43% at ±20 ms | Import only. ENST lost 293 matches while removing 2,581 unmatched markers / 가져오기 전용, 정검출 손실 동반 |

The [actual setup tools](tempo_setup.md) returned two correct automatic
BPMs in either mode. Of 199 pairs with one model-supported choice,
171 of those choices matched. All 199 still required input.
Conflicting octave and unrelated model estimates produce `conflicted` with
a null automatic BPM and no downbeat prefill. Supplying the musician's BPM
takes precedence. Neither a prediction nor a [confidence score](confidence_probe.md)
can authorize an edit. The [pack state model](../formal/README.md) checks
finite consent and file-state transitions.

[실제 설정 경로](tempo_setup.md)는 두 모드 모두 2곡만 자동 입력했고 둘 다
맞았다. 모델이 한쪽을 지지한 199곡 중 171곡이 맞았다. 199곡 모두 확인이
필요했다. 배속·다른 템포 충돌은 `conflicted`로 알리고 자동 BPM과 첫 박 추천을
보류한다. 사용자가 입력한 BPM이 우선이다. 모델·[신뢰도](confidence_probe.md)는
승인을 대신하지 않는다. [팩 상태 모델](../formal/README.md)은 유한한
동의·파일 상태 전이를 검증한다.

## Editing and performance / 편집과 성능

In [448 synthetic linked-mic cases](preview_neighbors.md) the automatic
preview now protects quiet hits from the whole-song analysis even when
local detection misses them. Of 400 proposals, the number that passed
without changing the adjacent hat went from 243 to 256. Passes with a
changed hat fell from 131 to zero. Holds increased from 26 to 144.

[연결 마이크 합성 448건](preview_neighbors.md)에서 구간 검출이 놓친
조용한 타격도 전체 분석을 이용해 보호했다. 제안 400건 중 인접 하이햇을
유지하며 통과한 건수는 243→256건, 바꾸고도 통과한 건수는 131→0건이었다.
보류는 26→144건으로 늘었다.

[Joint fade selection](joins_next.md) reduced the median maximum deviation
in 350 recording-based cases from 1.877 to 0.774 dB. Non-passes went from
124 to 66. In [240 linked-mic trials](joins_mics.md) the median fell from
2.881 to 1.889 dB while the deepest loss increased from 9.123 to 10.841 dB.
[Shortening one fade](joins_single.md) increased a stereo imbalance in a separate
test. [Short cancellation tests](render_audit.md) and [blind comparison materials](listening.md)
cover other risks. No listeners have scored these renders. See the
[Mac performance comparison](runtime_next.md), [verification log](../docs/verification.md#development-audio)
and [reproduction commands](../docs/developer.md#local-development-build-on-apple-silicon).

[접합 공동 최적화](joins_next.md)에서 실제 음원 기반 350건의 최대 편차 중앙값은
1.877→0.774dB, 비통과는 124→66건이었다. [연결 마이크 240건](joins_mics.md)의
중앙값은 2.881→1.889dB로 줄었지만 최악 손실은 9.123→10.841dB로 커졌다.
[한쪽 페이드를 줄인 실험](joins_single.md)에서는 별도 사례에서 스테레오
균형이 악화됐다. [짧은 상쇄 검사](render_audit.md)와 [블라인드 청취 도구](listening.md)는
별도로 검증했다. 사람의 청취 평가는 진행하지 않았다.
[Mac 성능](runtime_next.md)과 [빌드 검증](../docs/verification.md#development-audio)을 함께 읽는다.
