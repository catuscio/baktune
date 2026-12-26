# Unlabelled role screen / 정답을 사용하지 않는 악기별 선별

2026-12-26 · Local noncommercial research, DSP baseline `c8f7e17`.
[Identical ENST mono inputs, labels, caveats and credits](recorded_compare.md).
The [collector](role_profile.py) supplies log band powers only for selection.
Neither annotation, detector confidence, learned weights nor other takes
enter the rule. The role and parameters were fixed before the trial.
This dataset has previously been used in development. No model or new
decision rule was shipped.

앞선 ENST 단일 마이크 비교와 같은 입력과 정답을 사용한 로컬 비영리
연구다. 선별에는 해당 녹음의 역할과 대역별 로그 파워만 사용했다.
주석, 검출 신뢰도, 학습 가중치, 다른 녹음은 판정에 쓰지 않았다.
기존 개발 자료로, 판정 규칙을 시험 전에 고정하고 제품에는 반영하지 않았다.

## Method / 방법

For each take and mic, take the stronger of two successive post-onset
256-sample windows in each band. Compute the median relative dB across
role bands (kick bins 0–1, snare 2–7, hat 64–128, 22.05 kHz). Seed two
medians with the quartiles. Keep all markers below 12 observations, with
a cluster below three, or with centers less than 10 dB apart. Otherwise
**split** retains only the stronger cluster. **Guard** also keeps markers
within 6 dB or above the upper quartile's median role-to-other contrast
or rising at least 10 dB vs the prior window.

각 대역에서 시작 직후 256샘플 창 두 개 중 큰 파워를 사용하고 역할별
상대 dB의 중앙값을 구한다. 두 군집을 사분위수로 초기화한다. 마커
12개 미만, 군집 3개 미만 또는 중심 간격 10 dB 미만이면 모두 유지한다.
그 외 split은 큰 군집 중심 쪽만 남긴다. guard는 다른 대역 대비
역할 대역의 상대 레벨이 강한 마커 상위 25%의 중앙값보다 6 dB 넘게
낮지 않거나 직전 창 대비 10 dB 이상 상승한 마커도 보존한다.

## Results / 결과

Q and S are quiet and simultaneous recall in percent, respectively.
Q와 S는 각각 약음과 동시 타격의 재현율(%)이다.

| Role | Arm | F1 5 | Q 5 | S 5 | TP/FP 20 | F1 20 | Q 20 | S 20 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| All | base | 42.83 | 37.67 | 69.25 | 12946/12683 | 64.69 | 77.70 | 94.47 |
| All | split | 53.36 | 31.22 | 65.69 | 11305/4243 | 75.50 | 54.54 | 87.06 |
| All | guard | 46.52 | 37.31 | 68.63 | 12763/9435 | 69.75 | 75.39 | 93.39 |
| Kick | base | 63.92 | 73.10 | 83.99 | 4119/2389 | 76.83 | 94.92 | 99.04 |
| Kick | split | 75.17 | 69.52 | 83.30 | 4066/732 | 90.24 | 90.22 | 98.08 |
| Kick | guard | 69.88 | 73.10 | 83.99 | 4119/1475 | 83.99 | 94.92 | 99.04 |
| Snare | base | 35.58 | 19.70 | 66.93 | 4419/5377 | 58.67 | 58.42 | 93.62 |
| Snare | split | 45.90 | 12.18 | 62.07 | 3498/1684 | 66.95 | 26.32 | 81.53 |
| Snare | guard | 39.01 | 18.72 | 66.65 | 4297/4069 | 63.04 | 52.48 | 92.49 |
| Hat | base | 34.62 | 26.55 | 55.91 | 4408/4917 | 61.90 | 83.62 | 90.46 |
| Hat | split | 42.06 | 18.81 | 50.48 | 3741/1827 | 71.36 | 54.24 | 80.31 |
| Hat | guard | 36.88 | 26.55 | 54.35 | 4347/3891 | 66.09 | 83.21 | 88.30 |

Hard splitting missed 841 previously matched quiet hits at ±20 ms.
Guard still lost 84 (79 snare, 5 hat). The kick arm alone removed
142, 383 and 389 markers by drummer in 21, 36 and 33 takes. None were
within 20 ms of a kick label. Twelve were within 50 ms. The result
cannot establish that all removed sounds were spill.

±20 ms에서 split은 기존 약음 841개를, guard는 84개(스네어 79개,
하이햇 5개)를 잃었다. 킥 guard가 제거한 타격은 연주자별로 21, 36,
33개 녹음에서 142, 383, 389개였다. 킥 정답 20 ms 이내에 들어가는
것은 없었고 50 ms 이내에 12개가 있었다. 모두 블리드라는 뜻은 아니다.

## Native kick transfer / 원래 표본율의 킥 비교

After inspecting the above, test the same kick guard on native mono
44.1 kHz PCM16. Double each FFT window to 512 samples and retain bins
0–128 for identical time and frequency coverage. Keep the same
thresholds. Compare ENST kick tracks with all 23 [MDB drum stems](kit_external.md)
using KD as the only kick class, without deduplicating neighboring
labels. Analyze stems as kick to stress the screen. These contain a
full kit. Native and resampled ENST reuse the same performances.

위 결과를 확인한 뒤 원래 44.1 kHz 모노 파일로 같은 킥 규칙을 평가했다.
시간과 주파수 범위를 유지하도록 창을 512샘플로 늘리고 0~128번 빈을
사용했다. 임계값은 유지했다. ENST 킥과 달리 MDB 23개는 드럼 전체가
들어 있는 스템이다. 이들을 킥으로 지정한 스트레스 시험이며 KD 주석만
사용하고 인접한 정답도 모두 유지했다. ENST는 위와 같은 연주다.

The exploratory protected arm additionally keeps every editable event.
Q and S now give **matched counts** and denominators. 추가 실험인
protected는 편집 가능 마커를 무조건 보존한다. 아래 Q와 S는 **정검출
수와 해당 정답 수**이다.

| Set | Arm | F1 5 | Q 5 | S 5 | TP/FP 20 | F1 20 | Q 20 | S 20 | Editable TP/FP 20 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ENST | base | 64.06 | 777/1063 | 2185/2599 | 4119/2376 | 76.93 | 1009/1063 | 2574/2599 | 3374/79 |
| ENST | guard | 69.98 | 777/1063 | 2185/2599 | 4119/1470 | 84.04 | 1009/1063 | 2574/2599 | 3374/79 |
| ENST | protected | 69.98 | 777/1063 | 2185/2599 | 4119/1470 | 84.04 | 1009/1063 | 2574/2599 | 3374/79 |
| MDB | base | 25.11 | 82/388 | 396/721 | 1432/3417 | 44.83 | 333/388 | 696/721 | 780/1196 |
| MDB | guard | 30.97 | 78/388 | 395/721 | 1427/2187 | 55.39 | 328/388 | 693/721 | 778/1029 |
| MDB | protected | 30.03 | 79/388 | 395/721 | 1429/2354 | 53.70 | 330/388 | 694/721 | 780/1196 |

Keep both variants experimental. MDB lost five quiet matches at
±20 ms with the unchanged guard. Protecting editables still lost three.
두 방법 모두 연구용으로 남긴다. MDB에서 기존 규칙은 ±20 ms 약음 5개,
편집 가능 마커를 보호한 규칙도 3개를 놓쳤다.

```sh
PYTHONPATH=scripts python research/role_blind.py "$ENST"
PYTHONPATH=scripts python research/role_blind.py "$ENST" --native-mdb "$MDB"
```
