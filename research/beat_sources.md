# Ballroom tempo conflict probe / Ballroom 배속 충돌 실험

2026-12-20 · Preview 12 source `e955d16` · [CPJKU/BallroomAnnotations, pinned revision](https://github.com/CPJKU/BallroomAnnotations/tree/1db08914a8ae15edb01f104046e30bad88effe67).
Krebs, Böck & Widmer, *Rhythmic Pattern Modeling for Beat and Downbeat Tracking in Musical Audio*, ISMIR 2013.

The authors used dance tempo ranges when choosing the beat level and manually corrected interpolations. No explicit redistribution license was found. Keep the annotations local. No audio or weights were used.

춤 장르별 템포 범위에 맞춰 박 단위를 정하고 보간 결과를 수동으로 수정한 자료다. 재배포 허가가 명시되어 있지 않아 주석은 로컬에만 보관한다. 오디오와 모델 가중치는 사용하지 않았다.

| Scope / 범위 | Files / 파일 | Beats / 박 | Downbeats / 첫 박 |
|---|---:|---:|---:|
| All / 전체 | 698 | 44,605 | 12,222 |
| Replica filter / 중복 제외 | 685 | 43,840 | 12,021 |

All files have strictly increasing times. Remove the right side of each of 13 replica pairs in the upstream README. Count beat ID 1 as downbeat. Use 60 divided by the median adjacent interval in seconds as a single mock DSP candidate. Keep both the candidate and its alternate within 50–200 BPM inclusive. Of 620 qualifying tracks, one allows both alternatives.

전체 파일의 시각이 엄격히 증가한다. 원문 중복 목록 13쌍에서 오른쪽 항목을 제외하고 박 번호 1을 첫 박으로 센다. 인접 박 간격 중앙값(초)으로 60을 나눈 값을 DSP 단일 후보로 가정했다. 후보와 대안 모두 50–200 BPM인 620곡 중 한 곡은 양쪽 대안이 가능했다.

Inject half tempo (431 cases) or double tempo (190 cases) via mocked runtime.beats with status different. Pass the result of beat_advice to Estimate as evidence. All 621 cases returned half_double internally and suggested in the public summary. These deliberately conflicting inputs measure policy behavior only. They cannot estimate real conflict prevalence or beat accuracy.

runtime.beats에 절반(431건) 또는 두 배(190건) 템포와 different 상태를 주입하고 beat_advice 결과를 Estimate에 전달했다. 621건 모두 내부 상태는 half_double, 요약은 suggested였다. 의도적으로 충돌을 만든 정책 시험이므로 실제 충돌 빈도와 검출 정확도는 알 수 없다.

## Reproduction / 재현

```sh
PYTHONPATH=scripts python research/ballroom_conflict.py "$ballroom_root"
PYTHONPATH=scripts python research/label_tempo.py "$annotation_zip"
```

## GuitarSet pulse from note labels / 기타 음표 기반 템포

Use the [GuitarSet v1.1.0 annotation archive](real_model_validation.md).
Feed all per-string note_midi starts at unit weight to Preview 12's
pulse scorer and candidate selector, using its usual centered windows.
Check against the tempo annotation only after prediction. A hit means at
least one candidate within ±3%. No audio, onset detector or ML inference.

GuitarSet 주석 360개에서 줄별 음표 시작 62,476개에 같은 가중치를 주고
기존 분석 구간과 DSP 템포 판정 함수를 사용했다. 예측 후에만 주석 BPM과
비교했고 후보 중 하나라도 ±3% 이내이면 적중으로 셌다.
오디오 검출기와 모델은 실행하지 않았다.

| Part / 파트 | Single hit / 단일 적중 | Single miss / 단일 실패 | Pair hit / 두 후보 중 적중 | Pair miss / 두 후보 모두 실패 | Unknown / 보류 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Accompaniment / 반주 | 18 | 1 | 51 | 1 | 109 |
| Solo / 솔로 | 8 | 0 | 22 | 0 | 150 |

259 of 360 takes yielded no candidates even with annotated starts.
These results describe coverage under unit weights. Audio strengths and
extra instruments can change it. 주석 시각을 넣어도 360개 중 259개에서
후보가 없었다. 실제 강도와 다른 악기를 포함하면 결과가 달라질 수 있다.
