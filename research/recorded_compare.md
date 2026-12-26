# Matched single-mic core comparison / 실제 연주의 단일 마이크 비교

2026-12-26, development baseline `c8f7e17`. Local noncommercial study
using [ENST-Drums v1, credits and restrictions](kit_enst.md). Three
drummers, 146 phrase/solo performances, 438 microphone tracks. Reuse
the [verified file manifest, assignments, chronological one-to-one
matcher and quiet labels](kit_enst.py). All three input digests must
match for each role. The same performances appeared in earlier
development audits. No new tuning, new holdout, listener votes, user
data, model fitting, edits or audio redistribution.

ENST-Drums v1의 세 연주자, 프레이즈와 솔로 146개, 마이크 트랙 438개를
이용한 로컬 비영리 연구다. 기존 역할별 정답, 시간순 일대일 대응,
약음 분류를 재사용하고 세 연주자 입력 해시를 역할별로 확인한다.
기존 실험에 사용한 자료다. 이번 비교에서 조정, 학습, 청취 평가 또는
음원 재배포는 하지 않았다.

## Protocol / 방법

Each microphone is tested alone. Resample the full 44.1 kHz mono
take once via [the harness](reabeat.py), round and clip to PCM16 at
22.05 kHz for all three cores. No per-take normalization, annotation
alignment correction or per-product threshold tuning. Score against
native 44.1 kHz labels at ±5 and ±20 ms. These are role detections.
An onset from another instrument audible on the selected mic may be
an unmatched prediction even if the physical sound is real.

- BakTune uses the named role's normal mono detector. Neither linked
  fusion nor the optional drum pack is applied.
- [MK Slicer 3.22](mkslicer.py) uses its default gate and offset.
- [ReaBeat 0.9.1](reabeat.py) uses enabled refined markers.
  Both Lua cores run with the project's pinned source checks and host
  stubs. Neither is given an instrument class. No DAW UI, human
  threshold tuning or complete product workflow is measured.

마이크별로 독립 평가했다. 44.1 kHz 모노 전체를 한 번 변환한 동일한
22.05 kHz PCM16을 사용했다. 음량 정규화, 정답과의 시간차 보정,
제품별 임계값 조정 없이 원본 시각에서 ±5 ms와 ±20 ms로 평가했다.
해당 악기의 타격만 정답이다. 다른 악기가 실제로 들려도 일치하지
않는 예측으로 잡힐 수 있다.

박튠은 악기 역할을 지정한 일반 모노 검출만 사용했다. 마이크 통합과
선택 모델은 껐다. MK Slicer는 기본 게이트와 오프셋, ReaBeat는 활성화된
정밀 마커를 썼다. 두 Lua 검출부는 악기 종류를 입력받지 않으며 버전
고정 소스와 모의 호스트를 사용한다. 전체 제품이나 DAW 작업 비교는 아니다.

Quiet means below the 25th percentile of first-15-ms power within
the native take and role for roles with at least four labels. Bleed
can change this classification. It does not identify ghost notes.
Simultaneous means another role within 10 ms. The subsets overlap.
Some soft timekeeping taps have no annotations. The tight window is
sensitive to annotation placement and microphone arrival latency.

약음은 같은 녹음에서 해당 악기 정답이 4개 이상일 때 원본 첫 15 ms
파워의 하위 사분위수 미만을 뜻한다. 블리드가 영향을 주므로 고스트
노트의 정답으로 볼 수 없다. 동시 타격은 10 ms 안에 다른 역할의
주석이 있는 경우다. 두 집합은 겹칠 수 있다. 일부 약한 박자 유지용
타격은 주석에서 빠졌으며 좁은 허용치는 마이크 도달 지연과 주석 위치에
민감하다.

## Results / 결과

Pool the three performers by summing counts. The all row sums counts
again over roles, with 3,632 quiet and 7,220 simultaneous labels. Q and
S denote recall on each subset. Tolerances in ms. TP/FP is matched /
unmatched markers. F1 = 2 TP / (labels + TP + FP).

연주자별 건수를 합산했다. 전체 행은 역할별 건수도 합산하며 약음
3,632개와 동시 타격 7,220개를 포함한다. Q와 S는 각각 약음과 동시
타격의 재현율이다. TP/FP는 대응된 마커와 대응되지 않은 마커 수다.

