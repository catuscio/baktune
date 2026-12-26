# Bass onset comparison / 베이스 검출 비교

2026-12-26 · Source `d9c814b`. Local [IDMT and FiloBass inputs and
attribution](bass_reference.md). Include all 17 IDMT recordings, also
report the seven marked finger style (FS). For the [last 14 FiloBass
stems](bass_change.py), both Lua adapters cap inputs at 300 seconds.
Use the same fixed 120–180 second window in each longer stem. Average
channels and convert each input once to mono 22,050 Hz PCM24. Run BakTune
DSP using the finger preset at 100 BPM, [MK Slicer 3.22](mkslicer.md)
level-adapted gate and [ReaBeatDetective](reabeat.md) balanced core.
Match chronologically one-to-one within each clip, then pool counts.
Primary ±5 ms F1, secondary ±20 and ±50 ms. No tuning, model downloads,
editing, host effects or listening tests.

IDMT 17개 전체를 평가하고 핑거 주법(FS) 7개도 별도로 집계했다. Lua 어댑터의
입력 상한이 300초여서 더 긴 FiloBass 마지막 14곡은 모두 120초부터 180초
전까지로 고정했다. 채널 평균을 모노 22,050 Hz PCM24로 한 번 변환한 뒤
박튠 100 BPM 핑거 설정, MK Slicer 3.22 적응형 게이트, ReaBeatDetective
기본 균형 코어를 비교했다. 파일별로 시간순 일대일 대응한 뒤 합산했다.
주 지표는 ±5 ms F1이며 ±20·50 ms도 제시한다. 별도 조정, 모델 다운로드,
편집, 호스트 효과 또는 청취 시험은 없었다.

| Set / 자료 | Core / 검출기 | Labels | Markers | TP ±5 | F1 ±5 (%) | ±20 | ±50 ms |
|---|---|---:|---:|---:|---:|---:|---:|
| IDMT 17 | BakTune | 948 | 1004 | 195 | 19.980 | 64.549 | 92.520 |
| | MK | 948 | 3077 | 196 | 9.739 | 30.311 | 45.814 |
| | ReaBeatDetective | 948 | 225 | 33 | 5.627 | 22.336 | 35.124 |
| IDMT FS 7 | BakTune | 408 | 447 | 73 | 17.076 | 61.520 | 90.526 |
| | MK | 408 | 1501 | 79 | 8.277 | 25.982 | 41.278 |
| | ReaBeatDetective | 408 | 67 | 10 | 4.211 | 14.737 | 23.158 |
| FiloBass 14 | BakTune | 2604 | 2745 | 996 | 37.241 | 77.547 | 87.755 |
| | MK | 2604 | 3138 | 838 | 29.188 | 67.224 | 77.151 |
| | ReaBeatDetective | 2604 | 771 | 153 | 9.067 | 30.815 | 42.074 |

## Limits / 한계

BakTune's IDMT F1 advantage includes fewer excess detections. MK got
one more tight match overall. The [IDMT score audit](bass_attack.md)
places 869/948 annotated starts within 0.25 ms of the written schedule.
FiloBass uses source separation and realigned MIDI. Neither reference
establishes 5 ms physical attack precision. Players and material recur
across earlier experiments. A minute of separated double bass may not
represent electric bass, a full song or new performers. The shared rate
bypasses MK's host clamp. These results compare cores under these settings
only and cannot establish a product ranking.

IDMT에서 박튠의 F1이 높은 이유 중 하나는 초과 검출이 적다는 점이다. ±5 ms
정검출 수는 MK가 한 개 많았다. 기존 검사에서 IDMT 주석 948개 중 869개가
악보 일정과 0.25 ms 이내로 일치했다. FiloBass는 음원 분리와 재정렬된 MIDI를
사용한다. 두 자료 모두 실제 어택과 5 ms 단위로 일치한다고 보장할 수 없다.
기존 실험과 연주자·자료가 겹친다. 분리한 더블베이스 1분 구간의 결과가 일렉트릭
베이스, 전체 곡 또는 다른 연주자에게 그대로 적용되지는 않는다. 공통 표본율은
MK 호스트 제한을 우회한다. 해당 설정의 코어 비교로 제품 순위를 판단할 수 없다.

## Replay / 재현

Use the local Lua files under `p13` and the FiloBass cache under
`bass-change/last`. IDMT directory contains `bass.zip`. Output includes
SHA-256 of concatenated binary WAV digests in input order. IDMT 17
`63023ba7a4d0`, FS `db0e89b4bedd`, FiloBass `e921d7e5ed16` (prefixes).
로컬 Lua 파일과 기존 FiloBass 캐시를 사용한다. IDMT 경로에는 `bass.zip`을 둔다.
위 값은 순서대로 연결한 WAV 해시 바이트의 SHA-256 앞자리다.

```sh
PYTHONPATH=scripts:"$CACHE_ROOT/p13/deps" .venv/bin/python -B \
  research/bass_compare_round.py "$CACHE_ROOT" "$IDMT_DIR" --workers 4
```
