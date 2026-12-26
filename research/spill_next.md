# Delayed mixtures and low drums · 다중 블리드와 저역 드럼

2026-12-20 · Isolated source experiment / 소스 단독 실험

The first tables below describe earlier isolated builds. The subsequent
[external comparison](kit_external.md) adds a recurring tom spill check
and limits ordinary tom RMS refinement to strong peaks within 6 dB of
the analyzed block maximum. Timing may depend on the block's loudest
accent. Larger disagreements retain the prior spectral confirmation rule.

아래 첫 표들은 이전 단독 실험 결과다. [후속 외부 비교](kit_external.md)에서는
탐의 반복 유입 판별을 추가하고 일반적인 RMS 보정은 분석 블록의 최대치에서
6dB 이내의 강한 타격에 한정했다. 같은 블록에서 가장 큰 타격에 따라 시점이
달라질 수 있다. 큰 불일치에는 기존 스펙트럼 확인 규칙을 유지했다.

### Subsequent synthetic run / 후속 합성 시험

A → B uses the builds in the external comparison. The same synthetic
seeds are reused. All six-mic primary hits were retained at 5.01 ms.
외부 비교의 A와 B로 같은 시드를 재실행했다. 6마이크 시험에서 주 타격은
5.01ms 기준으로 모두 유지했다.

| Test split / 시험 분할 | A → B |
| --- | --- |
| Standard ±5 ms F1 / 표준 | .7680 → .8214 (720/313/0) |
| Soft ±5 ms F1 / 약한 타격 | .8712 → .9001 (766/126/44) |
| Soft secondaries / 보조 타격 | 364 → 376 of 420 |
| Standard / soft eligible absent / 미연주 편집 가능 | 4/1 → 0/0 |
| Standard / soft eligible TP / 편집 가능 정답 | 687/479 → 688/475 |
| Ensemble present / 연주 | 3395 → 3395 of 3456 |
| Ensemble absent / 미연주 | 82 → 54 of 1152 |
| Two-mic detected mixed / 2마이크 혼합 | 2850 → 2848 of 2880 |
| Tom ±2 ms F1 / 탐 | .4789 → .7223 |
| Tom ±5 ms F1 / 탐 | .9187 → .9187 |

### Earlier protocol / 이전 실험 절차

Start both builds from `git archive e955d16 scripts assets/player`. In the
candidate replace only the following files under `scripts/core/`. SHA-256
prefixes pin the exact candidate. Use Python 3.12, NumPy 2.5.5 and SciPy 1.18.1
with a temporary home and no model packs.

두 빌드 모두 위 커밋에서 추출하고 후보만 아래 세 파일을 바꾼다. 모델 팩이
없는 임시 홈에서 실행한다. 다른 작업 중인 엔진 변경은 포함하지 않았다.

| File / 파일 | SHA-256 |
| --- | --- |
| drum_edge.py | af968a1a7747 |
| fusion.py | e0589f461cd4 |
| spill.py | eae0a6551e4b |

A common window compares derivative peaks on different close mics.
Fit up to three short, delayed paths. Check remaining edge and body energy
against the receiving mic's accents before labeling a copy. An unfamiliar
low-drum tone near another drum can remain audible for review while losing
edit eligibility. For isolated toms, refine timing from the initial RMS rise
and keep competing contacts separate.

같은 시간 구간의 근접 마이크에서 변화량 피크를 비교하고 최대 세 경로의
지연 신호를 추정한다. 남은 어택과 몸통 에너지를 해당 마이크의 강한 타격과
대조한다. 다른 북과 겹친 낯선 저역 음색은 검토용으로 남기고 자동 편집을
보류할 수 있다. 탐은 첫 RMS 상승을 기준으로 시점을 조정하되 인접한 별개
타격은 합치지 않는다.

## Reproduce / 재현

Follow [kit protocol](kit_transfer.md) and [low drums](low_drum_transfer.md)
for the stimulus and scoring rules. Set `build` to each extracted root.
두 빌드를 각각 지정하여 아래 명령을 실행한다.

```sh
export PYTHONPATH="$build/scripts:$PWD/research"
for split in dev test; do
  python research/kit_transfer.py --split "$split"
  python research/kit_transfer.py --split "$split" --soft
  python research/spill_next.py --split "$split"
  python research/spill_ensemble.py --split "$split"
  python research/spill_stress.py --split "$split"
  python research/low_drum_transfer.py --split "$split"
done
```