| Role | Core | Labels | TP/FP 5 | F1 5 | Q 5 | S 5 | TP/FP 20 | F1 20 | Q 20 | S 20 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | BakTune | 14398 | 8572/17057 | 42.83% | 37.7% | 69.3% | 12946/12683 | 64.69% | 77.7% | 94.5% |
| all | MK | 14398 | 9668/17438 | 46.59% | 39.9% | 81.1% | 13360/13746 | 64.38% | 84.1% | 97.9% |
| all | ReaBeat | 14398 | 7152/9053 | 46.74% | 25.1% | 64.3% | 10159/6046 | 66.39% | 40.9% | 89.1% |
| hat | BakTune | 4917 | 2465/6860 | 34.62% | 26.6% | 55.9% | 4408/4917 | 61.90% | 83.6% | 90.5% |
| hat | MK | 4917 | 3031/7530 | 39.17% | 24.8% | 77.1% | 4479/6082 | 57.88% | 78.9% | 97.9% |
| hat | ReaBeat | 4917 | 1617/4758 | 28.64% | 6.5% | 49.7% | 2771/3604 | 49.08% | 21.1% | 84.1% |
| kick | BakTune | 4214 | 3427/3081 | 63.92% | 73.1% | 84.0% | 4119/2389 | 76.83% | 94.9% | 99.0% |
| kick | MK | 4214 | 3583/2583 | 69.04% | 77.4% | 88.1% | 4085/2081 | 78.71% | 96.0% | 98.0% |
| kick | ReaBeat | 4214 | 3267/911 | 77.86% | 62.8% | 80.8% | 3906/272 | 93.09% | 80.9% | 95.5% |
| snare | BakTune | 5267 | 2680/7116 | 35.58% | 19.7% | 66.9% | 4419/5377 | 58.67% | 58.4% | 93.6% |
| snare | MK | 5267 | 3054/7325 | 39.04% | 24.1% | 77.1% | 4796/5583 | 61.31% | 79.5% | 97.7% |
| snare | ReaBeat | 5267 | 2268/3384 | 41.54% | 12.4% | 61.5% | 3482/2170 | 63.78% | 27.4% | 87.1% |

The [constructed snare ranking](rapid_round.md) did not transfer.
ReaBeat had the highest pooled F1 here while missing more quiet hits.
MK had the highest pooled quiet and simultaneous recall. BakTune had
the highest hat F1 at ±20 ms. On kick at ±20 ms BakTune found 213 more
matches than ReaBeat and emitted 2,117 more unmatched markers. Future
tests should isolate kick spill and evaluate snare timing across mic
positions. Neither this mono score nor the earlier linked score at a
different rate establishes an end-to-end product ranking.

합성 일정에서 얻은 스네어 순위는 실제 연주에서 유지되지 않았다.
ReaBeat는 전체 F1이 가장 높았지만 약한 타격을 더 많이 놓쳤다.
MK는 약음과 동시 타격의 전체 재현율이 가장 높았다. 박튠은 하이햇
±20 ms F1이 가장 높았다. 킥 ±20 ms에서 박튠은 ReaBeat보다 213개를
더 맞혔지만 대응되지 않은 마커도 2,117개 더 냈다. 후속 시험에서는
킥 블리드와 마이크 위치별 스네어 시각 차이를 분리할 필요가 있다.
이 비교나 다른 표본율의 기존 마이크 통합 점수로 제품 순위를 정할 수 없다.

## Replay / 재현

```sh
for role in kick snare hat; do
  PYTHONPATH=scripts python research/recorded_compare.py "$ENST" --role "$role" \
    --reabeat "$REABEAT_LUA" --mkslicer "$MKSLICER_LUA" --workers 2
done
```

Output columns / 출력 열: group (0 pooled, 1–3 drummer), core, ms,
labels, TP, FP, quiet labels, quiet TP, simultaneous labels,
simultaneous TP, F1 (%). SHA-256 prefixes of resampled PCM by drummer
/ 연주자별 변환 PCM 해시 앞자리

| Role | 1 | 2 | 3 |
|---|---|---|---|
| kick | 942478f53229 | b9fcae2c2e20 | a8de2d2cced8 |
| snare | 7afb5918435a | 9366132df290 | 48f21d054bd3 |
| hat | 7d6fc94bc79b | 0086d5a5aeb6 | 1587ba597244 |
