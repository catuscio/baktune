# Cross-mic resonance check / 근접 마이크 공진 대조

Source audit · 2026-12-20 · 소스 실험

Only `mic_balance.py` changed, SHA-256 prefixes `fed117f9` → `a7c33897`
with flux `17fee9a4`, envelope `7f700a29`, fusion `2eb00176`. Three mono
kick/snare/hat close mics at 44.1/48 kHz. The extra pass reuses the 24 ms
spectra. It checks missing bass, shell resonance or upper treble against
one louder witness across two measurements, including a channel-relative
level check. Correlation and lag variants cost extra transforms and missed
many leaks. The pass follows the model vote and skips independently supported,
editable and already suppressed markers. Demotions stay in detail and continue
to guard neighbours. No pack was active.

같은 FFT에서 저역·스네어 공진·고역 부족을 확인한다. 두 에너지 측정값에서
같은 상대 마이크가 우세해야 하며, 각 채널의 평소 크기로 보정한 뒤에도 차이가
있어야 한다. 킥·스네어·하이햇 모노 근접 마이크 3개, 44.1/48kHz 조건이다.
모델 투표 후 독립 근거가 있거나 편집 가능한 타격, 이미 제외한 타격은 보존한다.
상세 표시와 주변 보호는 유지한다. 실험에서는 모델을 켜지 않았다.

## Matched results / 동일 입력 결과

Four kits combined. One-to-one chronological matches by voice within ±20 ms,
before → after. A row counts the same MIDI schedules on four kits.

| Set / 구간 | Takes / 렌더 | TP / 정답 | FP / 오탐 |
|---|---:|---:|---:|
| tf · train fills |400|4,835 → 4,835|7,425 → 7,049|
| dev · train beats |116|13,848 → 13,848|5,246 → 5,034|
| test · alternate train beats |104|10,856 → 10,856|6,295 → 6,096|
| vf · validation fills |304|3,586 → 3,586|5,901 → 5,640|
| validation · beats |160|20,253 → 20,252|6,955 → 6,718|
| tf isolated control / 누설 제거 대조 |400|4,876 → 4,876|219 → 219|

Development used tf/dev. The alternate train partition had prior exploratory
measurements. Official validation reuses the kits and gave pooled F1
75.77 → 76.37%. Its single lost match was a soft DRS pedal marker 18.7 ms
before the pedal label and 3.4 ms after a snare. At ±5 ms no true match was
lost across the table. At ±50 ms the Crocell test also lost one snare match.
The loose assignments do not establish which source caused the marker.
Input, model-boundary and editable/proposed sample hashes agreed for every
pair. These are resynthesized schedules, with no inference of live accuracy.
For a 128 s in-memory fixture (32 copies of the three-mic unit fixture,
1,056 markers), median review CPU ms over 15 alternating repetitions was
28.4 → 28.9 at 44.1 kHz, 24.0 → 24.1 at 48 kHz. No file I/O in that timing.

개발용 tf/dev 외에 test는 이전 탐색 이력이 있는 학습 분할이다. 공식 검증
두 행의 합산 F1은 75.77 → 76.37%였다. 정답 손실 한 건은 약한 DRS 페달보다
18.7ms 빠르고 스네어보다 3.4ms 늦은 마커다. 표 전체에서 ±5ms 정답은 유지됐고
±50ms에서는 Crocell test의 스네어 한 건이 더 줄었다. 근접성만으로 실제 발음원을
확정할 수 없다. 입력·모델 전달 직전 자료·편집 자격 및 제안 좌표 해시는 쌍마다
일치했다. 네 키트로 동일 MIDI를 재합성했으므로 실제 녹음 성능과 구분해야 한다.
위 CPU 수치는 파일 접근을 제외한 128초 모의 입력의 15회 중앙값이다.

## Replay / 재현

Use [the existing kit and Groove MIDI credits and layout](kit_articulations.md).
For [DrumGizmo Aasimonster 2.1](https://drumgizmo.org/kits/Aasimonster/aasimonster2_1.zip)
(Deva, Chaot4 and DrumGizmo, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)),
apply the same evenly spaced numeric selection of up to five WAVs per stem
in [BANKS](kit_balance.py), flattened unchanged. The third closed hat stands
in for pedal. The probe verifies local hashes. Fills sort by SHA-256 of MIDI
ID and use 100 train or all 76 validation rows, up to 20 s of events each.

기존 자료는 위 출처와 구성을 따른다. Aasimonster 2.1은 BANKS의 각 악기에서
파일 번호 기준 최대 5개를 균등 간격으로 골라 한 폴더에 모은다. 세 번째 닫힌
햇을 페달 대용으로 썼다. 필인은 ID 해시순 학습 100개와 검증 76개를 사용했다.
아래 명령에서 키트·분할·경로를 바꾸고 누설 제거 대조에서는 양쪽에
`--isolated`를 더한다. Use a disposable home and local verified kits only.

```sh
d=$(mktemp -d)
export HOME="$d" PYTHONPATH="$PWD/scripts:$RESEARCH_DEPS"
set -- --kit drs --samples "$DRS" --more "$MORE" --midi "$GROOVE" --split dev
python research/transient.py "$@" --without-filter > "$d/base.json"
python research/transient.py "$@" --against "$d/base.json"
```
