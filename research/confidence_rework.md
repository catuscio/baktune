# What a marker score predicts / 마커 신뢰도 재설계

2026-12-26 · Local DSP research. No shipped weights, downloads or changes
to edit eligibility. A score describes an emitted marker. It cannot measure
missed notes, musical intent or whether a musician should approve an edit.

로컬 DSP 연구다. 가중치 배포, 다운로드, 편집 조건 변경은 없다.
이미 나온 마커만 평가하므로 누락음, 연주 의도, 편집 승인 여부는 판단할 수 없다.

## Protocol / 방법

Reuse [the December splits and normal detector](confidence_dec26.md).
Split MDB by stem (15/8, noncommercial research only), AG-PT-set by
guitarist (3/4), FiloBass by track (34/14, players may overlap). These
corpora informed earlier detector work. Only this fit excludes test groups.
Freeze the features, regularization, targets and primary metric before scoring.

[12월 연구](confidence_dec26.md)의 일반 검출기와 분할을 유지했다.
MDB는 스템별 15/8개(비영리 연구 전용), AG-PT-set은 기타 연주자별 3/4명,
FiloBass는 곡별 34/14개로 분리했다. 베이스 연주자는 겹칠 수 있다.
기존 검출기 연구에 쓰인 자료이며 이번 학습에서만 평가 그룹을 제외했다.
측정 전에 변수, 규제 강도, 목표와 주 지표를 고정했다.

- Presence / 검출. Earliest feasible one-to-one match within ±20 ms.
  시간순으로 ±20 ms 안에서 일대일 대응한다.
- Conditional / 위치. Of matched markers, how many land within ±5 ms
  of that same annotation? 대응된 마커 중 같은 정답에서 ±5 ms 이내인지 본다.
- Joint / 종합. Multiply the two probabilities for all markers. No
  rematching at 5 ms, so dense passages may score differently from
  independent onset benchmarks. 두 확률을 곱해 전체 마커에서 평가한다.
  5 ms로 재대응하지 않아 밀집 구간은 독립 벤치마크와 결과가 다를 수 있다.

Fit two logistic regressions per instrument. Standardize raw score, score
squared, editable flag and log(1 + adjacent gap in ms) on training rows.
Cap each gap at 1 s and use that value at boundaries. Minimize summed
log loss plus half the squared coefficient norm, intercept exempt.
No annotation or group identifier enters the predictors.

악기별로 로지스틱 회귀 두 개를 학습한다. 원점수, 제곱값, 편집 가능 표시,
앞뒤 간격의 로그값을 학습 자료로 표준화한다. 간격은 최대 1초로 두며
양 끝의 없는 이웃도 1초로 처리한다. 로그 손실 합에 절편을 제외한 계수
제곱합의 절반을 더해 최소화한다. 정답과 그룹 식별자는 입력에 쓰지 않는다.

## Test / 평가

Per-marker Brier loss is primary. ECE uses ten equal-width bins. Lower
is better. Each triple gives raw score, constant development rate for that
target, then candidate. Wins count groups beating the constant on Brier.
원점수 / 목표별 개발 정답률 상수 / 후보 순서다. 주 지표는 마커별 평균
브라이어 손실이며 ECE는 등폭 10구간이다. 낮을수록 좋다. 승수는 상수보다
브라이어 손실이 낮은 평가 그룹 수다.

| Set | Target | n | Brier | ECE | Wins |
|---|---|---:|---|---|---:|
| FiloBass | presence | 16104 | 0.19810 / 0.18486 / 0.15213 | 0.11564 / 0.03427 / 0.04937 | 13/14 |
| FiloBass | conditional | 12199 | 0.37012 / 0.25059 / 0.25047 | 0.32305 / 0.03260 / 0.03300 | 8/14 |
| FiloBass | joint | 16104 | 0.43591 / 0.23283 / 0.22341 | 0.43656 / 0.04221 / 0.04166 | 13/14 |
| AG-PT-set | presence | 15464 | 0.08009 / 0.09750 / 0.05373 | 0.02553 / 0.02265 / 0.01260 | 4/4 |
| AG-PT-set | conditional | 13781 | 0.03220 / 0.00799 / 0.00799 | 0.10491 / 0.00054 / 0.00082 | 1/4 |
| AG-PT-set | joint | 15464 | 0.08561 / 0.10308 / 0.05991 | 0.02017 / 0.02294 / 0.01304 | 4/4 |
| MDB | presence | 2063 | 0.03642 / 0.04193 / 0.02038 | 0.03912 / 0.01423 / 0.01246 | 7/8 |
| MDB | conditional | 1973 | 0.27436 / 0.21844 / 0.21885 | 0.24355 / 0.05073 / 0.06232 | 4/8 |
| MDB | joint | 2063 | 0.28785 / 0.22949 / 0.21447 | 0.26604 / 0.05899 / 0.06697 | 8/8 |

Presence and joint Brier beat both baselines across all three corpora.
Conditional placement shows little benefit, with worse ECE than the
constant on all three. Drum joint and bass presence ECE also regress
against the constant. Keep this in research pending independent recordings
and stronger evidence for precise placement. No onset times were moved.

세 자료 모두 검출과 종합 브라이어 손실은 두 기준보다 낮았다. 위치만 따로 보면
개선이 미미하고 세 자료 모두 ECE가 상수보다 높다. 드럼 종합과 베이스 검출도
ECE는 상수보다 높았다. 새 녹음으로 위치 추정의 이득을 확인할 때까지 연구용으로
유지한다. 실제 타격 시점은 옮기지 않았다.

## Reproduce / 재현

Use the local cache in [the earlier audit](confidence_dec26.md), project
dependencies and mido 1.3.3. SHA-256 prefixes for the tested sources are
7d92e80e (confidence_rework), 0e00c01e (confidence_dec26), 37d24797
(confidence_probe), c9c1dff6 (performance_analysis) and bea1a6b1 (analyze).
기존 연구와 같은 로컬 캐시, 프로젝트 의존성 및 mido 1.3.3을 사용한다.
앞서 나열한 값은 실험한 소스의 SHA-256 앞 8자리다.

```sh
for name in mdb bass guitar; do
    PYTHONPATH=scripts:"$CACHE_ROOT/p13/deps" .venv/bin/python -B research/confidence_rework.py "$CACHE_ROOT" "$name"
done
```
