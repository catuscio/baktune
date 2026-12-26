# Bounded gain and loss screen / 접합부 손실과 증폭의 동시 제한

2026-12-26 · Local research only. The adaptive join baseline is unchanged
from `d9c814b`. Freeze [synthetic schedules](joins_transfer.py) dev and
two new seeds 7261226 and 7262326 before scoring. Primary endpoints are
mean 12 ms loss and gain across renders, each measured at its worst
channel, band and seam. Require both means to fall, no higher maxima,
no more non-passing reviews, valid linked renders and ≤20% extra process
CPU. This is a paired synthetic experiment with no listening votes.

기준은 `d9c814b`와 같은 접합 알고리즘이다. 기존 dev와 새 시드 두 개를
측정 전에 고정했다. 렌더별 최악의 채널·대역·접합에서 측정한 12 ms
손실과 증폭의 평균이 모두 감소해야 한다. 최댓값과 미통과 수가 늘지
않고 무결성이 유지되며 추가 CPU 시간이 20% 이하여야 한다. 합성
신호 비교로 청취 결과는 없다.

## Method / 방법

Collect near-ties already emitted by the joint placement search. With
backups available, trigger on non-pass or a [16 ms FFT](join_round.py)
dip ≥2 dB or rise ≥1.2 dB. Try at most two existing alternatives. Apply
three zero-phase filters to a shared local crop of at most 600 ms.
Include the mono fold. Require no increase beyond 0.000001 dB in any
of four maxima (loss and gain at 12 and 20 ms). Require their sum to
fall ≥0.2 dB. Recheck only the highest improvement with the existing
independent join verification and preference rules. Keep the baseline
if this fails. The harness renders whole one-second fixtures. The
crop limits filter work only.

기존 접합 탐색에서 얻은 차선 후보를 최대 두 개 사용한다. 미통과이거나
16 ms FFT 손실이 2 dB 이상 또는 증폭이 1.2 dB 이상일 때만 검사한다.
최대 600 ms 구간을 영위상 필터 세 개로 분석하고 모노 합산도 포함한다.
12 ms와 20 ms의 최대 손실·증폭 네 값 모두 증가가 0.000001 dB 이하여야
하며 합계는 0.2 dB 이상 줄어야 한다. 가장 큰 개선을 보인 한 개만
독립 검사와 기존 선호 기준을 재검증한다. 실패하면 원래 결과를 유지한다.
1초 전체를 렌더하고 필터 계산 범위만 제한한다.

Audit with full-length 12 ms [transfer metrics](joins_transfer.py).
These share the candidate's 12 ms band definitions, so this checks
crop error and new signals, not independence of metric choice. CPU
uses process time for baseline refinement and extra work, excluding
synthesis and audit. Parallel workers, one pass per split. This does
not predict wall time or peak memory.

전체 신호에서 12 ms 지표를 다시 측정했다. 후보와 동일한 대역 정의를
사용하므로 잘라낸 구간의 영향과 새 신호에 대한 검증이다. 지표 선택은
독립적이지 않다. CPU는 합성과 사후 평가를 제외한 프로세스 시간으로
묶음마다 한 번씩 병렬 실행했다. 실제 대기 시간과 최대 메모리는 별도다.

| Split | n | Screened | Changed | Mean loss dB | Mean gain dB | Max loss dB | Max gain dB | Non-pass | Extra CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dev | 72 | 65 | 9 | 1.631 → 1.629 | 0.684 → 0.636 | 4.016 → 4.016 | 2.080 → 1.884 | 1 | 18.64% |
| new1 | 288 | 240 | 24 | 1.497 → 1.474 | 0.674 → 0.656 | 4.667 → 4.667 | 2.190 → 2.190 | 6 | 16.76% |
| new2 | 288 | 239 | 23 | 1.589 → 1.578 | 0.639 → 0.612 | 4.679 → 4.679 | 3.047 → 2.824 | 4 | 17.96% |
| new3 | 288 | 241 | 27 | 1.509 → 1.486 | 0.648 → 0.618 | 4.473 → 4.473 | 2.825 → 2.825 | 8 | 18.58% |
| new3 severe | 288 | 142 | 20 | 1.509 → 1.487 | 0.648 → 0.624 | 4.473 → 4.473 | 2.825 → 2.825 | 8 | 12.09% |

After the first three splits, freeze the stricter trigger (loss ≥3.5
or gain ≥2.5 dB) and compare both on fresh seed 7263426. Count new3
once. The wider screen changed 83 of 936 renders, with no per-render
increase above 0.00001 dB for either full-length metric. All integrity
checks passed and 19 existing non-pass cases remained. Both arms
met the synthetic gates. Recommend further evaluation of the stricter
trigger on linked acoustic recordings before production adoption.

첫 세 묶음 후 더 엄격한 발동 기준(손실 3.5 dB 이상 또는 증폭 2.5 dB
이상)을 고정하고 새 시드 7263426에서 두 방법을 비교했다. new3는 한 번만
집계했다. 넓은 기준에서 936건 중 83건이 달라졌다. 두 전체 신호 지표
모두 0.00001 dB 넘게 악화된 사례는 없었다. 무결성 검사는 모두 통과했고
미통과 19건은 유지됐다. 두 방법 모두 합성 기준을 충족했다. 제품 적용
전 엄격한 기준을 다중 마이크 실녹음으로 더 검증할 필요가 있다.

```sh
export PYTHONPATH=scripts
for split in dev new1 new2 new3; do
  python research/join_pareto.py "$split"
done
python research/join_pareto.py new3 --severe
```

Vectors / 출력 순서. Mean, median and worst report baseline loss,
baseline gain, candidate loss, candidate gain. Totals report baseline
CPU seconds, extra CPU seconds, screened, changed, baseline non-pass,
candidate non-pass. 평균·중앙값·최댓값은 기준 손실, 기준 증폭, 후보
손실, 후보 증폭 순이다. 합계는 기준 CPU 초, 추가 CPU 초, 검사 수,
변경 수, 기준 미통과 수, 후보 미통과 수 순이다.
