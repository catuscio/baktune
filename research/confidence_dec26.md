# Held-out marker reliability / 마커 신뢰도 분리 평가

2026-12-26 · Local DSP source experiment. No model downloads, edit decisions
or product changes. This measures detection precision conditional on having
emitted a normal marker. It cannot score missed notes, editorial intent or
the safety of an edit.

로컬 DSP 소스 실험이다. 모델 다운로드, 편집 결정, 제품 변경은 없다.
일반 마커가 이미 검출된 경우의 정답률만 평가한다. 누락된 음, 연주 의도,
편집 안전성은 평가할 수 없다.

## Protocol / 방법

Before scoring, fix the detector, split, tolerance, candidate and primary
metric. Use the normal policy in [the marker audit](confidence_probe.md).
Pair once, chronologically and one to one. A marker receives 1 for a match,
0 otherwise. Train on development markers per dataset. Average squared
error (Brier loss, lower is better) on held-out markers is primary. Compare
the raw score, constant development hit rate and a monotone map. In 20
equal-width score bins, add 32 pseudo-observations at the development rate
per bin. Pool adjacent violations weighted by the augmented counts.
ECE uses 10 equal-width bins. Resample held-out groups 10,000 times
(seed 20261226), keeping the fit fixed. The small number of groups makes
percentile intervals descriptive. These data have been used for detector
research before. Only this calibration fit excludes the held-out split.

검출기와 분할, 허용 오차, 후보, 주 지표를 측정 전에 고정했다. 시간순으로
한 번만 일대일 대응해 일치하면 1, 아니면 0으로 평가했다. 원점수와 개발
정답률 상수, 단조 회귀를 평가 자료의 브라이어 손실로 비교했다. 낮을수록
좋다. 단조 회귀는 동일 폭 20개 구간마다 개발 정답률에 해당하는 가상 관측
32개를 추가한 뒤 가중치를 반영해 순서를 위반한 인접 구간을 병합한다.
ECE는 동일 폭 10구간이다. 학습 결과를 고정하고 평가 그룹을 1만 회
복원추출했다. 그룹 수가 적어 구간은 참고용이다. 이번 보정 학습에서만
평가 자료를 제외했고, 과거 검출기 연구에는 이미 사용한 자료다.

- [MDB Drums](kit_external.md) ±20 ms, noncommercial research only. Test
  zero-based indices divisible by 3 in sorted stem order. 정렬 순번이
  0부터 시작해 3의 배수인 곡을 평가에 썼다. 비영리 연구 전용이다.
- [AG-PT-set](precise_guitar.md) ±5 ms, players 0/2/4 train, 1/3/8/10
  test. Includes the rest splits with the documented hash exclusion.
  연주자별 분리 후 해시가 맞지 않는 파일 하나를 제외했다.
- [FiloBass](bass_attack.md) ±5 ms, train on the first five groups,
  test on the 14 final stems in bass_change.SPLITS. 곡 단위로 나누고
  마지막 14곡을 평가했다. 같은 연주자가 양쪽에 있을 수 있다.

## Reproduce / 재현

Local cache layout follows the earlier studies. Use Python 3.12 with
the project dependencies and mido 1.3.3. No paths or media are exported.
The optional test command below expects mido installed in the environment.
기존 연구 캐시 구조와 프로젝트 의존성, mido 1.3.3을 사용한다.

```sh
for name in mdb guitar bass; do
    PYTHONPATH=scripts .venv/bin/python -B research/confidence_dec26.py "$CACHE_ROOT" "$name"
done
```

SHA-256 prefixes · flux 2d2d219e, bass_contact b831b21e, guitar_attack
841d854a, performance_analysis c9c1dff6. The weighted pooling calculation
agreed with SciPy isotonic regression on 100 synthetic score arrays.

## Results / 결과

| Set | Development / test markers | Brier raw | Constant | Isotonic | ECE raw / constant / isotonic |
|---|---:|---:|---:|---:|---:|
| MDB | 3,334 / 2,063 | .036416 | .041925 | .039763 | .03912 / .01423 / .02380 |
| FiloBass | 39,445 / 16,104 | .435606 | .232943 | .232979 | .43607 / .04194 / .04314 |
| AG-PT-set | 12,184 / 15,464 | .085615 | .103079 | .085776 | .02017 / .02294 / .01434 |

Clip counts are 15/8, 34/14 and 209/335 respectively. Isotonic minus
constant Brier loss had paired 95% bootstrap intervals of [−.00437, −.00108],
[−.00036, +.00049] and [−.02266, −.00721]. The map beat the constant on
8/8 drum tracks, 7/14 bass tracks and 4/4 guitarists. Raw confidence still
had lower loss than the map on drums and guitar. Bass improved over raw,
but the training hit rate alone was slightly better. No instrument beat
both baselines. Keep the score heuristic and do not promote this mapping.

자료 순서대로 개발/평가 녹음 수는 15/8, 34/14, 209/335다. 단조 회귀의
손실이 상수보다 낮은 그룹은 드럼 8/8곡, 베이스 7/14곡, 기타 4/4명이었다.
드럼과 기타는 원점수의 손실이 단조 회귀보다 낮았다. 베이스는 원점수보다
개선됐지만 개발 정답률 상수보다 약간 나빴다. 두 기준을 모두 이긴 악기가
없어 이 보정 방식을 채택하지 않는다. 기존 점수를 확률로 해석하지 않는다.
