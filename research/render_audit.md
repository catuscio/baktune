# Short mono cancellations · 짧은 모노 합산 상쇄

Local source study. SHA-256 prefixes for phase_windows are f89c1ce5 before
and 54f59e27 after. Other fixed modules were performance_quality 30731a02,
decay_context 330f78ea, core/join_review fec60f54, core/audio 538c0bf2
and adaptive_joins 10c7f013. The [audit](render_audit.py) generates
all its audio in memory. No user audio, models or listening judgments.

로컬 소스 실험이다. 위에 변경 전후 해시와 고정한 모듈을 기록했다.
[검증 코드](render_audit.py)는 메모리에서 오디오를 합성한다. 개인 녹음과 모델은
사용하지 않았으며 청감 판단은 하지 않았다.

## Failure and decision · 재현과 결정

A 5 ms translation can reverse a shared 900 Hz component while leaving
an opposing 1,600 Hz component intact. Each individual channel can retain
energy as the mono sum drops. In the middle half of 13, 19 and 25 ms
linear-sum fades the summed power fell 6.50–6.85 dB against the quieter
dry arm. The 60/100 ms band windows and independent 12/60 ms channel
decay checks passed all 36 renders. Their edit maps were correct.

5ms 이동으로 두 마이크의 공통 900Hz 성분은 부호가 바뀌고 좌우가 반대인
1,600Hz 성분은 남을 수 있다. 채널별 에너지가 유지돼도 합산하면 상쇄된다.
13·19·25ms linear_sum 페이드 중앙 절반의 합산 에너지는 두 원음 중 작은
쪽보다도 6.50~6.85dB 줄었다. 기존 60/100ms 대역 검사와 12/60ms 채널별
잔향 검사는 36개 모두 통과시켰다. 편집 지도 자체는 정확했다.

The default [phase check](../scripts/phase_windows.py) now adds the
full-band middle half for a changed delay when this interval lasts
at least 5 and less than 30 ms. For each pair define S as mean square
of the sum and R as S divided by the sum of separate mean squares.
Test both source arms independently. Require every channel in both
arms and output above −65 dBFS and both original R values at least 0.5.
Only warn if S falls by at least 6 dB and R by at least 3 dB versus
each arm. The reported change is the R loss relative to the smaller
original R. Common attenuation alone cannot trigger it. Explicit
phase_bands retain their requested bands. The original weak and
incomplete counts remain long-window diagnostics.

[기본 위상 검사](../scripts/phase_windows.py)는 지연이 달라지고 중앙 절반이
5ms 이상 30ms 미만일 때 해당 구간의 전 대역도 확인한다. 채널 쌍의 합산
평균제곱을 S, S를 채널별 평균제곱의 합으로 나눈 값을 R로 둔다. 양쪽
원음과 출력의 두 채널이 모두 −65dBFS를 넘고 양쪽 원음의 R이 모두 0.5
이상이어야 한다. 두 원음 각각보다 S가 6dB 이상, R이 3dB 이상 하락할
때만 경고한다. 보고값은 원래 두 R 중 작은 쪽과 비교한 R 변화다. 공통
감쇠만으로는 발동하지 않는다. phase_bands 지정 시 기존 요청 대역만
측정한다. weak와 incomplete는 기존 긴 구간의 진단을 유지한다.

## Controls · 대조군

| Intervention / 조건 | Cases | Before → after / 전후 |
| --- | ---: | --- |
| Short summed loss, 2 and 4 channels / 짧은 합산 상쇄 | 36 | phase 0 → 36 |
| Single-channel cancellation / 단일 채널 상쇄 | 18 | decay + tail 18 → 18 |
| Long pair cancellation / 긴 상쇄 | 6 | phase + decay 6 → 6 |
| Previously opposed, clean or smooth 12-channel decay / 기존 상쇄·정상·12채널 자연 감쇠 | 54 | PASS 54 → 54 |
| Exact inversion, silence, weak or incomplete / 역상·무음·미약·불완전 | 72 | UNKNOWN 72 → 72 |
| In-phase power fade, headroom / 동상 증폭 여유 있음 | 18 | PASS 18 → 18 |
| New full-scale samples / 새 최대 레벨 초과 | 18 | peak 18 → 18 |
| Perturbed losses / 무작위 상쇄 | 144 | phase 0 → 144, any REVIEW 12 → 144 |
| Paired controls within 0.2 dB / 0.2dB 이내 짝 대조군 | 144 | REVIEW 0 → 0 |

The last two rows were generated after freezing the condition, seeds
581062–581205. Vary delay sign and magnitude (3–9 ms), fade (14–29 ms),
harmonics, phase, decay and noise. Verify the first fade's actual summed
power against both dry arms, then score whether the two-fade map requests
review. These are variations of one failure mechanism. They cannot estimate
the rate in recordings. A common gain of 2.33–2.36 dB below overload still
passes. A pair sum can differ from the intended monitor mix. No inference
about audible quality follows from a pass.

