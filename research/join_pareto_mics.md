# Linked pressure test / 다중 마이크 접합 검증

2026-12-26 · Local research. Freeze the [severe fallback](join_pareto.md)
before this replay. Compare the same timing moves with the current
adaptive joiner. No change to product code, user recordings or sessions.

실험 전 강한 편차에만 발동하는 기준을 고정하고 기존 접합기와 동일한
이동 조건으로 비교했다. 제품 코드, 사용자 녹음, 세션은 바꾸지 않았다.

- **Recorded performances.** Verify all source digests from the
  [ENST study](kit_enst.md), noncommercial local use. Stack original
  kick, snare and hat close mics in that order. Choose the eligible
  labelled strike nearest each take midpoint, leaving a full second
  around it. Keep near-unisons within 10 ms. Exclude other neighbours
  closer than 80 ms. Normalize the excerpt peak to 0.65. Rotate the
  synthetic shift magnitude through 6, 11, 15, 19 ms and try both
  directions with all local attack labels supplied.
- **Acoustic samples.** Repeat the 240 movements from [linked DRSKit
  and CrocellKit tests](joins_mics.md) on constructed schedules, with
  their existing linked-channel groups. The single-channel, stereo,
  six-channel and nine-channel layouts share the same process.

실연주 자료는 ENST 원본 해시를 확인해 킥·스네어·하이햇 순서로 묶었다.
중점에 가장 가까운 적격 타격 전후 0.5초를 사용했다. 10 ms 이내 동시
타격은 유지하고 80 ms 미만의 다른 이웃은 제외했다. 피크를 0.65로
맞추고 6·11·15·19 ms 양방향으로 이동했다. 두 번째 자료는 DRSKit과
CrocellKit 단타 녹음을 기존 합성 일정에 맞춰 모노, 스테레오, 6채널,
9채널로 조합한 이동 240건이다. 원본과 마찬가지로 알려진 타격 위치를
입력했고 실제 청취 선호는 평가하지 않았다.

## Gates / 기준

Use the independent [linked render audit](joins_mics.py). Reject a
single increase >0.01 dB in active 12 ms loss or gain, >0.25 dB in
mid/side balance error or 60 ms tail error, any new warnings or failed
integrity, or >20% additional process CPU. Unchanged renders reuse
their audit. A proposed replacement must pass full review with the
original channel groups. Time only refinement and additional work.
Exclude synthesis, source verification and the external audit.

독립 검사에서 활성 대역 12 ms 손실·증폭 중 0.01 dB 초과 악화,
중앙·측면 균형 또는 60 ms 잔향 오차의 0.25 dB 초과 악화가 한 건이라도
있으면 보류한다. 경고 추가, 무결성 실패 또는 CPU 시간 20% 초과 증가도
보류 조건이다. 원래 채널 그룹으로 전체 검사를 통과한 대안만 사용한다.
시간은 기존 접합 최적화와 추가 작업만 측정했다.

## Paired measurements / 측정 결과

| Source | Screened | Changed | Non-pass | Mean loss dB | Mean gain dB | Max loss / gain dB | CPU s | Median wall ms | p95 wall ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ENST | 201/292 | 3 | 117 → 117 | 2.458 → 2.447 | 1.085 → 1.084 | 11.148 / 10.035 | 21.27 → 24.12 | 58.1 → 69.7 | 115.4 → 136.0 |
| DRS/Crocell | 145/240 | 5 | 92 → 92 | 2.402 → 2.399 | 0.650 → 0.648 | 10.675 / 7.896 | 22.49 → 25.55 | 43.5 → 51.5 | 138.8 → 169.4 |

Maxima did not move. All renders passed integrity. No new warnings or
overloads. No missing ENST takes. No balance increase, maximum tail
increase 0.034 dB on ENST and 0.109 dB on samples. One parallel pass,
extra CPU 13.4% / 13.6% and elapsed time 13.4% / 21.4%, respectively.
Timing varies with load.

최댓값 변화, 무결성 실패, 경고 추가, 과부하, ENST 누락은 없었다.
균형 오차 증가는 없었고 잔향 오차 증가는 각각 최대 0.034 dB와
0.109 dB였다. 두 자료를 동시에 한 번씩 실행했다. CPU는 13.4%와
13.6%, 경과 시간은 13.4%와 21.4% 늘었다. 부하에 따라 달라질 수 있다.

**Keep experimental.** Only eight of 532 edits changed. On
`cro-snare/0/6` the screen reduced gain 0.216 → 0.015 dB and
unthresholded loss 0.806 → 0.467 dB. The independent audit excludes
reference windows below −65 dB. Active-band loss increased 0.244 →
0.467 dB. The new worst active loss is at the entry seam, 290–3300 Hz,
reference −55.15 dB. Optimizing a nearly silent term can conceal a
larger error in a more active band. This failed the predeclared gate.
No listening conclusion follows.

**제품 반영 보류.** 532건 중 8건만 바뀌었다. Crocell 스네어 첫 사례의
+6 ms 이동에서 증폭은 0.216 → 0.015 dB, 전체 손실은 0.806 →
0.467 dB로 줄었지만 기준 −65 dB 미만을 뺀 활성 대역 손실은 0.244 →
0.467 dB로 늘었다. 새 최악 지점은 진입 접합의 290~3300 Hz였고 기준은
−55.15 dB였다. 약한 대역에서 얻은 개선이 더 큰 대역의 악화를 가려
사전 기준을 통과하지 못했다. 청감상 차이는 확인하지 않았다.

## Replay / 재현

```sh
export PYTHONPATH="scripts:$RESEARCH_DEPS"
python research/join_pareto_mics.py --enst "$ENST"
python research/join_pareto_mics.py --drs "$DRS" --cro "$CRO" --midi "$GMD"
```

Input digest prefixes / 입력 해시 앞자리
ENST `34aa8e12177d`, DRS/Crocell `0e7cf06cf6d0`.
