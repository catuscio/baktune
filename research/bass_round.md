# Bass onset placement / 베이스 시작 위치

2026-12-26 · Source experiment against `c8f7e17`. No weights shipped.
No production markers or approvals changed. Earlier detector work used these
corpora, so the held-out groups are independent of this fit only.
로컬 소스 실험이며 제품 마커와 승인, 모델 배포에 변동이 없다. 기존 검출기
연구에 쓰인 자료라 이번 학습에서만 평가 그룹을 제외했다.

## Fixed comparison / 사전 비교 조건

Use [FiloBass splits](bass_change.py) and [Fashionbass](bass_attack.md).
Pool 34 finger-bass stems and 300 RR1 scheduled sample phrases for training.
Test the last 14 stems and 600 RR2+3 phrases separately. At 100 BPM, no
guide, use the normal finger markers. Match chronologically one-to-one.
For each ±20 ms match fit a ridge timing residual (penalty 100, cap ±4 ms)
and a separate logistic classifier of the original match within ±5 ms
(penalty 1). Inputs are standardized score and square, editability, two
log gaps, and eight 5 ms bins of centered log energy around the marker in
both audio and first differences. Retain the last marker, the first 5 ms
and both sides of gaps ≤9 ms. These guards were added when ordering checks
failed, before scoring. Two gaps of 88 samples at 44.1 kHz crossed streaming
boundaries. Keep both markers as distinct attacks cannot be excluded.

FiloBass 34곡과 Fashionbass RR1 샘플 300구절을 합쳐 학습하고 마지막 14곡과
RR2+3 600구절을 따로 평가했다. 100 BPM, 기준 악기 없이 핑거 마커를 시간순
일대일 대응했다. ±20 ms 대응에서 위치 잔차를 릿지 회귀로 추정해 ±4 ms로
제한했다. 원래 대응이 ±5 ms 안인지 별도 로지스틱 회귀로 평가했다. 기존 점수,
제곱값, 편집 가능 여부, 이웃 간격과 원음 및 1차 차분의 5 ms 로그 에너지
8구간씩을 사용했다. 순서 검사 실패 후 채점 전에 마지막 점, 첫 5 ms와 간격
9 ms 이하 양쪽을 고정했다. 블록 경계에서 88샘플 차이인 두 쌍은 실제 별개
타격일 수 있어 유지했다.

Require higher ±5 ms F1 on both sets without lowering ±20 ms F1, plus lower
conditional Brier and ten-bin ECE against each corpus's constant development
rate. Re-match for each F1. Calibration uses the same original ±20 ms pairs.
두 자료 모두 ±5 ms F1 상승과 ±20 ms F1 유지 이상, 자료별 개발 정답률 상수
대비 조건부 브라이어 손실과 10구간 ECE 감소가 채택 조건이다. F1은 각각
다시 대응하고 확률 평가는 원래 ±20 ms 대응을 유지했다.

| Test / 평가 | F1 ±5 ms | F1 ±20 ms | Brier | ECE |
|---|---:|---:|---:|---:|
| FiloBass (16,104 markers) | 37.127→40.768% | 77.513→79.699% | .25059→.24288 | .03260→.04146 |
| Fashionbass (7,184 markers) | 73.484→79.116% | 89.850→89.836% | .14925→.08473 | .01684→.06938 |

FiloBass gained 573 tight matches across all 14 tracks. Fashionbass gained
405 (250 phrases improved, 91 worsened), but lost one wider match. Both
ECE checks failed. A post-hoc separate fit per corpus reached 41.435% and
84.594% at ±5 ms but still failed ECE and lost two wide Fashionbass matches.
No promotion. No opt-in pack, timing plan or listening quality claims.
FiloBass 14곡 모두 개선되어 573개, Fashionbass는 405개(250구절 개선,
91구절 하락) 늘었지만 후자에서 넓은 허용 범위 대응 하나를 잃었다. 양쪽
ECE가 나빠져 적용을 보류했다. 사후 자료별 학습도 ±5 ms에서 41.435%,
84.594%에 도달했으나 ECE 기준을 통과하지 못했고 Fashionbass ±20 ms
대응 두 개를 잃었다. 선택 팩, 이동 계획 및 청취 품질은 평가하지 않았다.

## Independent location test / 점수와 독립적인 위치 실험

A second pass removed confidence, its square and editability. It used only
the gap and waveform features, holding either gap under 128 ms. On each
development set reserve rows 0, 5, 10, … in cache filename and phrase order.
Among 2 and 4 ms limits, require no drop at ±20 ms on either development
subset, maximize mean ±5 ms F1 gain across subsets, prefer the smaller
limit on ties. Both passed. The respective means were +3.227 and +4.876
percentage points, so refit all development rows with a 4 ms limit.
The earlier two evaluation sets are now repeat checks. IDMT is external to
this fit. It uses all 17 takes with the same finger preset, including other
styles. See [annotation alignment caveats](bass_attack.md).

두 번째 실험은 신뢰도, 제곱값, 편집 가능 여부를 제외했다. 이웃 간격과
파형만 사용하고 한쪽 간격이라도 128 ms 미만이면 유지했다. 개발 자료별로
캐시 파일명과 구절 순서에서 0, 5, 10…번째를 검증용으로 남겼다. 2 ms와
4 ms 모두 양쪽 검증 자료의 ±20 ms F1을 유지했다. ±5 ms F1 평균 상승폭이
각각 3.227%p와 4.876%p라서 4 ms로 결정하고 개발 자료 전체로 다시 학습했다.
앞선 두 평가는 재검사이며 외부 자료 IDMT는 학습에 쓰지 않았다. 다른 주법도
포함한 17개 파일 전체에 핑거 설정을 적용했다. 주석 시점의 한계도 고려한다.

| Test / 평가 | F1 ±5 ms | F1 ±20 ms | Δ matches at ±5 / ±20 ms |
|---|---:|---:|---:|
| FiloBass 14 | 37.127→40.151% | 77.513→79.127% | +476 / +254 |
| Fashionbass RR2+3 | 73.484→79.143% | 89.850→89.822% | +407 / −2 |
| IDMT 17 | 20.215→19.292% | 64.751→64.546% | −9 / −2 |

Rejected on external transfer and lost wide matches. No retuning on IDMT.
외부 자료 성능과 넓은 범위 대응이 모두 하락해 보류했다. IDMT로 재조정하지 않았다.

## Reproduce / 재현

Use local inputs as in [the prior audit](confidence_dec26.md), plus
`bass-attack/fashion.zip`. Use the IDMT directory containing `bass.zip`. Keep derived arrays private.
기존 로컬 자료와 위 압축 파일을 사용한다. IDMT 경로는 `bass.zip`이 있는 폴더다. 중간 배열은 비공개로 유지한다.

```sh
export PYTHONPATH=scripts:"$CACHE_ROOT/p13/deps"
.venv/bin/python -B research/bass_round.py "$EMPTY_PRIVATE_DIR" --extract "$CACHE_ROOT"
.venv/bin/python -B research/bass_round.py "$EMPTY_PRIVATE_DIR" --idmt "$IDMT_DIR"
```
