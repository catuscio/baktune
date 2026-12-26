# Paired local tempo probes / 로컬 템포 팩 비교

2026-12-20 · Source experiment with the [GuitarSet 1.1.0 release](real_model_validation.md)
and the pinned [Beat This! exports](beat_candidates.md). This probe does not
download anything or change the installed product. The user must explicitly
select local pack import into a temporary HOME. The registry path must lie
inside that directory. Both source bytes and active digests are checked.
The temporary directory is removed at exit.

2026년 12월 20일 소스 실험이다. 위 자료와 변환한 모델의 출처를 참고한다.
다운로드 없이 별도의 임시 HOME에만 로컬 팩을 명시적으로 불러온다. 레지스트리
경로와 원본 파일 크기, SHA-256, 활성 팩을 확인한다. 종료하면 임시 환경을 지운다.

```sh
PYTHONPATH=scripts python -B research/pack_comparison.py \
  "$local_pack_folder" "$annotations_zip" "$mono_mic_zip" \
  --batch 2 --enable-local-packs
```

Batch 2 uses official ZIP members 121–180, including 31 solos and 29
accompaniments, also used for [DSP checks](pulse_next.md). The script verifies
the JAMS archive digest, ordered WAV names and CRCs. Every performance goes
through the same estimator with packs disabled, Small enabled and Full enabled.
No source tempo, role from the score, beat grid or annotation enters analysis.
The folder contains one file named guitar.wav. DSP samples up to three
16-second passages. The optional models analyze only the centered passage.
The benchmark requires the original DSP candidates to survive both runs.

공식 마이크 ZIP의 121~180번 녹음 60개(솔로 31곡, 반주 29곡)를 사용했다.
기존 DSP 시험과 중복되는 자료다. 주석 압축본의 해시와 WAV 이름 순서, CRC를 확인했다.
같은 녹음을 팩 미사용·Small·Full 순으로 분석했다. 분석기는 기타 파일 하나를 읽고
템포와 악보 정보는 받지 않는다. DSP는 최대 세 구간, 선택 모델은 가운데 한 구간만
최대 16초씩 읽는다. 두 모델이 기존 DSP 후보를 바꾸면 실험을 중단한다.

Raw tempo hits require ±3% against the JAMS tempo. DSP counts a hit if
either member of a pair qualifies. Marker F1 pools chronological one-to-one
matches within ±70 ms against annotations inside the model window only.
The DSP estimator produces no dense marker stream. Overall status is reported
separately from model evidence. The model cannot select a tempo on its own.

주석 템포 ±3%를 적중으로 집계했다. DSP는 두 후보 중 하나라도 맞으면 포함했다.
박과 첫 박은 모델이 읽은 구간 안에서만 ±70ms 일대일 순서 매칭으로 F1을 계산했다.
DSP는 연속적인 박 마커를 제공하지 않는다. 모델 근거와 최종 상태를 구분하며
모델만으로 템포를 확정하지 않는다.

## Results / 결과

| Source / 근거 | BPM ±3% | Beat F1 / 박 | Downbeat F1 / 첫 박 | Beat median absolute error / 박 중앙 절대오차 |
| --- | ---: | ---: | ---: | ---: |
| DSP candidate sets / 후보 집합 | 36/60 | — | — | — |
| Small raw / 원시 출력 | 44/60 | 76.43% | 51.45% | 17.91 ms |
| Full raw / 원시 출력 | 40/60 | 80.82% | 54.17% | 15.63 ms |

Small matched 1,589 of 1,979 beats and 319 of 489 downbeats, with 590
and 432 extra markers. Full matched 1,785 and 354, with 653 and 464 extra
markers. Both models returned BPM for every take. Median timing errors
condition on successful matches. Downbeat precision was only 42.48% and
43.28%, respectively.

