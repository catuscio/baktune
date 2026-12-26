# Interpolating two beat peaks / 두 모델의 박 위치 보간

2026-12-26 · Local research on `582caa6`. Reuse the [same eight groups](beat_round.md)
and [paired logits](beat_ensemble.md), unaugmented first view. 738 excerpts
include multiple cuts from the same recordings. No new inference, training,
downloads or product changes.

동일한 여덟 표본군의 기존 두 모델 출력을 사용했다. 738개 구간에는
같은 녹음의 다른 부분도 포함된다. 첫 번째 비증강 출력만 사용했다.
추가 추론이나 학습, 다운로드, 제품 변경은 없다.

Both Small and Full must have one positive seven-frame local maximum
within one frame of the accepted beat. Fit the vertex of each three-point
parabola. Weight by the prior (0.6/0.4), sigmoid of peak height and
curvature capped at four. Bound the weighted position to ±10 ms, reject
out-of-range markers and keep downbeats on the corresponding beats.
Recompute `steady_tempo` with the new times. 20,936 of 24,363 beats
moved. No markers were added or removed.

기존 박에서 한 프레임 이내에 두 모델 각각 7프레임 기준 양수 극댓값이
하나씩 있어야 한다. 세 점 포물선의 꼭짓점을 모델별로 구해 기존 비중
0.6/0.4, 봉우리 높이의 시그모이드, 최대 4로 제한한 곡률을 곱해 가중한다.
최대 ±10ms만 이동하고 범위를 벗어나면 원래 위치를 쓴다. 첫 박도 대응하는
박과 함께 이동하고 안정 템포를 다시 계산한다. 24,363개 중 20,936개가
이동했으며 마커의 추가·삭제는 없다.

## Frozen comparison / 사전 고정 비교

Baseline → interpolation. Pool chronological one-to-one matches within
each group, inclusive tolerances in ms. F1 in percent. Primary measure
is pooled beat F1 at ±20 ms. Require no group loss at ±70 ms for beats
or downbeats and ±3% for tempo. Count missing tempos as misses.
Freesound loops have tempo labels only.

기존 → 보간 순서다. 허용치 경계를 포함해 시간순으로 일대일 대응한
합산 F1(%)을 쓴다. 주 지표는 전체 ±20ms 박 F1이다. 표본군별 ±70ms 박과
첫 박 F1 및 ±3% 템포 적중 수가 줄지 않아야 한다. 템포 미상도 오답이다.
루프는 템포만 채점한다.

| Group / 구간 | n | Beat 20 / 박 | Beat 70 | Downbeat 20 / 첫 박 | Downbeat 70 | BPM ±0.2% | BPM ±3% |
|---|---:|---|---|---|---|---|---|
| GuitarSet | 360 | 54.941→54.252 | 83.067→83.141 | 44.796→43.939 | 64.951→65.017 | 218→227 | 278→277 |
| GMD 16 s | 108 | 69.405→65.489 | 97.144→97.144 | 68.866→64.931 | 95.139→95.139 | 80→83 | 106→105 |
| BRID | 93 | 81.199→86.770 | 93.462→93.462 | 48.658→51.214 | 54.026→54.026 | 38→36 | 83→83 |
| Candombe | 35 | 78.220→83.729 | 99.915→99.915 | 78.840→85.666 | 99.659→99.659 | 18→18 | 35→35 |
| Freesound | 40 | — | — | — | — | 25→26 | 28→28 |
| BRID + Candombe intro | 58 | 59.966→61.321 | 85.827→85.827 | 49.374→51.521 | 72.987→72.987 | 11→14 | 45→45 |
| GMD tail | 30 | 73.035→68.773 | 94.342→94.342 | 66.472→59.475 | 88.047→88.047 | 17→19 | 29→29 |
| GMD 60 s | 14 | 74.834→71.846 | 99.668→99.668 | 76.741→70.959 | 99.343→99.343 | 14→14 | 14→14 |
| Total / 전체 | 738 | 63.465→63.153 | 88.849→88.889 | 53.266→52.652 | 71.850→71.882 | 421→437 | 618→616 |

## Boundary sensitivity / 경계 민감도

Afterward, excluding the 20 ms boundary (19.99999 ms) removed 1,437
baseline and 104 trial matches. Pooled beat F1 then changed from 57.058%
to 62.689%. The 50 Hz model step itself is 20 ms. On GMD 16 s the
baseline loses 458 matches at this boundary. Median absolute error among
±70 ms beat matches fell from 13.927 to 12.994 ms and decreased in all
seven labeled groups. These diagnostics depend on reference grids and
matching tolerance. They cannot overturn the frozen loss or two lost
tempo hits. Keep this method experimental.

사후 검사에서 20ms 경계만 제외하니 기존 1,437개, 보간 후 104개가
대응에서 빠졌다. 이때 전체 박 F1은 57.058%에서 62.689%로 바뀐다.
모델의 50Hz 출력 간격 자체가 20ms다. GMD 16초 표본군만 해도 기존
대응 458개가 이 경계에 있다. ±70ms로 대응된 박의 절대 오차 중앙값은
13.927ms에서 12.994ms로 줄었고 주석이 있는 일곱 표본군 모두 낮아졌다.
정답 격자와 허용치에 민감한 결과다. 사전 고정 지표가 하락하고 템포
적중 두 건도 잃어 연구 단계에 남긴다.

## Replay / 재현

Supply prefixes before `small.json` and `full.json` in each group.
각 파일명에서 두 모델에 공통인 접두어를 표본군별로 전달한다.

```sh
PYTHONPATH=scripts .venv/bin/python -B research/beat_adaptive.py \
  --group guitar "$g0" "$g1" "$g2" "$g3" "$g4" "$g5" \
  --group GMD "$short" "$first" "$next" "$long16" \
  --group BRID "$brid" --group Candombe "$early" "$late" \
  --group Freesound "$loops" --group Intro "$intro" \
  --group Tail "$tail" --group Long "$long60"
```
