# Bass excitation timing / 베이스 어택 변화점

Research only. Baseline SHA-256 prefixes `performance_analysis` 5a7a9543,
`bass_contact` 7f850d33. Finger preset, 100 BPM, no grid, model, fitting
or label offset. Where the detector left the body unchanged, compare
absolute Teager energy `|x[n]² − x[n−k]x[n+k]|` at lags of one sample
and about 1 ms. For a sinusoid of constant amplitude this removes phase.
Within a 40 ms window, require sustained rises and two change points within
1 ms. Use the short-lag split, strictly inside ±8 one-millisecond hops,
then apply the existing timing guard.

연구 전용이다. 100 BPM 핑거 설정에서 그리드·모델·학습·주석 오프셋을
사용하지 않았다. 기존에 시각을 바꾸지 않은 마커에서 정진폭 정현파의
위상 영향을 없애는 에너지를 1샘플과 약 1ms 시차로 계산했다. 40ms 안에서
두 변화점이 1ms 이내이고 상승이 지속될 때 짧은 시차의 변화점을 썼다.
양쪽 8홉 경계는 제외하고 기존 보호 검사를 적용했다.

Chronological one-to-one matches. Counts are baseline → candidate within
±5 ms, then changes within ±2/10/20/50 ms. 시간순 일대일 대응에서
±5ms 정답 수와 다른 허용오차의 증감을 집계했다.

| Input / 입력 | Labels / 정답 | Markers / 검출 | ±5 ms | ±5 ms eligible / 편집 가능 | Δ 2/10/20/50 ms |
|---|---:|---:|---:|---:|---:|
| FiloBass FINAL, 14 | 15,372 | 16,104 | 5,843 → 5,938 | 2,810 → 2,857 | +79/+64/+5/−1 |
| Fashionbass RR3, 300 | 3,600 | 3,536 | 2,635 → 2,718 | 1,896 → 1,956 | +168/−3/0/0 |
| Overlap / 겹침, 240 | 2,400 | 1,446 | 1,158 → 1,156 | 493 → 492 | −26/0/0/0 |
| Decoy / 줄 잡음, 240 | 2,160 | 2,154 | 1,615 → 1,647 | 1,245 → 1,269 | +45/0/−4/0 |

FiloBass pooled ±5 ms F1 rose from 37.13% to 37.73%. No eligibility
flips or changes to prior refinements. **Withheld** due to overlap losses
and smaller regressions at other tolerances. Reused aligned MIDI on real
double bass and scheduled electric samples cannot establish physical finger
contact accuracy. No IDMT replay, edit proposals or listening tests.
FiloBass ±5ms F1은 37.13%에서 37.73%로 올랐고 기존 정밀화와 편집
자격은 유지됐다. 겹침과 일부 허용오차에서 후퇴해 채택을 보류했다.
기존 더블베이스 정렬 MIDI와 일렉트릭 샘플 배치 시점은 실제 손가락
접촉의 정답이 아니다. IDMT 재측정, 이동 제안과 청취 평가는 하지 않았다.

Reuse [FINAL inputs](bass_change.md) and the [sample ZIP](bass_attack.md).
기존 FINAL 폴더와 샘플 ZIP을 지정한다. Synthetic seeds / 합성 시드 0–239.

```sh
PYTHONPATH=scripts:research OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
python -B research/bass_teager.py --final "$FILO_FINAL" --fashion "$FASHION" --controls
```
