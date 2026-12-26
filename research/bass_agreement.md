# Two-scale onset agreement / 두 시간척도의 베이스 어택

Local DSP trial against `582caa6`. Same [electric and separated bass
inputs](bass_reference.md) and [scheduled samples](bass_attack.md).
Use all 17 IDMT takes, all 48 FiloBass stems and 600 Fashionbass RR2+3
phrases at native rate, 100 BPM finger preset without a guide. No model
fit or activation. These sets have informed prior work. They do not
supply an independent physical attack reference.

로컬 DSP 실험으로 IDMT 17개, FiloBass 48곡, Fashionbass RR2+3 600구절을
원본 표본율로 분석했다. 기준 악기 없이 100 BPM 핑거 설정을 사용했다.
모델 학습이나 활성화는 없다. 이전 실험에도 썼고 실제 어택 시각을 독립적으로
확정할 수 있는 자료는 아니다.

## Frozen rule / 사전 규칙

Compare differences of adjacent sums over 0.25 and 1 ms half-windows
(centered Haar details) around each DSP marker. Bin power at roughly 1 ms.
Normalize by the larger of four times pre-attack power (−30 to −13 ms)
and 2% of body power (+3 to +20 ms). Require the body to exceed eight
times the floor. From −12 ms accumulate clipped log2 power ratios
(−1 to 1) above their running minimum. Use the first three net votes
and backtrack to their last minimum. Reject slow changes and require
both scales to place the rise on the same side within 2 ms. Move
halfway to their mean, capped at 4 ms. Keep gaps under 128 ms dry and
reuse the product slot, attack-class and neighbor checks. Recompute
eligibility. Require higher pooled ±5 ms F1 and no ±20 ms loss separately
on every corpus, using chronological one-to-one matching.

각 DSP 마커 양쪽에서 0.25 ms와 1 ms씩 인접 합의 차이(중심 정렬 Haar
세부 계수)를 구하고 약 1 ms마다 전력을 계산했다. 어택 이전 전력의 네
배와 본체 전력의 2% 중 큰 값으로 정규화했다. 본체 전력은 바닥값의 여덟
배를 넘어야 한다. −12 ms부터 전력비의 밑이 2인 로그를 −1~1 범위로
제한해 누적하고, 최솟값에서 3 이상 증가하면 직전 최솟값으로 돌아간다.
느린 변화는 제외한다. 두 시간척도 모두 같은 방향이고 2 ms 이내로
일치할 때만 평균까지 거리의 절반을 최대 4 ms 옮긴다. 이웃 간격 128 ms 미만은
그대로 두고 기존 박 위치, 어택 분류 및 인접 타격 검사를 거쳐 편집 가능 여부를
다시 계산한다. 자료별로 시간순 일대일 대응해 ±5 ms F1 상승과 ±20 ms
유지 이상을 요구했다.

## Paired outcomes / 대조 결과

| Input / 자료 | Changed / markers | F1 ±5 ms (%) | F1 ±20 ms (%) | Δ matches 5 / 20 |
|---|---:|---:|---:|---:|
| IDMT 17 | 492 / 1,001 | 20.2155→18.4710 | 64.7512→64.5459 | −17 / −2 |
| FiloBass 48 | 12,939 / 55,549 | 40.3471→40.8799 | 80.3426→80.3408 | +288 / −1 |
| Fashionbass 600 | 3,870 / 7,184 | 73.4844→78.4622 | 89.8498→89.8498 | +358 / 0 |

**Rejected.** Eligibility stayed unchanged across all 63,734 markers.
IDMT regressed on ten takes at ±5 ms and improved on five. The
FiloBass aggregate also hides an 80-match drop in the eight-stem
`holdout` subset. Schedule agreement and physical timing can diverge
([IDMT annotation audit](bass_attack.md)). No further tuning, planning,
rendering or listening claims. Research code reads whole waveforms.
합계 63,734개 마커에서 편집 가능 여부는 변하지 않았지만 채택을 보류했다.
IDMT의 ±5 ms 대응은 10곡에서 감소하고 5곡에서 증가했다. FiloBass의
8곡짜리 `holdout` 하위 그룹에서는 정검출이 80개 줄었다. IDMT 주석
일정과 물리적 어택 시각이 다를 수 있다. 추가 조정이나 이동 계획, 렌더링,
청취 검증은 하지 않았다. 연구 코드는 전체 파형을 읽는다.

## Replay / 재현

Use the [same local cache](bass_round.md) and mido. 이전 실험과 같은
로컬 자료와 mido를 사용한다.

```sh
PYTHONPATH=scripts:"$CACHE_ROOT/p13/deps" .venv/bin/python -B \
  research/bass_agreement.py "$CACHE_ROOT" "$IDMT_DIR" --workers 4
```
