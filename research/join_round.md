# One-step crossfade gain veto / 크로스페이드 증폭 제한 실험

2026-12-26. Research only, baseline `c8f7e17`. Freeze all four
[synthetic schedules](joins_transfer.py) before evaluating. The primary
metric is median per-case maximum gain, secondary is maximum gain.
Reject an increased median or worst loss, review count or integrity
failure. These are reused engineering controls. No listening test.

네 합성 일정과 기준 버전을 평가 전에 고정했다. 각 편집에서 가장 큰
증폭량의 중앙값을 주 지표로, 최댓값을 보조 지표로 삼았다. 손실 중앙값
또는 최댓값, 검토 필요 건수 증가나 무결성 실패 시 채택하지 않는다.
이전에 사용한 공학 시험이며 청취 평가는 하지 않았다.

On a passing render, compare the 16 ms Hann-window FFT power against
the mean of the dry arms in bands starting at 40, 250 and 3500 Hz.
Include the mono fold. At ≥0.65 dB gain, try one lower normalization
step on one seam (power → half → linear sum). Require ≥0.25 dB
improvement on that seam, no increase in estimated worst loss and a
fresh passing render check. Keep edit frames and all delays fixed.
Audit separately with 12 ms zero-phase filtered windows and the
time-varying dry-power reference from `joins_transfer.deviations`.

통과한 렌더에서 16 ms Hann 창 FFT로 세 대역과 모노 합산을 검사했다.
두 원본의 평균 파워보다 0.65 dB 이상 크면 한쪽 접합의 곡선을 한 단계
낮춘다. 해당 접합의 증폭이 0.25 dB 이상 줄고 추정 최대 손실이 늘지
않으며 새 렌더 검사도 통과해야 한다. 위치와 이동량은 고정한다.
별도 감사는 영위상 필터와 시간에 따라 달라지는 원본 파워를 사용해
12 ms 창에서 측정한다.

| Split | Cases | Changed | Median gain dB | Max gain dB | Median loss dB | Max loss dB | Non-pass |
|---|---:|---:|---:|---:|---:|---:|---:|
| dev | 72 | 23 | 0.562 → 0.531 | 2.080 → 1.685 | 1.551 → 1.649 | 4.016 → 4.016 | 1 |
| test | 288 | 91 | 0.542 → 0.468 | 2.845 → 2.845 | 1.329 → 1.386 | 4.643 → 4.643 | 5 |
| confirm | 288 | 93 | 0.533 → 0.472 | 2.967 → 2.967 | 1.324 → 1.408 | 4.871 → 4.871 | 6 |
| reserve | 288 | 105 | 0.531 → 0.496 | 2.561 → 2.561 | 1.275 → 1.359 | 6.849 → 6.849 | 6 |

**Rejected.** Of 936 synthetic cases, 312 changed. Median gain fell
on every split but median loss rose on all four. With a 0.000001 dB
comparison tolerance, 165 cases had deeper loss and 21 greater gain.
A short FFT's worst loss on one seam can mask a new dip on the other.
All integrity checks passed. The same 18 cases remained non-pass.
The candidate cannot turn an unresolved join into a passing one.

**채택 보류.** 936건 중 312건이 바뀌었다. 네 묶음 모두 증폭 중앙값은
줄었지만 손실 중앙값이 커졌다. 0.000001 dB 허용차로 비교하면
165건에서 손실이, 21건에서 증폭이 커졌다. 한 접합에서 추정한 큰
손실이 다른 접합의 새 손실을 가릴 수 있다. 무결성은 모두 통과했고
기존 미통과 18건은 유지했다. 미통과 건은 재선택 대상에서 제외했다.

## Reproduce / 재현

```sh
for split in dev test confirm reserve; do
  PYTHONPATH=scripts python research/join_round.py "$split"
done
```

The first four columns of the median and maximum vectors give baseline
loss, baseline gain, candidate loss and candidate gain in dB. Timing
fields are diagnostic only. 중앙값과 최댓값의 첫 네 열은 기준 손실,
기준 증폭, 후보 손실, 후보 증폭(dB) 순이다. 시간은 참고용이다.
