# Long sessions and timing / 긴 세션과 타이밍

Local Apple silicon source after `c8f7e17`. Use the project Python and Node.
All programs below read trusted local inputs. Extract `scripts` and `assets`
from that commit under `$OLD`. Timings are component measurements.
Concurrent work can affect these figures.

`c8f7e17`을 기준으로 Apple silicon에서 로컬 개발 코드를 비교했다.
기존 커밋의 scripts와 assets를 OLD 아래에 풀고 실행한다.
단계별 측정이며 동시 작업이 시간에 영향을 줄 수 있다.

## Exact output / 동일 출력

```sh
node research/player_map.mjs "$OLD/assets/player" assets/player
PYTHONPATH=scripts python research/path_round.py "$OLD/scripts/core/quantize.py"
```

The mapped player uses sorted beat and fade boundaries. Equal midpoints
keep the last edit. Unsorted fades use reverse lookup. The paired test
requires identical complete events for alternating 3/4 and 5/4 bars,
including off-grid edges, sparse maps and legacy cuts. Median of 11
alternating Node runs after three warmups, wall ms for event construction.

플레이어에서 박과 페이드 경계를 이진 탐색한다. 중앙값이 같으면 마지막
편집을 쓰고, 순서가 섞인 예전 목록은 뒤에서부터 찾는다. 3/4와 5/4를
번갈아 배치한 합성 세션의 모든 이벤트가 일치해야 한다. 세 번 예열한 뒤
실행 순서를 바꿔 11번 측정한 이벤트 생성 시간 중앙값이다.

| Bars / 마디 | Before ms | After ms |
|---:|---:|---:|
|4|0.030|0.028|
|450|12.002|0.480|
|900|46.998|0.956|

For dynamic programming, retain only predecessors and compact forced
runs. Check exact paths on 1,000 seeded layouts before timing. Each run
has 7,200 positions. Alternate 11 times and report the median. Separate
tracemalloc peaks exclude prebuilt inputs and native allocations.

동적 계획법에서 이전 선택지만 보관하고 강제 이동 구간의 표를 줄였다.
난수 입력 1,000건에서 경로 일치를 검사했다. 7,200타 기준 11회 교차
측정 중앙값이다. 별도 측정한 최대 할당량은 입력과 네이티브 메모리를 제외한다.

| Branching / 선택지 있는 비율 | ms before → after | Peak bytes / 최대 바이트 |
|---:|---:|---:|
|5%|4.541 → 2.818|2,362,292 → 193,768|
|25%|7.688 → 5.497|2,823,332 → 516,328|
|100%|33.040 → 29.943|4,552,044 → 1,725,480|

[GPU protocol](player_gpu.md) with `--mapped`, 3,600 beats and the same
two-second view. All 13 blocks visible. Median total JS round trips per
360 calls fell from 88.96 to 80.28 ms and host CPU from 136.14 to 133.40 ms.
Host peak 87.92 MiB excludes WebKit subprocesses. System GPU block means
17.00–33.42% vs 20.00–29.84% overlap. No GPU reduction established.

GPU 시험에 3,600박을 넣고 같은 2초 구간을 표시했다. 13개 구간이 모두
보였다. 360회 왕복 시간 중앙값은 88.96→80.28ms, 호스트 CPU 시간은
136.14→133.40ms였다. 최대 87.92MiB는 WebKit 하위 프로세스를 제외한다.
시스템 GPU 구간 평균이 겹치므로 부하 감소는 확인되지 않았다.

## Rejected candidates / 보류한 실험

```sh
PYTHONPATH=scripts python research/center_round.py "$SUPPLEMENTS"
PYTHONPATH=scripts python research/groove_round.py "$GROOVE_ZIP"
```

[Click alignment](centers.md), nine tones. At −40 dB, tone MAE was
17.32 ms for the current center, 17.85 for multiscale record-amplitude
growth and 19.99 for positive energy rise. No edit coordinates changed.
[Groove MIDI](groove_dec26.md), same six windows. Vetoing shifts with
two other bars within 4 ms reduced collateral moves 246→241 but reduced
improved slips 544→538. Test B MAE rose 839→850 µs. Keep the existing rule.

9음의 지각 시점 오차는 −40dB에서 기존 17.32ms, 여러 길이의 최고 진폭
증가량 17.85ms, 양의 에너지 증가량 19.99ms였다. 실제 편집 위치는 유지했다.
Groove MIDI 여섯 구간에서 다른 두 마디와 4ms 이내일 때 이동을 막으면
부수 이동이 246→241건으로 줄지만 개선된 오류도 544→538건으로 줄었다.
시험 B의 평균 절대 오차는 839→850µs로 늘어 기존 규칙을 유지했다.
