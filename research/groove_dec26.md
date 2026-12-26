# Grid-only timing / 기준 악기 없는 타이밍

2026-12-26 · Local development comparison / 로컬 개발 실험

Use the six [Groove MIDI windows](pocket_next.md#reproduction--재현)
with `research/pocket_transfer.py` and Python mido. The paired run used
its grid observations, duplicate flags and plan scoring only, over the
same deterministic slips. The harness checked every non-editable and
flagged hit for nonzero shift. SHA-256 prefixes for `core/groove.py`
were e92544a1 → 422fcb94, with `core/quantize.py` fixed at 0dcec928.
Five variants were explored on train and validation. We selected the last
before checking test. These inputs have been used in earlier development.

When median neighboring absolute residuals reach 4 ms, hold excursions up
to 21 ms. For larger repeated-position records, retain the >21 ms
pocket-relative contrast requirement but require >7 ms raw separation
from both neighbors, down from >14 ms. The existing bar, direction and
recurrence checks still apply. The change is exclusive to the grid path.

| Window / 구간 | Slips / 주입 | Improved / 개선 | Collateral / 부수 이동 | Worse / 악화 | Absolute error, samples at 48 kHz / 절대 오차 합 |
|---|---:|---:|---:|---:|---:|
| Train A | 2007 | 234→236 | 114→112 | 2→2 | 2559321→2560181 |
| Train B | 1259 | 159→164 | 80→74 | 0→0 | 1599933→1593076 |
| Validation A | 294 | 33→33 | 14→14 | 0→0 | 379746→379746 |
| Validation B | 187 | 28→28 | 8→8 | 0→0 | 229155→229155 |
| Test A | 446 | 70→71 | 33→31 | 0→0 | 562299→560345 |
| Test B | 115 | 12→12 | 7→7 | 0→0 | 152791→152791 |
| Total / 전체 | 4308 | 536→544 | 256→246 | 2→2 | 5483245→5475294 |

Across 111,005 hits, MAE fell from 1029.09 to 1027.60 µs, but Train A
regressed. Validation was flat. No protected hits moved. This small effect
does not establish musical preference, acoustic detection or external
generalization. The paired run used MIDI metadata only.

기존 개발에 사용한 Groove MIDI 여섯 구간에 동일한 오류를 주입했다.
훈련과 검증에서 다섯 후보를 비교하고 마지막 후보를 고정한 뒤 시험했다.
기준 악기가 없고 주변 잔차 절댓값의 중앙값이 4ms 이상이면 편차가 21ms
이하인 타격은 보류한다. 같은 위치에서 반복 근거가 있는 큰 이탈은 그루브
차감 후 양옆과 21ms 초과 차이가 있어야 하며, 차감 전에는 양옆과 7ms 초과
차이를 요구한다. 이전 차감 전 기준은 14ms 초과였다. 중복·보호 타격
이동은 없었다. 총 111,005타의 평균 절대 오차는 1029.09→1027.60µs로
소폭 줄었으나 훈련 A의 오차는 증가했고 검증은 동일했다. 청취 선호도,
음향 검출과 외부 녹음 일반화는 검증하지 않았다.