마지막 두 행은 조건을 고정하고 시드 581062~581205로 만들었다. 지연 방향과
크기(3~9ms), 페이드(14~29ms), 배음, 위상, 감쇠와 잡음을 바꿨다. 첫
페이드의 실제 합산 에너지를 양쪽 원음과 비교하고 두 페이드가 담긴 지도
단위로 경고를 집계했다. 한 원인의 변형이므로 녹음에서의 발생률은 추정할
수 없다. 과부하 전 동상 증폭 2.33~2.36dB는 여전히 통과했다. 채널 쌍의
합은 실제 모니터 믹스와 다를 수 있다. 통과만으로 청취 품질을 판단할 수 없다.

## Integrity and delivery · 무결성과 전달

At 22.05/32/44.1/48/96/192 kHz, cross 1/2/9 channels, float32/64 and
three curves. All 108 clean renders were repeatable including noncontiguous
input. Independent sample checks rejected all 1,188 deliberate changes
across eleven classes, including a quiet fade perturbation, sample changes
outside fades, polarity inversion, nonfinite output and wrong displacement.
All 108 PCM24 and 108 FLOAT WAV round trips matched the intended encoding
including odd payload padding and signed float zero. In twelve separate
maps, one hit repeated while another vanished. The total attack count was
unchanged. Both supplied markers and automatic detection flagged each
skip and repeat.

6개 표본율, 1·2·9채널, float32/64, 세 곡선의 조합으로 비연속 배열을
포함한 정상 렌더 108개를 재현했다. 약한 채널 페이드, 페이드 밖 표본,
극성, 비유한 값, 이동량 등 11종의 변조 1,188건을 모두 차단했다.
PCM24와 FLOAT WAV 각 108건도 홀수 바이트 패딩과 부호 있는 부동소수점
0을 포함해 기대한 인코딩과 같았다. 별도 12개 지도에서는 한 타격을
반복하고 다른 하나를 없애 총 타격 수가 유지됐다. 제공한 시각과 자동
검출 모두에서 누락과 중복을 각각 12건 전부 표시했다.

[Regression tests](../scripts/test_render_audit.py) exercise player data,
a synthetic saved choice for A or B, delivery of the selected B, and
independent dry WAV inspection with phase_windows enabled. The existing
phase warning reaches B and A remains unchanged. No approval, storage
or delivery format changed. The advisory can affect automatic selection
of a safer alternative. It cannot choose a take for a musician.

[회귀 테스트](../scripts/test_render_audit.py)는 플레이어 데이터, 합성 A·B
선택 기록, B 전달과 독립적인 dry WAV 재검사를 확인한다. 기존 phase 표시가
B에 전달되고 원본 A에는 편집이 없다. 승인·저장·전달 형식은 그대로다.
경고는 자동 후보 선택에 영향을 줄 수 있다. 연주자의 선택을 대신하지 않는다.

## Reproduction · 재현

```sh
export PYTHONPATH=scripts
python -B research/render_audit.py
python -B -m unittest test_render_audit test_phase_windows test_decay_context \
  test_performance_quality test_join_review test_channel_evidence test_delivery test_adaptive_joins
for split in dev test confirm; do
  python -B research/joins_transfer.py --split "$split"
done
python -B research/joins_recordings.py "$AG" "$MDB" "$F"
```

Run with each source snapshot. The separate [synthetic transfer](joins_transfer.py)
(72/288/288) and [cached recording check](joins_recordings.py) (350) gave
identical input hashes and aggregate results except time before and after
the phase change. Compare on the same adaptive_joins revision. Older
placement results differ even on mono. No additional downloads.
For a timing check, alternate the two phase implementations on the same
48 kHz natural-decay signal with a 25 ms fade. Repeat its 12 channels and
slice to the desired count. After two warmups, 20-run median check_joins
times on macOS arm64 were 11.95→11.65 ms for two channels, 21.07→21.15
for twelve and 37.65→37.73 for twenty-four. These differences include
scheduling noise.

같은 adaptive_joins 버전에서 위상 모듈만 바꿔 비교한다. 별도 합성
72·288·288건과 기존 캐시 녹음 검사 350건은 입력 해시와 시간 외 집계가
같았다. 이전 배치 알고리즘 결과는 모노에서도 차이가 있다. 추가로 내려받은
자료는 없다. 비용은 48kHz 자연 감쇠 신호와 25ms 페이드를 쓰고 12채널을
반복해 필요한 수만큼 잘랐다. 두 구현을 번갈아 호출해 각 두 번 예열하고
20회 측정했다. macOS arm64의 check_joins 중앙값은 2채널 11.95→11.65ms,
12채널 21.07→21.15ms, 24채널 37.65→37.73ms였다. 실행 환경 편차가 포함된다.
