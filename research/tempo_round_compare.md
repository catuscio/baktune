# Matched tempo comparison / 동일 구간 BPM 비교

2026-12-26 · Local source `c8f7e17` plus [decoder optimization](beat_round.md).
[GuitarSet and comparator protocol](tempo_reference.md), official mono
microphone entries 181–360, batches 3, 4 and 5. Center up to 16 seconds
at 44.1 kHz. Fresh external and DSP runs produced identical concatenated
PCM SHA-256 prefixes `013136e9854a1db0`. Replay [paired logits](beat_ensemble.md)
for the same batches and cuts after checking rate, duration, BPM and
all beat and bar labels. The pack row scores raw decoder output before
app conflict checks. These recordings were previously studied.

공식 GuitarSet 모노 마이크 181~360번의 중앙 최대 16초를 썼다.
외부 추적기와 기본 DSP가 읽은 PCM의 해시가 일치했다. 팩은 같은
구간에서 저장한 출력을 사용하고 길이, 샘플률, BPM과 박·첫 박 주석을
대조했다. 팩 수치는 앱의 충돌 검사 전 결과다. 기존 연구에 쓴 녹음이다.

| Method / 방식 | Single offers / 단일 제안 | Strict / ±3% | Half or double allowed / 배속 허용 |
|---|---:|---:|---:|
| aubio 0.4.9 | 180 | 88 | 104 |
| librosa 0.11.0 | 180 | 94 | 108 |
| BakTune DSP | 2 | 2 | 2 |
| Optional Ensemble / 선택 앙상블 | 180 | 135 | 156 |
| Exploratory overlap / 실험 교집합 | 101 | 84 | 97 |

Primary metric is strict hits out of 180. The DSP also offered pairs
on 104 clips, 103 containing the answer, and withheld 74. After the
main run, selecting a unique DSP candidate within 3% of Ensemble gave
17 incorrect offers. Keep this rule experimental. No product changes
or claim of general superiority.

주 지표는 180건 중 엄격 적중 수다. 기본 DSP는 추가로 두 후보를
104건 제시했고 103건에서 정답을 포함했다. 74건은 보류했다. 사후
실험에서 앙상블과 3% 이내로 일치하는 유일한 DSP 후보를 쓰면 17건이
틀렸다. 제품에는 반영하지 않았고 다른 장르로 일반화할 수 없다.

Use the external environment linked above. 각 ZIP은 해당 묶음 또는 전체 ZIP이다.

```sh
export OPENBLAS_NUM_THREADS=1 PYTHONPATH=scripts
set -- research/tempo_round_compare.py "$jams" "$zip3" "$zip4" "$zip5"
"$py" "$@" --external
.venv/bin/python "$@" --pair "$small3" "$full3" --pair "$small4" "$full4" --pair "$small5" "$full5"
```
