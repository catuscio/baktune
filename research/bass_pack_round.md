# Optional bass timing / 선택형 베이스 타이밍

Local experiment against `c8f7e17` using the existing [Basic Pitch
pack](bass_pack.md), CPU ONNX execution, verified local weights, no pack
installation or user configuration changes. The actual pack supplies
review evidence only. This experiment modifies a separate list of markers.
기존 Basic Pitch 팩의 로컬 가중치를 검증하고 CPU로 평가했다. 설치 및 사용자
설정 변경은 없다. 실제 팩은 검토 근거만 제공한다. 실험에서는 별도 복사한
마커 목록만 바꿨다.

Freeze the final 14 FiloBass stems and all 17 IDMT takes, finger preset,
100 BPM without a guide, including other styles in IDMT. Run the same DSP
and optional evidence once per take. Match the pack's multiband-verified
points to DSP within 35 ms one-to-one. Keep both ends, gaps under 128 ms,
unmatched points and disagreements over 16 ms unchanged. Otherwise shift
the marker by one quarter of the difference, rounded to samples. Require
a higher ±5 ms F1 in both corpora without ±20 ms loss. Use chronological
one-to-one matching in seconds. Rounding annotations to frames first
as in [the placement study](bass_round.md) can change boundary matches.

FiloBass 마지막 14곡과 IDMT 17개 전부를 기준 악기 없이 100 BPM 핑거 설정으로
평가했다. IDMT에는 다른 주법도 포함된다. 각 녹음에서 동일한 DSP와 선택 팩을
한 번씩 실행했다. 다중 대역 검사를 거친 팩의 후보와 DSP 마커를 35 ms 이내
일대일 대응했다. 양 끝, 이웃 간격 128 ms 미만, 대응 없음, 차이 16 ms 초과는
유지했다. 나머지는 차이의 1/4을 샘플로 반올림해 반영했다. 두 자료에서 모두
±5 ms F1 상승과 ±20 ms F1 유지 이상을 요구했다. 초 단위 시간순 일대일
대응으로 채점해 먼저 프레임 반올림한 실험과 경계값이 다를 수 있다.

| Input / 입력 | DSP markers / 표식 | Supported / 대응 | Shifted / 이동 | F1 ±5 ms | F1 ±20 ms | Added matches / 정검출 증감 |
|---|---:|---:|---:|---:|---:|---:|
| FiloBass | 16,104 | 6,651 | 5,006 | 37.127→37.559% | 77.500→77.545% | +68 / +7 |
| IDMT | 1,001 | 613 | 461 | 20.215→20.523% | 64.751→65.059% | +3 / +3 |

The pack separately listed 150 and 5 review points, respectively 124 and
3 within ±20 ms. They do not enter the timing trial. Both aggregate gates
passed but IDMT gained only three matches. These are reused recordings.
No independent transfer, musical timing safety or audibility check.
Keep the actual pack review-only. The diagnostic wrapper also computes
extra matches, so ignore its CPU counters for production comparisons.
팩이 별도로 제시한 검토 지점은 각각 150개와 5개이며 ±20 ms 대응은 124개와
3개였다. 위치 실험에서는 제외했다. 두 자료의 합산 기준을 통과했으나 IDMT에서
늘어난 대응은 세 개뿐이다. 이전 실험과 같은 자료이며 독립 전이, 그루브 안전성,
실청은 확인하지 않았다. 실제 팩은 검토 전용으로 유지한다. 실험 중 추가 채점이
들어가므로 출력된 CPU 시간은 제품 비교에 쓰지 않는다.

## Reproduce / 재현

Use local ONNX Runtime 1.32.0 and mido, and the existing dataset and pack
cache. IDMT directory must contain `bass.zip`.
로컬 ONNX Runtime 1.32.0, mido, 기존 녹음 및 모델 캐시를 사용한다.
IDMT 경로는 `bass.zip`이 있는 폴더다.

```sh
PYTHONPATH=scripts:"$CACHE_ROOT/p13/deps":"$CACHE_ROOT/ad-study/deps" \
  .venv/bin/python -B research/bass_pack_round.py "$CACHE_ROOT" "$IDMT_DIR"
```
