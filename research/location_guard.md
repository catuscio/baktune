# Attack localization and timing proposals / 어택 위치와 이동 제안

Source experiment against `f7ad1c5`. The candidate requires a deviation larger
than both 7 ms and the row's `uncertainty_ms` for the raw offset, the residual
after pocket subtraction, and the original clock when present. The check uses
the matched guide or, in grid-only mode, the grid. A missing estimate keeps
the old 7 ms rule. Invalid estimates withhold the move. No confidence score
or probability threshold enters this check.

`f7ad1c5`와 비교한 소스 실험이다. 기준 악기와 대응한 경우 그 악기,
그리드만 쓸 때는 그리드를 기준으로 한다. 원래 편차와 그루브를 뺀 편차가
모두 7ms와 해당 타격의 `uncertainty_ms`를 넘어야 한다. 위치를 정밀화한
경우 이전 위치의 편차도 확인한다. 추정값이 없으면 기존 7ms를 유지하고
잘못된 값이면 이동을 보류한다. 신뢰도 점수에 임계값을 추가하지 않았다.

## Paired synthetic controls / 합성 대조 실험

Frozen before measurement. Each of 48 cases has nine bars at 48 kHz,
one hit per bar, 12 ms estimated uncertainty, with or without a guide.
Bar five has an early or late error on top of a 0 or same-direction 10 ms
pocket. The primary count is unnecessary moves when only the marker is
wrong (8, 10, 12 ms). The control requires reducing every planted playing
error (16, 20, 24 ms). No other hit should move.

측정 전에 48개 조건을 정했다. 48kHz, 9마디에 한 타씩, 추정 불확실성
12ms로 두고 기준 악기 유무를 나눴다. 5마디에서 빠르거나 늦은 편차를
추가했다. 반복 그루브는 0ms 또는 편차와 같은 방향으로 10ms다.
주 지표는 위치만 잘못 검출한 조건(8·10·12ms)의 불필요한 이동 수다.
실제 연주 오류로 설정한 조건(16·20·24ms)은 편차가 줄어야 한다.

| Count / 건수 | f7ad1c5 | Candidate / 후보 |
| --- | ---: | ---: |
| Unnecessary moves / 불필요한 이동 | 24/24 | 0/24 |
| Missed corrections / 보정 누락 | 0/24 | 0/24 |
| Other hits moved / 주변 타격 이동 | 0/384 | 0/384 |

This checks the decision boundary by construction. A real 10 ms slip with
12 ms estimated uncertainty would also stay dry. The estimate is heuristic.
These counts cannot establish accuracy on recordings or perceptual quality.

규칙의 경계를 확인한 실험이다. 실제 10ms 연주 오류도 추정 불확실성이
12ms면 그대로 둔다. 추정값은 경험식이므로 이 결과로 실제 녹음에서의
정확도나 청취 품질을 판단할 수 없다.

## Reproduce / 재현

Use the candidate checkout with unchanged planner dependencies.
후보 코드에서 계획기 의존 모듈을 그대로 두고 실행한다.

```sh
PYTHONPATH=scripts python - <<'PY'
from subprocess import check_output
from test_location_guard import trials, RATE, FRAMES, MS, plan

baseline = {}
exec(check_output(["git", "show", "f7ad1c5:scripts/core/quantize.py"]), baseline)
for planner in (baseline["plan"], plan):
    unwanted = missed = other = 0
    for rows, guide, error in trials():
        result = planner(rows, guide, RATE, FRAMES)
        shift = result[4][2]
        if abs(error) <= 12:
            unwanted += bool(shift)
        else:
            missed += abs(error * MS + shift) >= abs(error * MS)
        other += sum(bool(d) for i, (_, _, d) in enumerate(result) if i != 4)
    print(unwanted, missed, other)
PY
```
