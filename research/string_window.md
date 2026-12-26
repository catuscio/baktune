# String analysis windows / 현악기 구간 분석

Source experiment, SHA-256 prefixes for `performance_analysis.py`
a9f27a4d → 5a7a9543 and `core/bass_contact.py` fee28511 → 7f850d33.
The 5 ms RMS blocks used to restart at each requested passage. A 1 ms
change can put the loudest block on the other side of the 30 ms attack
limit and change both edit eligibility and the bass contact check. Use
song-aligned blocks in both checks. The first block uses less than 5 ms
of existing left context. Reads, requested marker bounds and the exclusive
end are unchanged. Drop the final incomplete block as in a full pass.

개발 소스에서 구간 시작을 1ms 바꾸면 5ms 음량 블록의 최댓값이 어택
기준 30ms를 넘어 편집 가능 여부와 베이스 접촉 시각 판정이 바뀌었다.
두 검사 모두 곡 시작 기준으로 블록을 고정했다. 첫 블록은 기존 왼쪽
문맥 중 5ms 미만을 재사용한다. 읽기 범위와 마커 허용 범위는 그대로이며
끝 샘플은 제외한다. 전체 분석처럼 마지막 불완전 블록은 버린다.

## Paired check / 쌍대 검사

[14 FiloBass double bass stems](bass_change.md),
44.1 kHz, finger preset, 100 BPM, no grid, model or reference. Compare
each run with its own full pass by **exact absolute sample**, excluding
the first 13 s to skip the initial streaming chunk. The same 15,665 full
markers, body origins and edit flags after that cutoff were reproduced.
더블베이스 14곡을 핑거 설정으로 분석했다. 그리드·모델·기준 악기 없이
각 버전의 전체 분석과 구간 분석에서 절대 샘플이 일치하는 마커만 짝지었다.
첫 처리 블록을 피해 13초 이후를 집계했다. 이 구간의 전체 분석 마커
15,665개와 정밀화 전 시각, 편집 가능 여부는 두 버전에서 동일했다.

| Start / 시작 (samples) | Version / 버전 | Exact pairs / 일치 | Eligibility flips / 판정 반전 |
|---:|---|---:|---:|
| 44 | Prior / 이전 | 15,542 | 1,272 |
| 440 | Prior control / 이전 대조 | 15,653 | 0 |
| 44 | Aligned / 고정 | 15,664 | 0 |

All 1,272 flips (628 added, 644 removed) coincide with crossing the
slow-attack threshold when replaying the RMS phases on fixed markers.
One unmatched body remains. Chunk context, local maximum levels and
neighbor availability can still change. This checks repeatability on
reused material, not label accuracy, listening quality or edit approval.

1,272건(가능 전환 628건, 불가 전환 644건)은 마커를 고정하고 음량
블록의 시작만 달리해도 모두 어택 기준을 넘나들었다. 검출 시각 자체가
다른 1건은 남았다. 블록별 문맥, 구간 최대 음량, 이웃 음은 달라질 수
있다. 기존 자료의 재현성 검사이며 주석 정확도나 청취 평가, 편집 승인을
의미하지 않는다.

## Reproduce / 재현

Use the local FINAL WAV directory from [bass_change](bass_change.md) as
`FILO_FINAL`. Run under each source version. 각 버전에서 기존 FINAL WAV
폴더를 지정한다. 합성 검사는 기타·베이스와 읽기 경계도 확인한다.

```sh
export PYTHONPATH=scripts:research
python -B -m unittest test_string_window
python -B - <<'PY'
import os
from pathlib import Path
from bass_change import FINAL
from performance_analysis import _measure, _measurements
from studio import audio_io

def measure(path, start):
    n = audio_io.info(path).frames
    data = _measure(path, 100, None, "bass", "finger", start=start, origins={})
    rows, _ = _measurements(data, [], "bass", 44100, n, 100, None, n,
                            start=start, style="finger")
    return {p: row["editable"] for p, row in zip(data[0], rows, strict=True)
            if p > 13 * 44100}

counts = {44: [0, 0], 440: [0, 0]}
for name in FINAL:
    path = Path(os.environ["FILO_FINAL"]) / (name + ".wav")
    full = measure(path, 0)
    for start, result in counts.items():
        part = measure(path, start)
        common = full.keys() & part.keys()
        result[0] += len(common)
        result[1] += sum(full[p] != part[p] for p in common)
print(counts)
PY
```