Input digests agreed on both splits for all four kit and spill conditions
with the prefixes in the kit protocol. Seeds have been examined during
development, including test seeds used for intermediate comparisons.
These are synthetic regression checks. Real session accuracy, musical
preference and performance against competing products remain unmeasured.

키트·블리드 네 조건에서 두 분할의 입력 해시가 빌드 간 일치했다. 중간
비교에도 시험 시드를 사용한 합성 회귀 검사다. 실제 세션 정확도와 청취
선호, 다른 제품 대비 성능은 측정하지 않았다.

## Six mics / 6마이크

Pooled correct voice within ±5 ms. Cells show baseline → candidate.
Eligibility uses the CSV editable field before planning. Count at most
one correct eligible marker per voice-slot. Absent counts eligible
markers for a voice that did not play.

±5ms 이내 악기별 합산 결과다. 화살표는 기준 → 후보를 뜻한다. 계획 전
CSV 편집 가능 표시를 집계했다. 정답은 슬롯당 해당 악기에서 하나만
인정하고 연주하지 않은 악기의 편집 가능 마커를 별도로 집계했다.

| Split / 조건 | TP / FP / FN | F1 | Correct eligible / 편집 가능 정답 | Absent eligible / 미연주 편집 가능 |
| --- | --- | --- | --- | --- |
| Dev standard | 720/442/0 → 720/329/0 | .7651 → .8140 | 686 → 685 | 26 → 2 |
| Dev soft | 781/184/29 → 789/130/21 | .8800 → .9127 | 467 → 464 | 2 → 0 |
| Test standard | 720/435/0 → 720/314/0 | .7680 → .8210 | 687 → 687 | 4 → 0 |
| Test soft | 754/167/56 → 769/139/41 | .8712 → .8952 | 479 → 475 | 1 → 0 |

Test standard still has one duplicate eligible marker. Soft eligible
out-of-window markers fell from two to one. With the separate strict
5.01 ms rule, soft secondaries improved from 364 to 379 of 420 and
primary hits stayed at 390/390. Soft kick misses rose from 13 to 15.

시험 표준 조건에서 편집 가능 중복 한 건이 남았고 약한 조건에서 허용 시각을
벗어난 편집 가능 마커는 두 건에서 한 건이 됐다. 별도 5.01ms 미만 기준으로
보조 타격은 420개 중 364→379개, 주 타격은 390개 전부를 유지했다.
약한 조건의 킥 누락은 13→15개로 늘었다.

## Transfer / 추가 검사

| Probe / 지표 | Dev | Test |
| --- | --- | --- |
| Ensemble present / 연주 시 정상 마커 (3456) | 3400 → 3411 | 3395 → 3401 |
| Ensemble absent / 미연주 시 정상 마커 (1152) | 57 → 31 | 82 → 42 |
| Lead and witness paired / 두 마이크 통합 (4608) | 4608 → 4602 | 4608 → 4608 |
| Two-mic detected mixed / 2마이크 혼합 검출 (2880) | 2856 → 2864 | 2850 → 2858 |
| Tom ±2 ms F1 / 탐 | .4839 → .7890 | .4789 → .7952 |
| Tom ±5 ms F1 / 탐 | .9031 → .9031 | .9187 → .9187 |

Both builds retained 2880/2880 detected isolated probes and 0/288
null markers in each split. Both ensemble arms had zero post-fusion
eligible target markers. All six lost dev pairs involved a snare and
a jittered tom. Detection does not establish independent source identity.

양쪽 분할 모두 단독 검출은 2880/2880개, 무연주 대조는 0/288개였다.
앙상블 시험의 대상 마커는 통합 후 두 빌드 모두 편집 가능 수가 0이다.
개발 분할의 통합 누락 여섯 건은 모두 스네어와 시간차가 있는 탐이 겹친
경우였다. 마커 검출만으로 실제 음원을 구별했는지 확정할 수 없다.

## Cost / 처리 비용

```sh
python research/drum_cost.py "$base/scripts" "$candidate/scripts" --minutes 15 --channels 12
```

