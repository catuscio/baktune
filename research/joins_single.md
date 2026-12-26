# One-sided fade trial / 한쪽 페이드 실험

**Research only, rejected.** Against K (`adaptive_joins.py` SHA-256
`063daae4…`), a shorter equal-power overlap reduced the largest loss
on the targeted DRS example. The worst remaining loss on the first
240 cases was still 10.675 dB (`cro-nine/23/-19`). On the next 160
the only changed example worsened the first pair's mid/side balance
error from 1.661 to 3.767 dB. All four changed examples still needed
review. None brought the peak deviation below 3 dB.

**연구 전용으로 기각했다.** K 대비 등전력 페이드 길이를 줄여 목표 DRS 사례의
손실은 낮췄지만 첫 240건의 최대 손실은 여전히 10.675dB였다(`cro-nine/23/-19`).
다음 160건 중 바뀐 한 사례는 첫 채널 쌍의 미드/사이드 균형 편차가 1.661에서
3.767dB로 악화됐다. 변경된 네 사례 모두 검토가 계속 필요했고 최대 편차는
전부 3dB를 넘었다.

| Reserve schedule / 순번 · layout / 구성 · shift / 이동 ms | Worst loss / 최대 손실 dB | Boost / 증폭 dB | M/S error / 편차 dB | Decay flags / 잔향 경고 |
|---|---:|---:|---:|---:|
| 7 · DRS six · +19 |5.965→4.597|0→0.512|4.090→3.752|4→3|
| 11 · DRS six · −19 |10.841→6.719|0→0.776|2.993→3.017|7→6|
| 18 · Crocell nine · −15 |6.512→3.942|0.063→1.591|3.103→2.717|5→3|
| 39 · DRS six · −19 |8.235→6.491|0→0.312|1.661→3.767|6→4|

Only reconsider an unchanged linked pair of fades with a phase PASS and
a decay warning at or below −6 dB. Earlier attempts to reuse K's alternative
entry on schedule 11 lost a measured tail. Instead hold the outer edge of
the worst seam fixed and use the larger of half its width and the absolute
shift. Require 30 ms clearance on both arms, K's complete review and
preference checks, phase PASS with no reduction in measured count, fewer
decay flags, no lost tail measurements or new/worsened flagged tails, no
added warnings and exact 12 ms attack samples. A phase PASS does not
guarantee constant stereo balance. The independent 12 ms measurements
follow each fade centre, so the observation times can change.

두 페이드가 원래 위치와 형태 그대로이고 위상 PASS이며 잔향 경고가 −6dB
이하인 다중 채널 사례만 검토했다. 11번의 K 대체 진입 위치에서는 측정되던
잔향이 사라졌다. 이에 최악 접합부 외곽을 고정하고 원래 길이의 절반과 이동
폭 중 큰 값을 썼다. 두 원본 경로에서 타격과 30ms 이상 거리를 확보하고
K의 전체 검사·선호 기준을 적용했다. 위상 PASS 및 측정 수 유지, 잔향 경고
감소, 잔향 측정 누락·신규 및 악화된 잔향 경고·추가 경고 없음, 타격 직후
12ms 샘플 일치를 요구했다. 위상 PASS여도 스테레오 균형은 달라질 수 있다.
독립 12ms 평가 창은 페이드 중심을 따라가므로 측정 시점도 바뀔 수 있다.

Use the same [public inputs and metric definitions](joins_mics.md).
The previous schedules are reused for regression, without new listening data.
Both versions had 80/240 and 52/160 cases above 3 dB, with 148 and 99 PASS.
Output IDs restart at zero for each invocation. The table adds the offset.

[공개 입력과 평가 방식](joins_mics.md)은 기존과 같다. 기존 연주 순서를
재사용한 회귀 시험이며 새 청취 자료는 없다. 두 버전 모두 3dB 초과는
80/240건과 52/160건, PASS는 148건과 99건이다. 출력 번호는 실행마다 0부터
시작하므로 표에서는 시작 순번을 더했다.

```sh
export PYTHONPATH="$BUILD/scripts:$RESEARCH_DEPS"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python research/joins_single.py "$DRS" "$CRO" "$GMD"
python research/joins_single.py "$DRS" "$CRO" "$GMD" --offset 24 --limit 16
```
