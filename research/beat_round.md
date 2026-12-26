# Optional beat decoder / 선택형 박자 디코더

2026-12-26 · Local Apple silicon development comparison with `c8f7e17`.
[Data and reference methods](beat_ensemble.md). We replayed paired
Small and Full logits on the same inputs, without new inference or
downloads. The opt-in policy and the built-in DSP are unchanged.

기존 Small·Full 출력을 같은 조건에서 재생했다. 추가 추론과 다운로드는
없었다. 선택 활성화 정책과 기본 DSP는 그대로 유지했다.

## Frozen comparison / 사전 고정 비교

Replace per-peak Python means with exact consecutive-run midpoints
and compute the pulse phase through real sine and cosine sums.
Require all beat and downbeat timestamps to match exactly and lower
median paired decoding time. Warm both methods once per group and
alternate order by excerpt. Measure only decoding. Neural inference,
feature extraction, process startup and I/O are excluded.

연속된 극댓값의 양 끝으로 중앙 위치를 구하고 주기는 실수 사인·코사인
합으로 계산한다. 모든 박과 첫 박의 시각이 같고 디코딩 시간 중앙값이
줄어야 채택한다. 표본군별로 두 방식을 한 번 예열하고 구간마다 순서를
바꿨다. 신경망 추론, 특징 추출, 프로세스 시작과 입출력 시간은 제외했다.

| Collection / 표본 | n | Before ms / 이전 | After ms / 이후 |
|---|---:|---:|---:|
| GuitarSet | 360 | 0.8291 | 0.4490 |
| GMD 16 s | 108 | 0.6973 | 0.3839 |
| BRID | 93 | 0.7245 | 0.3982 |
| Candombe | 35 | 0.7448 | 0.4232 |
| Freesound | 40 | 0.7711 | 0.4407 |
| BRID + Candombe intro | 58 | 0.5014 | 0.2949 |
| GMD tail | 30 | 0.5734 | 0.3307 |
| GMD 60 s | 14 | 2.0658 | 0.9435 |

Exact equality for 738 excerpts, including repeated recordings at
different lengths. A second run also reduced every median. On 512
random integer-logit pairs (seed 1631, lengths 51–1024, scores −9 to
9), peak and paired marker outputs also agreed. Wall times vary under
concurrent load. The savings per clip are small against model runtime.

길이를 달리한 같은 녹음을 포함해 738개 구간에서 결과가 모두 같았다.
두 번째 실행에서도 모든 중앙값이 감소했다. 난수 출력 512쌍에서도
극댓값과 표식이 일치했다. 동시 작업에 따라 시간은 달라지며, 모델
실행 시간에 비해 구간별 절약 시간은 작다.

## Downbeat trials / 첫 박 실험

A. Recover an accent midway between strong downbeats six, eight or
twelve ticks apart. Require logit above −1 and retain the model support
gate. Require better pooled ±70 ms F1 and no group loss at ±70 or
±20 ms. B. After inspecting A, also require a third strong accent in
phase and no competing mark in the gap. This second trial is exploratory.

A는 6·8·12박 떨어진 강한 첫 박 사이에서 로짓이 −1을 넘고 모델이
뒷받침한 중간 악센트를 복구한다. 합산 ±70ms F1 개선과 모든 표본군의
±70·20ms F1 유지를 요구했다. A를 확인한 뒤 B에서는 같은 주기의 강한
악센트가 하나 더 있고 사이에 다른 표시가 없을 때만 복구했다.

| Group / 표본 | ±70 ms F1 % baseline / A / B | ±20 ms F1 % baseline / A / B |
|---|---|---|
| GuitarSet | 64.951 / 64.049 / 65.007 | 44.796 / 44.160 / 44.833 |
| GMD 16 s | 95.139 / 94.118 / 95.139 | 68.866 / 68.075 / 68.866 |
| BRID | 54.026 / 55.129 / 54.026 | 48.658 / 49.557 / 48.658 |
| GMD tail | 88.047 / 87.283 / 88.047 | 66.472 / 65.896 / 66.472 |

Other annotated groups were unchanged. Freesound has no downbeat
reference here. A failed the guard. B affected only four GuitarSet clips
on previously inspected material. Both remain research only.

나머지 주석 표본군에는 변화가 없었다. Freesound는 첫 박 정답이 없다.
A는 회귀가 있었고 B는 이미 확인한 기타 자료 네 건만 바꿨다. 둘 다
제품에 적용하지 않았다.

## Replay / 재현

Use the paired logits collected in [the earlier study](beat_ensemble.md)
with filenames ending in `small.json` and `full.json`. Pass one or more
shared prefixes per group. The first, unaugmented view is used.
기존 실험의 두 파일명에서 공통 접두어를 표본군별로 전달한다.
증강하지 않은 첫 번째 출력만 쓴다.

```sh
dir=$(mktemp -d)
git show c8f7e17:scripts/models/beat_this.py > "$dir/beat_baseline.py"
PYTHONPATH="scripts:$dir" .venv/bin/python -B research/beat_round.py "$prefix"
```
