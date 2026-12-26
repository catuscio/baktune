# Guitar timing on matched PCM / 같은 녹음으로 비교한 기타 타이밍

2026-12-26 · Local source `d9c814b`. Use the [AG-PT-set credits,
license, manifest and split](precise_guitar.md) and combine `test` and
`test-rest` (players 1, 3, 8, 10). Verify each recording's SHA-256.
Keep the original exclusion of one known hash mismatch. Earlier experiments
used these same players. This is a repeated test with no new tuning or
optional models. No recordings or upstream Lua sources are redistributed.

AG-PT-set 기존 평가 그룹 두 개를 합쳤다. 연주자 ID는 1, 3, 8, 10이다.
알려진 해시 불일치 한 건을 기존과 똑같이 제외하고 녹음별 SHA-256을 확인했다.
앞선 실험에서 평가한 연주자들이며 추가 조정이나 선택 팩 없이 다시 측정했다.
녹음과 외부 Lua 소스는 배포하지 않는다.

Convert to mono 22,050 Hz PCM24 once per clip. Re-read those samples for
the pinned [MK Slicer 3.22](mkslicer.md) gate with level adaptation and
fixed fallback thresholds, and the balanced [ReaBeatDetective](reabeat.md)
core. Feed the same bytes to the BakTune picked-guitar DSP at 100 BPM.
The common rate follows ReaBeatDetective and bypasses MK's host rate
clamp. The MK host FFT and filters are excluded. Compare original
annotation times with sorted markers chronologically one-to-one per
recording. Pool counts before F1. Primary tolerance ±5 ms, secondary
±20 ms. This tests onset detection on four techniques. DAW integration,
editing quality and end-to-end product rankings remain untested.

각 파일을 모노 22,050 Hz PCM24로 한 번 변환한 뒤 같은 샘플을 MK Slicer
3.22의 레벨 적응 및 고정 기준 게이트, ReaBeatDetective 기본 균형 설정,
박튠 100 BPM 피킹 기타 DSP에 입력했다. 공통 표본율은 ReaBeatDetective에
맞췄으며 MK의 호스트 표본율 제한과 FFT 및 필터 처리는 제외했다. 파일별로
원래 주석과 검출점을 시간순으로 일대일 대응한 뒤 전체 건수로 F1을 계산했다.
주 지표는 ±5 ms, 보조 지표는 ±20 ms다. 네 주법의 시작점 검출 실험이며 DAW
통합이나 편집 음질, 제품 전체 순위를 평가하지 않았다.

## Results / 결과

335 recordings, 13,835 labels. Ordered SHA-256 of concatenated binary
per-file SHA-256 digests for the common WAVs, in split order / 335개
녹음과 정답 13,835개. 변환한 WAV별 해시 바이트를 평가 순서로 이어 붙인
SHA-256은 `a6be45fca5e0ed1c5e6af944111d6346076815c24bf538cd60584c98d0ad7e00`이다.

| Core / 검출기 | Markers / 검출 | TP ±5 ms | F1 ±5 ms | F1 ±20 ms |
|---|---:|---:|---:|---:|
| BakTune | 14,948 | 13,718 | 95.320% | 95.834% |
| MK adapted / 적응 | 16,050 | 12,994 | 86.960% | 89.510% |
| MK fixed / 고정 | 6,965 | 4,989 | 47.971% | 60.288% |
| ReaBeatDetective | 14,353 | 11,697 | 82.993% | 95.260% |

| ±5 ms F1 (%) | Files / 파일 | BakTune | MK adapted | MK fixed | ReaBeatDetective |
|---|---:|---:|---:|---:|---:|
| Bridge / 브리지 | 84 | 94.768 | 73.859 | 50.722 | 83.072 |
| Harmonic / 하모닉스 | 84 | 95.070 | 93.618 | 15.452 | 85.950 |
| Muted / 뮤트 | 84 | 97.637 | 94.888 | 50.722 | 85.180 |
| Soundhole / 사운드홀 | 83 | 93.719 | 92.569 | 51.911 | 79.532 |
| ID 1 | 168 | 93.792 | 85.447 | 48.580 | 84.214 |
| ID 3 | 72 | 97.546 | 88.310 | 73.603 | 89.238 |
| ID 8 | 24 | 96.725 | 85.523 | 26.380 | 81.122 |
| ID 10 | 71 | 95.973 | 88.475 | 10.380 | 74.942 |

BakTune led every technique and player at ±5 ms but produced 1,230
unmatched markers. At ±20 ms ReaBeatDetective led on bridge and muted
clips, and level-adapted MK led at the soundhole. The split is unbalanced.
ID 1 supplied 6,671 of the labels, ID 8 just 192.

±5 ms에서는 모든 주법과 각 연주자별로 박튠의 F1이 가장 높았으며 대응되지
않은 마커는 1,230개였다. ±20 ms에서 브리지와 뮤트는 ReaBeatDetective,
사운드홀은 적응형 MK가 가장 높았다. 연주자 1번의 정답은 6,671개, 8번은
192개로 자료량이 고르지 않다.

## Replay / 재현

Use Lua 5.5.1 and Python 3.12 with project dependencies. The dataset root
contains both CSV files and `audio.zip`. The runner batches submissions
to limit queued PCM. Score output gives group, detector, file count,
labels, markers, matches at 5 and 20 ms, then F1 (%) at those tolerances.
Lua 5.5.1과 프로젝트 의존성을 설치한 Python 3.12를 사용한다. 자료 폴더에는
CSV 두 개와 `audio.zip`을 둔다. 메모리 절약을 위해 입력을 묶어서 처리한다.
출력은 그룹, 검출기, 파일 수, 정답 수, 검출 수, 5·20 ms 대응 수와 F1(%) 순이다.

```sh
PYTHONPATH=scripts python -B research/guitar_compare.py "$AG_PT" \
  --mkslicer "$MKSLICER_LUA" --reabeat "$REABEAT_LUA" --workers 4
```
