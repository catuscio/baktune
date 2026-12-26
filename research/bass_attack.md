# Electric bass after a quiet gap / 쉼 뒤 일렉트릭 베이스

Source experiment, [prior DSP](bass_refine.md) 221b80fe → fee28511
(bass_contact), performance_analysis 5b721ba2, quantize c6251ecd.
Local finger analysis at 100 BPM, no grid, models, fitting or audio edits.
A spectral peak can fall in a quiet gap before the note. Require recurring
phase on the 2 ms analysis hop and a sharp rise in both waveform and slope
power 4–14 ms later. Verify sustained energy to reject isolated clicks. Move
75% of the lead, at most 8 ms. Keep previous refinements, slot, attack
class, neighbor spacing and both original and refined times for proposal checks.
소스 실험으로 그리드 없이 100 BPM 핑거 분석을 사용했다. 모델·학습·음원 편집은
없었다. 2ms 분석 격자에서 반복되는 시점이 조용한 구간에 놓였을 때 파형과
기울기의 전력이 4~14ms 뒤 함께 급상승하고 소리가 지속되는지 검사한다.
단발 클릭을 제외하고 차이의 75%만 최대 8ms 늦춘다. 기존 정밀화·박 위치·
어택 분류·이웃 간격을 보호하고 제안 시 원래 시각과 바뀐 시각을 함께 검사한다.

## Annotation check / 주석 점검

