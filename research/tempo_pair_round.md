# Which pulse? / 두 BPM 중 어느 쪽인가

Local research after `c8f7e17`. All 360 [GuitarSet center cuts](tempo_round_compare.md)
through DSP alone. It withheld 140, offered three singles (three correct)
and 217 pairs. Only 201 pairs met the octave criterion |fast/slow − 2| < 0.05.
Retain the other 16 unchanged. The app leaves both readings open.

기본 DSP만 사용해 GuitarSet 360곡의 중앙 최대 16초를 분석했다.
140건 보류, 단일 제안 3건 전부 적중, 두 후보 217건이다. 두 후보의 비가
2와 0.05 미만 차이인 201건만 평가했다. 나머지 16건은 유지한다.
앱은 두 후보 중 하나를 자동 선택하지 않는다.

Freeze leave-one-guitarist-out evaluation, six folds. Measure positive
log-spectrum differences on nonoverlapping 10 ms Hann frames below 500 Hz,
500–2400 Hz and above. Take normalized phase concentration of centered
envelopes at 0.5, 1, 2, 4, 8 times the slower pulse. Fit logistic regression
on standardized features using only training pairs containing the truth.
L2 penalty 1, intercept exempt. Test every held-out octave pair. Do not feed
tempo values or track identifiers to regression. Guard accepts only scores
outside [0.15, 0.85]. Scores are uncalibrated.

기타리스트 한 명씩 제외하는 6겹 검증이다. 10ms마다 세 대역의 로그 스펙트럼
증가량을 구하고 느린 박의 0.5·1·2·4·8배 주기에 대한 위상 집중도를 계산한다.
훈련 자료 중 정답이 있는 쌍으로 표준화와 로지스틱 회귀를 수행한다.
BPM 숫자와 파일명은 입력에서 제외했다. 모든 평가 쌍을 채점했다. 보수적
선택은 보정되지 않은 점수가 0.15 미만 또는 0.85 초과일 때만 제안한다.

| Rule / 규칙 | ±3% hits / 적중 | Offers / 제안 | Withheld / 보류 | Precision / 정밀도 |
|---|---:|---:|---:|---:|
| Existing / 현행 | 0 | 0 | 201 | — |
| First candidate / 첫 후보 | 133 | 201 | 0 | 66.2% |
| Closest to 120 in log tempo / 로그축 120 근접 | 177 | 201 | 0 | 88.1% |
| Signal / 신호 | 151 | 201 | 0 | 75.1% |
| Guard / 보수적 선택 | 95 | 106 | 95 | 89.6% |
| Exploratory agreement / 사후 일치 | 91 | 93 | 108 | 97.8% |

After inspecting results, require agreement between the guard and the
120 prior. Two incorrect readings remain. Arrangements and prescribed tempi
can overlap across players. This prior may exploit the study's tempo range.
No promotion. Reuse [the comparator inputs](tempo_round_compare.md) in
ZIP batch order 0–5, or supply the official archive six times.

결과 확인 후 보수적 규칙과 120 근접 규칙이 일치하는 경우만 따로 봤다.
오답 2건이 남았다. 연주자가 달라도 편곡과 지정 템포가 겹칠 수 있고
120 근접 규칙은 자료의 템포 분포에 유리할 수 있다. 제품에는 적용하지
않았다. 공식 압축 파일을 여섯 번 지정하거나 순서대로 60곡씩 제공한다.

```sh
PYTHONPATH=scripts .venv/bin/python -B research/tempo_pair_round.py "$jams" "$zip0" "$zip1" "$zip2" "$zip3" "$zip4" "$zip5"
```
