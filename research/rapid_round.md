# Linked repeat rescue / 연타 복원 실험

Local source audit, 2026-12-26, `c8f7e17`. Reuse both
[Wilkinson Audio banks and credits](snare_next.md) and all
[constructed schedules](snare_bank.py) including single strokes and
grooves. These acoustic hits are mixed at synthetic times. No new
recording, natural performance annotation or listening test.

로컬 소스 평가다. 기존 Wilkinson Audio 스네어 두 종류의 실녹음 타격을
합성 일정에 따라 배치했다. 단타와 그루브도 전체 결과에 포함한다.
새 녹음, 자연 연주 주석, 청취 결과는 없다.

All mono detectors receive the same first top microphone at 22.05 kHz
PCM16. Compare normal BakTune markers, enabled [ReaBeat](reabeat.py)
0.9.1 detector output and the [MK Slicer](mkslicer.py) 3.22 default gate
in the local Lua harness. These are pinned detector cores, without DAW
UI, manual adjustment or the full host signal path. Match once within
±5 ms of the first top mic's 10% sample peak crossing per unmixed hit.

모노 비교는 같은 상단 마이크의 22.05 kHz PCM16으로 진행했다. 로컬 Lua에서
실행한 고정 버전의 검출부만 비교했다. DAW 전체 처리나 수동 조절은 포함하지
않는다. 개별 원음이 최댓값의 10%를 처음 넘은 위치에서 ±5 ms 일대일 대응한다.

Separate rescue arm uses **two additional mics**. Add a second-top
marker only 14–112 ms after a main marker, at least 14 ms from any
accepted marker, with exactly one bottom witness within ±2 ms.
Freeze before scoring. Require more matches with no extra false
positives on either drum. No changes to edit eligibility.

복원 후보는 **추가 마이크 두 개**를 쓴다. 첫 상단 마커 뒤 14~112 ms,
기존 마커와 14 ms 이상 떨어진 두 번째 상단 후보에서 하단 근거가
±2 ms에 정확히 하나일 때만 추가한다. 두 악기 모두 오검출 증가 없이
정검출이 늘어야 한다. 편집 가능 여부는 바꾸지 않는다.

## Results / 결과

500 clips, 2,020 hits. Cells show TP / FP. Ghost pairs include the loud
first stroke. Soft counts include all soft tags across the entire set.
500개 클립, 총 2,020타. 표는 정검출 / 오검출이다. 고스트 쌍에는 강한
첫 타가 포함된다. 약음 열은 전체 클립 중 약음 표식의 정검출 수다.

| Method | All | F1 | Flam (240) | Ghost pairs (240) | Roll (800) | Soft TP (680) |
|---|---:|---:|---:|---:|---:|---:|
| BakTune | 1646 / 62 | 88.30% | 236 / 0 | 149 / 9 | 605 / 9 | 341 |
| MK Slicer | 1587 / 87 | 85.92% | 192 / 12 | 143 / 23 | 519 / 23 | 372 |
| ReaBeat | 997 / 211 | 61.77% | 159 / 4 | 128 / 19 | 167 / 26 | 155 |
| BakTune + two mics | 1660 / 64 | 88.68% | 236 / 0 | 152 / 9 | 610 / 11 | 354 |

BakTune had the highest mono F1 here. MK Slicer matched more soft
hits. Reject the extra-mic variant. Drum 0 gained seven matches
at 21 FP. Drum 1 gained seven but FP rose from 41 to 43 in rolls.
This comparison does not establish general product rankings.

이 조건에서 모노 F1은 박튠이 가장 높았고 약음 정검출은 MK Slicer가
더 많았다. 복원 실험은 두 스네어 모두 7타씩 추가로 검출했다. 첫 악기는
오검출 21건을 유지했지만 둘째 악기의 롤에서 오검출이 2건 늘어 전체
41건에서 43건으로 증가했다. 복원 후보는 보류한다. 제품 일반 순위를
뜻하지 않는다.

## Reproduce / 재현

```sh
for d in 0 1; do
  PYTHONPATH=scripts python research/rapid_round.py "$NAKED" --drum "$d" \
    --reabeat "$REABEAT_LUA" --mkslicer "$MKSLICER_LUA"
done
```

SHA-256 prefixes of the three PCM streams in clip order / 입력 해시 앞자리
`d5f7a8d42bd4`, `515c712062c8`.