[IDMT bass lines](https://zenodo.org/records/7544099) contain seven
finger-style takes (FS, 408 starts), four muted, three picked and three slap
takes on the same instrument. The term “finger” for all 17 names the detector
preset. MusicXML durations with first-to-last annotated beat spacing reproduce
869/948 XML starts within 0.25 ms, including 377/408 FS. This checks agreement
with a score clock without fitting offsets to onset labels.
IDMT 17곡은 같은 악기로 연주한 핑거 7곡(408음), 뮤트 4곡, 피크 3곡,
슬랩 3곡이다. 17곡 전체의 ‘핑거’는 분석 설정을 뜻한다. 어택 주석에 맞춰
시차를 조정하지 않고 MusicXML 음 길이와 첫·끝 박 간격으로 계산한 시각이
948개 중 869개, 핑거 408개 중 377개 주석과 0.25ms 이내로 일치했다.

Independently mark the first ~1 ms power bin above 2% of the local peak
after 30 quiet ms, with a sustained rise. Of 119 crossings, 118 matched a
label within 80 ms. Within 5 ms of these crossings there were 22 labels,
3 prior and 52 updated markers (FS 13/1/16 of 54). Median detector minus
crossing changed from −8.98 to −6.37 ms. This diagnostic tracks the same
nearest baseline marker in each pair. Loudness rise and the detector use
related features. A crossing cannot establish finger contact or perceived beat.
독립적으로 30ms 조용한 구간 뒤 약 1ms 단위 전력이 국소 최댓값의 2%를
처음 넘고 상승이 지속된 곳을 찾았다. 119곳 중 118곳이 80ms 안의 주석과
대응했다. 이 위치 ±5ms에 주석 22개, 기존 3개, 변경 후 52개가 있었다
(핑거 54곳 중 13/1/16). 가장 가까웠던 기존 마커를 추적했고 중앙 시차는
−8.98→−6.37ms였다. 전력 상승은 검출과 관련된 특성이며 실제 접촉이나
지각상 박의 정답은 아니다.

## Paired results / 쌍대 비교

Pooled one-to-one F1 (%), reassessed separately for editable markers.
All original marker counts, order and eligibility masks stayed fixed.
전체 일대일 F1(%)과 편집 가능 마커만 다시 대응한 정답 증감이다.
마커 수·순서·편집 가능 여부가 유지됐다.

| Set / 자료 | ±5 ms | ±10 ms | ±20 ms | ±50 ms | Δ editable TP / 편집 정답 증감 (5/10/20/50) |
|---|---:|---:|---:|---:|---:|
| IDMT 17 | 19.908→20.215 | 39.610→39.815 | 64.649→64.751 | 92.458 | +2/+2/+1/+1 |
| FS 7 | 16.842→17.076 | 36.725 | 61.053→61.754 | 90.292 | 0/0/+3/0 |
| FiloBass 48 | 40.155→40.347 | 64.592→64.710 | 80.341→80.343 | 88.603 | +73/+37/0/0 |
| FiloBass last 14 / 마지막 14 | 37.012→37.127 | 60.586→60.643 | 77.507→77.500 | 87.266 | +11/+4/0/0 |
| Controls / 대조군 4,921 | 68.495→69.895 | 80.973→81.158 | 85.798 | 87.194 | +199/+28/0/0 |
| Fashionbass RR1 | 54.103→73.704 | 90.722→90.997 | 92.014 | 97.100 | +515/+8/0/0 |
| Fashionbass RR2+3 | 53.337→73.484 | 87.639→87.917 | 89.836→89.850 | 96.357 | +1132/+14/0/0 |

At 5 ms, FiloBass gained 104 matches (26 stems improved, one regressed).
IDMT gained three, with six gained on odd takes and three lost on even takes.
Paired 95% percentile intervals in percentage points were +0.08…+0.33 and
−0.70…+1.67 respectively (10,000 resamples of takes, NumPy seed 7912).
IDMT lost one match at 30 ms. Its small net gain remains inconclusive.
URMP two double bass and eight cello recordings were unchanged.
5ms에서 FiloBass는 104개 증가(26곡 개선·1곡 하락), IDMT는 3개 증가
(홀수 +6·짝수 −3)했다. 곡별 복원추출 1만 회(시드 7912)의 쌍대 95%
백분위 구간은 각각 +0.08~+0.33%p, −0.70~+1.67%p다. IDMT는 30ms
정답이 1개 줄었고 전반적인 개선은 불확실하다. URMP 더블베이스 2곡과
첼로 8곡은 그대로다.

## Sample transfer and safety / 샘플 전이와 안전성

[Karoryfer Samples, Fashionbass v1.001](https://github.com/sfzinstruments/karoryfer.fashionbass/releases/tag/v1.001)
([CC0](https://github.com/sfzinstruments/karoryfer.fashionbass/blob/master/LICENSE)).
We verified the ZIP digest in the script. We used real samples with synthetic
schedules, 19 pitches, five velocities and three recorded repetitions (RR).
Each 12-note phrase repeats six random pitches in pairs at 160–360 ms
intervals. We score insertion times with gaps, ringing, recorded releases
or noise. RR1 used 300 development phrases. RR2+3 used 600 other phrases
and 7,200 insertions. We checked those repetitions before adding the final
click guard, so they are replication data. No audio is redistributed.
CC0 라이브러리의 ZIP 해시를 확인했다. 실제 녹음 샘플 19음·강도 5단계·
반복 녹음 3세트를 합성 일정에 배치했다. 무작위 6음을 둘씩 반복해 160~360ms
간격으로 12음을 넣고, 쉼·잔향·실제 릴리스·잡음 조건에서 삽입 시각을 채점했다.
RR1은 개발 300구절, RR2+3은 별도 600구절 7,200음이다. 마지막 클릭 보호
추가 전에 이 결과를 봤으므로 재검증 자료다. 음원은 배포하지 않는다.

RR2+3 F1 at 5 ms rose in every velocity layer (pp 57.81→69.40, ff
53.21→71.13). The largest gains came with releases (35.73→77.56)
and noise (40.75→71.40). Gaps rose 88.73→91.38 and ringing 48.03→52.94.
These are sample starts, with no guarantee of equivalent live performance.
RR2+3의 5ms F1은 모든 강도에서 개선됐다(pp 57.81→69.40, ff 53.21→71.13).
릴리스(35.73→77.56)와 잡음(40.75→71.40)에서 가장 컸다. 쉼은
88.73→91.38, 잔향은 48.03→52.94였다. 샘플 시작 시각 기준이며
실연주에서 같은 개선을 보장하지 않는다.

[Virtual simultaneous references](bass_refine.md) gave post-proposal MAE
4.552→3.564 ms on RR2+3 (835→450 proposals), 7.704→7.687 on FiloBass,
14.764→14.889 on IDMT. With ±20 ms injected every fifth note the respective
numbers were 7.192→6.378, 9.943→9.920 and 16.391→16.397 ms. No proposed
playable move violated the 7 ms check on either clock. No actual take was edited.
가상 동시 연주 기준에서 제안 후 MAE는 RR2+3 4.552→3.564ms(제안
835→450건), FiloBass 7.704→7.687ms, IDMT 14.764→14.889ms였다.
매 다섯째 음에 ±20ms를 더하면 각각 7.192→6.378, 9.943→9.920,
16.391→16.397ms였다. 두 시각에서 모두 7ms 보호 위반이 없었다.
실제 테이크를 편집하지 않았다.

One paired run took 170.00→170.80 CPU seconds across 48 FiloBass stems
and 7.21→7.30 on RR2+3. File reads are included. This excludes the player.
쌍대 측정 1회에서 FiloBass 48곡 CPU 시간은 170.00→170.80초, RR2+3은
7.21→7.30초였다. 파일 읽기를 포함하고 플레이어는 제외했다.

## Reproduce / 재현

Reuse [local inputs](bass_refine.md). Input switches use the same stem
folders. Keep reports outside Git. Use the release ZIP locally in FASHION.
기존 녹음 폴더와 인자를 재사용한다. FASHION에 릴리스 ZIP 경로를 지정하고
결과는 Git 밖에 보관한다.

```sh
export PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1
python research/bass_attack.py --audit "$IDMT_ROOT"
python research/bass_attack.py --fashion "$FASHION" > "$OUT/fashion.jsonl"
python research/bass_refine.py "$@" --urmp "$U" --cello "$U" --later --plans > "$OUT/real.jsonl"
python research/bass_refine.py --synthetic --yr "$YR" --later --plans > "$OUT/control.jsonl"
python research/bass_refine.py --report "$OUT/fashion.jsonl" "$OUT/real.jsonl" "$OUT/control.jsonl"
```