Small은 박 1,979개 중 1,589개, 첫 박 489개 중 319개를 맞혔다.
추가 마커는 각각 590개와 432개였다. Full은 1,785개와 354개를 맞혔고
653개와 464개가 추가됐다. 두 모델 모두 60곡에 BPM을 출력했다.
중앙 절대오차는 매칭된 박만 대상으로 한다. 첫 박 정밀도는 각각 42.48%, 43.28%였다.

| Public result / 최종 상태 | Suggested / 추천 | Ambiguous / 두 후보 | Conflicted / 충돌 | Unknown / 미상 |
| --- | ---: | ---: | ---: | ---: |
| DSP | 1 | 36 | 0 | 23 |
| DSP + Small | 1 | 1 | 35 | 23 |
| DSP + Full | 1 | 3 | 33 | 23 |

The [subdivision check](pulse_divisions.md) added three correct pairs
to the prior 33 correct DSP sets. The [interval refinement](beat_decode.md)
changed only the model BPM. The 60-file isolated subprocess repeat
preserved the same public status totals, sole correct suggestion and
marker scores. Agreement with one member of a non-octave pair still
requires a choice. The cells below count strict model hits / files in
each evidence category. Each before or after column covers all 60 files.
Octave tolerance is reported separately.

[세부박 검사](pulse_divisions.md)로 이전 DSP 적중 33개에 정답 쌍 3개가
추가됐다. [간격 보정](beat_decode.md)은 모델 BPM에만 적용했다. 60곡을
실제 격리 하위 프로세스로 재실행해도 최종 상태별 수와 정답 단일 추천 1개,
박 마커 지표는 그대로였다. 배속 관계가 아닌 한 쌍의 한 후보에 일치해도
선택은 유보한다. 각 칸은 해당 근거의 엄격 적중 수 / 표본 수다. 변경 전후
각 열의 첫 네 행이 전체 60곡이다. 배속 허용은 별도로 집계한다.

| Evidence / 근거 | Small before / 이전 | Small now / 현재 | Full before / 이전 | Full now / 현재 |
| --- | ---: | ---: | ---: | ---: |
| agree / 일치 | 2/2 | 2/2 | 3/4 | 3/4 |
| half_double / 배속 충돌 | 24/28 | 25/31 | 23/26 | 24/30 |
| different / 기타 충돌 | 1/7 | 1/4 | 1/7 | 1/3 |
| unknown / DSP 보류 | 13/23 | 16/23 | 11/23 | 12/23 |
| Strict / 엄격 | 40/60 | 44/60 | 38/60 | 40/60 |
| Octave / 배속 허용 | 45/60 | 52/60 | 44/60 | 53/60 |

## Stability / 간격 안정성

Group each take by median absolute deviation of predicted beat intervals
divided by their median. This is a descriptive reliability check. The
adapter emits no probability to calibrate. No threshold was applied.

예측 박 간격의 중앙 절대편차를 간격 중앙값으로 나눠 구간별 적중을 집계했다.
어댑터가 확률을 출력하지 않으므로 확률 보정은 할 수 없다. 실제 동작에 이 기준을
적용하지 않았다.

| Relative deviation / 상대 편차 | Small before / 이전 | Small now / 현재 | Full before / 이전 | Full now / 현재 |
| --- | ---: | ---: | ---: | ---: |
| <3% | 16/17 | 16/17 | 24/26 | 24/26 |
| 3% to <8% | 23/32 | 24/32 | 14/24 | 14/24 |
| ≥8% | 1/11 | 4/11 | 0/10 | 2/10 |

Small's four additional tempo hits relative to Full and Full's better
marker scores are local observations. The same players and material recur,
model training overlap is unknown, and a steady metrical error can also
have low deviation. These data cannot establish a universal winner or
approve edits.

Small의 BPM 적중 4곡 차이와 Full의 박 마커 우위는 이 표본에서만 관찰했다.
연주자와 곡이 중복되며 상위 모델 훈련 자료와 겹치는지 알 수 없다. 배속 오판도
간격 편차가 작을 수 있다. 일반적인 우열이나 편집 승인을 판단하는 근거로 삼지 않는다.
