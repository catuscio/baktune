# Reliability before planning / 이동 계획 전 신뢰도

2026-12-26 · `582caa6` · Local research only. The [prior comparison](confidence_rework.md)
estimated reliability over all normal markers. Here the evaluation subset
is the exact edit selection in [the marker probe](confidence_probe.py).
Drums require the editable flag and score ≥0.8. Strings use the exported
editable flag. These are candidates before planner guards. Later checks
can still withhold a marker due to flags, ambiguity or nearby attacks.
No weight, probability display, activation or change to eligibility ships.

기존 실험은 일반 마커 전체를 평가했다. 이번에는 드럼의 편집 가능 표시와
점수 0.8 이상, 현악기의 보고서 편집 가능 표시를 기준으로 평가 대상을
한정했다. 이동 계획 전 후보이며 이후 플래그, 대응 모호성, 인접 타격 등으로
보류될 수 있다. 학습한 가중치나 확률 표시를 배포하지 않고 활성화나 편집
조건도 바꾸지 않는다.

## Protocol / 방법

Reuse [the group split](confidence_dec26.md) and two logistic regressions
from the prior comparison. The recordings have been used for development.
Hold out groups from this fit only. Use all normal markers for neighbor
gaps and chronological one-to-one ±20 ms assignment. Keep those matches
fixed when selecting eligible markers and testing ±5 ms against the same
annotations. Thus the second target includes misses and is distinct from
a fresh ±5 ms F1 or conditional localization score.

기존 그룹 분할과 두 로지스틱 회귀를 재사용한다. 이전 검토에 사용한 녹음으로,
이번 학습에서만 평가 그룹을 제외했다. 일반 마커 전체로 이웃 간격을 구하고
±20 ms 시간순 일대일 대응을 고정한다. 이후 편집 가능 마커만 골라 같은 정답과
±5 ms 이내인지 평가한다. 두 번째 목표에는 미대응 마커도 포함되며 독립적으로
다시 대응한 ±5 ms F1이나 대응 성공에 한정한 위치 점수와는 다르다.

Compare raw heuristic, constant eligible development frequency, both
regressions fitted on all normal markers and both fitted on eligible
markers. No test label enters predictors. Primary metric is Brier loss,
secondary is ten-bin equal-width ECE, both lower better. Intervals give
eligible-fit Brier minus constant at the 2.5th and 97.5th percentiles
of 4,000 paired resamples of held-out groups with replacement (seed 582).
They omit training variability. Four guitarists are too few for a precise
interval. MDB is used for noncommercial research only.

기존 점수, 개발 자료의 편집 가능 마커 정답률 상수, 일반 마커 학습, 편집 가능
마커만 학습한 방식을 비교했다. 주 지표는 브라이어 손실, 보조는 등폭 10구간
ECE로 모두 낮을수록 좋다. 평가 그룹을 쌍으로 복원추출한 4,000회 결과에서
편집 가능 마커 학습과 상수의 브라이어 손실 차이에 대한 2.5·97.5 백분위를
제시했다(시드 582). 학습 변동은 포함하지 않으며 특히 기타 연주자 4명으로는
정밀한 구간 추정이 어렵다. MDB는 비영리 연구로만 사용했다.

## Results / 결과

19,303 eligible out of 33,631 test markers. Each four-value cell gives
raw, constant, all-marker fit and eligible-only fit in that order.
평가 마커 33,631개 중 편집 가능 표시는 19,303개다. 네 값은 기존 점수,
상수, 일반 마커 학습, 편집 가능 마커 학습 순이다.

| Set | ms | Hits / eligible | Brier | ECE | Δ Brier 95% |
|---|---:|---:|---|---|---|
| MDB | 20 | 704 / 705 | .00459 / .00142 / .00142 / .00142 | .03454 / .00142 / .00084 / .00142 | 0 to 0 |
| MDB | 5 | 481 / 705 | .29431 / .22552 / .22407 / .22751 | .28177 / .09348 / .09616 / .10502 | −.01569 to .01583 |
| AG-PT-set | 20 | 10,645 / 10,950 | .02558 / .02708 / .02117 / .01896 | .02999 / .00043 / .00597 / .01245 | −.01308 to −.00487 |
| AG-PT-set | 5 | 10,557 / 10,950 | .03264 / .03460 / .02872 / .02655 | .02451 / .00063 / .00546 / .01405 | −.01251 to −.00504 |
| FiloBass | 20 | 5,851 / 7,648 | .20469 / .18092 / .14995 / .14952 | .16531 / .03415 / .06001 / .05557 | −.04734 to −.01767 |
| FiloBass | 5 | 2,806 / 7,648 | .54920 / .23480 / .22524 / .22549 | .56346 / .05017 / .04768 / .04745 | −.01590 to −.00328 |

MDB development contained 1,039 eligible markers, all matched at ±20 ms.
The eligible presence fit failed for lack of negative examples. For this
degenerate case only, fall back to the development frequency. Its zero
difference is mechanical. The ±5 ms result is weaker than the constant.
The eligible-only fit beat constant Brier in both string sets, but ECE
increased at ±20 ms in both and at ±5 ms on guitar. A nearly correct
overall frequency can yield tiny ECE without ranking individual markers.
Do not promote. These are annotation matches, not probabilities of safe
edits or evidence of the player's intent.

MDB 개발 자료의 편집 가능 마커 1,039개가 모두 ±20 ms에서 대응했다.
실패 예시가 없어 해당 회귀를 학습할 수 없었고 이 경우에만 개발 정답률을
대신 사용했다. 상수와의 차이가 0인 이유다. ±5 ms에서 상수보다 나빴다.
현악기 두 자료 모두 편집 가능 마커 학습이 상수보다 브라이어 손실은 낮았지만
±20 ms ECE는 상승했고, 기타에서는 ±5 ms ECE도 상승했다. 전체 비율을
잘 맞춘 상수는 개별 마커를 구분하지 못해도 ECE가 작을 수 있다. 제품 적용은
보류했다. 이 결과로 편집 안전성이나 연주 의도를 판단할 수 없다.

## Replay / 재현

Use the prior local inputs and mido. Keep the extracted arrays private.
이전 실험의 로컬 자료와 mido를 사용하며 중간 배열은 공개하지 않는다.

```sh
export PYTHONPATH=scripts:"$CACHE_ROOT/p13/deps"
.venv/bin/python -B research/calibration_round.py "$PRIVATE_DIR" --extract "$CACHE_ROOT"
.venv/bin/python -B research/calibration_round.py "$PRIVATE_DIR"
```
