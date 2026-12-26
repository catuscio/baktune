# Recurring bass attacks / 반복되는 베이스 어택

DSP source comparison, finger at 100 BPM. Disable only the additional check to
reproduce the [prior contact path](bass_change.md). SHA-256 prefixes for
bass_contact f3f91370 → 221b80fe, bass_overlap 1f00c3ed, performance_analysis
8f8a981c and quantize e02a7305. No training, optional inference or audio edits.
개발 소스의 100 BPM 핑거 분석에서 새 검사만 꺼서 기존 방식과 대조했다.
위 해시의 소스를 사용했고 학습·선택 모델 추론·음원 편집은 없었다.

Where the prior prediction-error clock left the body unchanged, compare the
rise in second-difference power at native rate and after averaging to about
4 kHz. Both must contain energy before the body. Require three qualifying
attacks and recurring leads on both scales. Advance at most 8 ms, keeping
the existing slot, proximity and attack checks. The script asserts identical
body samples, marker order, prior refinements and edit eligibility.
직전 음의 예측 오차로 시점을 바꾸지 못한 경우 원 표본율과 약 4kHz에서
2차 차분 에너지 상승을 대조한다. 두 신호 모두 바디 앞에 실제 에너지가 있고
선행이 반복되며 후보가 3개 이상일 때만 최대 8ms 앞당긴다. 기존 박 위치·
근접·어택 검사를 거치며 바디 표본, 순서, 기존 정밀화와 편집 가능 여부의
동일성을 검증했다.

## Results / 결과

Same [recordings and label limitations](bass_change.md), 34 FiloBass stems
for development, 14 for replication. Earlier studies and safeguards used
this collection, so these are not blind tests. Pooled one-to-one F1 (%).
The last column gives changes in matched edit-eligible markers after
rematching that subset, with all labels retained.
기존 주석 한계가 같은 자료로 FiloBass 34곡 개발·14곡 재검증을 했다.
이전 실험에도 쓴 자료라 블라인드 시험은 아니다. 전체 일대일 F1(%)과
전체 주석에 편집 가능 마커만 다시 대응한 정답 순증을 함께 표시했다.

| Recordings / 녹음 | ±5 ms | ±10 ms | ±20 ms | ±50 ms | Δ editable TP / 편집 정답 증감 (5/10/20/50) |
|---|---:|---:|---:|---:|---:|
| FiloBass 34 | 40.822→41.445 | 65.637→66.237 | 81.380→81.505 | 89.152 | +113/+94/+29/0 |
| FiloBass 14 | 36.479→37.012 | 60.008→60.586 | 77.456→77.507 | 87.266 | +50/+57/+7/0 |
| FiloBass 48 | 39.557→40.155 | 63.998→64.592 | 80.237→80.341 | 88.603 | +163/+151/+36/0 |
| IDMT 17 | 19.908 | 39.610 | 64.649 | 92.458 | 0/0/0/0 |
| URMP double bass / 더블베이스 2 | 14.396 | 17.995 | 23.136 | 33.933 | 0/0/0/0 |
| URMP cello / 첼로 8 | 9.548→9.913 | 17.201→17.493 | 30.102 | 44.752 | +1/−1/0/0 |

1,839 of 55,549 FiloBass markers changed. Match gains were 323/321/56/0.
At ±5 ms, 36 stems improved and three regressed. Paired 95% percentile
interval +0.38…+0.84 percentage points (NumPy seed 7912, 10,000 resamples
of 48 stems with replacement). Two runs used 175.08→175.99 and
186.34→186.02 process CPU seconds in measurement. No speed claim.
The 4,921 controls include [the earlier suite](bass_change.md), 960 weak
overlaps and 360 pre-pluck noise cases. Ten FreePats finger-cut markers
changed, yielding +6/+1/0/0 matches. No electric IDMT or URMP bass time changed.
FiloBass 마커 55,549개 중 1,839개를 조정해 정답이 323/321/56/0개 늘었다.
±5ms에서 36곡 개선, 3곡 후퇴였다. 48곡 쌍을 복원추출한 95% 구간은
+0.38~+0.84%p다(시드 7912, 10,000회). 측정 CPU 시간은 위 두 실행에서
비슷했다. 기존 대조군에 약음 중첩 960건·발음 전 잡음 360건을 합쳐 4,921건 중
FreePats 핑거 컷 10음만 변경했고 정답이 6/1/0/0개 늘었다. IDMT 일렉트릭과
URMP 더블베이스는 시각이 그대로다. 첼로는 편집 가능 ±10ms 정답 1개를 잃었다.

## Limits / 한계

FiloBass still has 4,665 misses and 7,656 unmatched markers at ±50 ms.
4,700 unmatched markers have a neighbor within 120 ms. Removing periodic
tails near another hit risked discarding weak repeat attacks, so none were
deleted. IDMT has 47 misses and 100 unmatched markers. URMP double bass
has 218 misses and 39 unmatched markers. Refinement cannot restore missing notes.
±50ms FiloBass 누락 4,665개, 미대응 마커 7,656개 중 4,700개는 120ms
안에 이웃이 있다. 근접한 주기성 잔향을 삭제하면 약한 반복음도 사라져
삭제를 보류했다. IDMT는 누락 47·미대응 100개, URMP 더블베이스는
218·39개다. 기존 마커의 시점 변경만으로 누락을 해결하지 못한다.

As in [the virtual partner audit](bass_change_plans.py), use the label
schedule or shift every fifth reference by alternating ±20 ms. For 47,879
fixed ±50 ms body-label pairs, FiloBass post-proposal MAE was 7.810→7.704
and 10.032→9.943 ms. Playable proposals rose 3,201→3,223 and 3,999→4,041.
Those outside the fixed pairing rose 697→699 and 626→628, while worsened
paired errors fell 13→11 and 10→9. Neither clock moved inside the 7 ms
protection region. These results cannot establish musical intent or approval.
가상 기준은 주석 그대로 또는 매 다섯째 음에 ±20ms를 번갈아 더했다.
바디와 주석의 고정 대응 47,879쌍에서 제안 후 MAE는 각각 7.810→7.704,
10.032→9.943ms였다. 제안 수가 늘며 고정 대응 밖 제안도 각각 2건씩 늘었다.
대응 오차가 커진 사례는 13→11, 10→9건이었다. 두 시각 모두 출발 시 7ms
보호 범위 안에서 이동한 사례는 없었다. 연주 의도나 승인 여부는 판단할 수 없다.

## Reproduce / 재현

Reuse the arguments, flat URMP folder and local dependencies from
[bass_change](bass_change.md). Keep reports outside Git.
기존 인자·URMP 폴더·의존성을 그대로 쓰고 결과는 Git 밖에 둔다.

```sh
export PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1
python research/bass_refine.py "$@" --urmp "$U" --cello "$U" --plans > "$OUT/songs.jsonl"
python research/bass_refine.py --synthetic --yr "$YR" > "$OUT/checks.jsonl"
python research/bass_refine.py --report "$OUT/songs.jsonl" "$OUT/checks.jsonl"
```