One paired local run with synthetic PCM24. Cold wall time rose from 10.09
to 11.05 s (+9.5%). Cached calls took 109 and 110 ms. Cold and warm output
digests matched within each build. This single run includes system load.

합성 PCM24로 15분 12채널을 한 번씩 측정했다. 첫 실행은 10.09→11.05초
(+9.5%), 캐시 재사용 시 109→110ms였다. 각 빌드에서 첫 실행과 캐시 실행
출력 해시가 일치했다. 실행 시점의 시스템 부하도 반영된 값이다.

## Combined engine speed / 통합 엔진 속도

A separate comparison froze a combined `dual-flux-5` development build
(A, flux `3e5315a7`, envelope `b105c905`, fusion `e0589f46`, spill
`eae0a655`). B replaced only fusion (`40509cb3`) and spill (`8df1ee72`).
B defers band ratios and lag statistics until needed. It reuses anchor
contacts and their reversed FFTs within one cluster, storing at most
four candidate leader kernels plus the current comparison kernel.
A different FFT length replaces a kernel. No recording-wide cache is added.

별도 비교에서는 통합 개발 빌드 A에서 두 모듈만 바꿔 B를 만들었다.
필요한 경우에만 대역 비율과 지연 통계를 계산한다. 같은 타격 묶음에서
기준 마이크의 접촉음과 역순 FFT를 재사용한다. 후보 네 개와 현재 비교
대상의 변환만 유지하며 녹음 전체를 캐시하지 않는다.

```sh
python research/drum_cost.py "$A/scripts" "$B/scripts" "$B/scripts" "$A/scripts" --minutes 5 --channels 12
python research/drum_cost.py "$A/scripts" "$B/scripts" --minutes 15 --channels 12
```

| Duration / 길이 | Cold A (s) | Cold B (s) | Cached A → B (ms, mean) | Cold peak RSS A → B (MiB, maximum) |
| --- | --- | --- | --- | --- |
| 5 min | 3.944, 4.033 | 3.603, 3.563 | 44.6 → 43.8 | 193.9 → 200.9 |
| 15 min | 10.342 | 9.512 | 112.3 → 112.4 | 220.3 → 225.9 |

Cold wall time fell 10.2% and 8.0% respectively. Small samples include
machine load. The 15-minute pair measured higher peak resident memory for B.
This comparison cannot isolate the total cost versus the release.

첫 실행 시간은 각각 10.2%, 8.0% 감소했다. 소수 실행값이며 기기 부하가
포함됐다. 15분 비교에서는 B의 최대 상주 메모리가 증가했다. 이 실험은
배포본과의 전체 성능 차이를 측정하지 않는다.

For every timed run the complete cold and cached files matched. Across
builds the complete cold and regridded files matched too. SHA-256 over
the four concatenated binary SHA-256 digests in order (`hits.csv`,
`summary.json`, regridded `hits.csv`, regridded `summary.json`) gave the
same fingerprints for A and B.

모든 실행에서 최초와 캐시 출력이 일치했으며 그리드 재설정까지 포함한 전체
출력도 두 빌드에서 일치했다. 위 순서대로 SHA-256 바이너리 네 개를 이어
붙여 다시 SHA-256을 계산한 결과다.

- 5 min · `287fbc506c26a29eb3036c95efe99381327ce584f9b0648b68cc7368138de838`
- 15 min · `10ef4a83a7858bd4e54a4ee4b054cc537675d72b74c8b3a319a9ccaf8cfb7101`

An additional local check compared all ordered fused records across both
splits of the four kit and spill conditions. All eight streams matched.
The six-mic CSV and JSON files also matched byte for byte after repeating
with identical input paths. The summary stores source paths, so independently
named temporary folders give different JSON bytes. A separate comparison
of 112 strided float32/64 cases, including changes of FFT length between
calls, reproduced every correlation byte.

추가로 네 조건과 두 분할의 통합 타격 기록을 순서대로 비교해 여덟 경우
모두 일치했다. 요약에는 소스 경로가 들어가 임시 폴더가 다르면 JSON도
달라진다. 입력 경로를 동일하게 두고 재실행한 6마이크 CSV와 JSON은
바이트 단위로 일치했다. FFT 길이가 달라지는 경우를 포함한 비연속 배열
112쌍의 상호상관 결과도 일치했다.
