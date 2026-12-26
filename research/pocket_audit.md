# Groove and onset audit · 그루브와 어택 검증

2026-12-20 · Preview 12 source e955d16 · Research only / 연구용

Use the [GMD archive and mido environment](groove_transfer.md) and the
[IDMT development cache](strings_transfer.md). Both flags are optional.
두 옵션을 생략하면 합성 패턴과 BPM 상태만 검사한다.

```sh
export PYTHONPATH=scripts
python research/pocket_audit.py --midi "$midi_zip" --idmt "$IDMT_ROOT"
python research/strings_styles.py "$IDMT_ROOT"
python research/timing_comparison.py
python research/kit_transfer.py --split dev
python research/kit_transfer.py --split dev --soft
```

## Timing / 타이밍

At 120 BPM over four bars, constant +12, alternating 0/+20 and +15/−15 ms
produced 0, 8 and 16 moves with or without grid-aligned references.
Encoding beat in the subdivision key produced zero in each case. Adding
30 ms to hit nine moved only that hit by −18 ms with the experimental key.
Mocked single-candidate Estimate summaries retained suggested 120 for
agree, half_double and different. This checks serialization only.

120 BPM 4마디에서 기준 악기 유무와 무관하게 세 패턴의 제안은 0·8·16건이었다.
박 위치를 구분하면 모두 0건이고 아홉 번째 타격만 30ms 늦추면 그 타격만
18ms 앞당겼다. BPM 상태 출력 시험에서는 일치·배속 충돌·불일치 모두 120을 추천했다.

Google Groove MIDI v1.0.0, 40 test evaluation performances, first 20 s,
2,637 kick/snare events. Predict nearest-sixteenth offsets from other notes
of the same instrument within each performance. Use metadata BPM and
MIDI time zero. Fallback uses subdivision when fewer than four events share
the bar position. Pool absolute residuals across notes.

| Group / 그룹 | Mean / 평균 ms | Median / 중앙값 ms |
| --- | ---: | ---: |
| Subdivision / 세부 박 | 18.777 | 13.085 |
| Bar position / 마디 내 위치 | 18.000 | 12.684 |
| Count fallback / 표본 부족 시 세부 박 | 17.895 | 12.683 |

평가 연주 40개의 첫 20초에서 킥·스네어 2,637타를 분석했다. MIDI 시작과
표기 BPM 기준 16분음표 편차를 같은 연주의 다른 동종 타격으로 예측했다.
같은 마디 위치가 본인 포함 4건 미만이면 세부 박으로 묶었다.
This exploratory test split is now exposed. Residuals can include swing,
triplets and drift. They measure predictability, not editing preference.
이미 살펴본 평가 자료이며 셔플·셋잇단음·템포 변화도 잔차에 포함된다.
보정 선호나 음질을 판단하려면 별도 연주와 청취 평가가 필요하다.

## Audio / 오디오

IDMT finger preset across 17 takes and 948 labels yielded F1 19.81/39.61/79.02%
at ±5/10/30 ms. Among 770 chronological pairs within 30 ms, signed errors
(detection minus annotation) had p10/50/90 of −17.24/+1.90/+20.50 ms.
The six-mic standard development set produced 720 TP, 442 FP and zero FN
at ±5 ms. Of 436 markers on absent voices, 26 were editable. Soft cases
gave 781 TP, 184 FP, 29 FN and 2 editable spill markers out of 167.

IDMT 베이스 17개에서 ±5/10/30ms F1은 19.81/39.61/79.02%였다.
30ms 이내 770쌍의 검출 시점에서 주석을 뺀 값은 10·50·90백분위가
−17.24/+1.90/+20.50ms였다. 합성 6마이크 개발 세트에서 해당 악기가
쉬는 구간의 마커 중 편집 가능한 수는 표준 26/436개, 약한 타격 2/167개였다.
실제 마이크 녹음에서의 블리드 오검출률은 아직 확인하지 않았다.

## Additional sources / 추가 수집 후보

- [MDB Drums audit](mdb_audit.md) / 드럼 주석 정밀도
- [FiloBass audit](bass_sources.md) / 더블베이스 연주 시각
- [Ballroom and GuitarSet](beat_sources.md) / 배속 충돌과 템포 후보
- [ENST-Drums](https://zenodo.org/records/21506051) for microphone spill / 마이크 간 유입
- [IDMT-SMT-Bass](https://zenodo.org/records/7188892) for technique coverage / 주법별 범위

Check access terms, overlap and label provenance before use.
사용 전 이용 조건과 기존 자료 중복, 주석 생성 방식을 확인한다.
