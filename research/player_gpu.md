# Waveform scheduling and shared GPU counters / 파형 갱신과 시스템 GPU 지표

Local macOS source experiment. Use trusted sources in a GUI session. The probe
opens a temporary WKWebView, never plays audio and uses a nonpersistent store.
Run it with the test window visible. Inspect `allVisible` before interpreting
results. No administrative privileges required.

macOS 로컬 소스 실험이다. GUI 세션에서 신뢰하는 소스로 실행한다. 임시
WKWebView는 저장소를 유지하지 않으며 오디오를 재생하지 않는다. 시험 창을
보이게 두고 결과를 해석하기 전에 `allVisible`을 확인한다. 관리자 권한은 필요 없다.

```sh
d=$(mktemp -d)
git archive e955d16 assets/player | tar -xf - -C "$d"
swiftc research/player_gpu.swift -o "$d/probe"
node research/player_gpu.mjs "$d/assets/player" assets/player "$d/probe"
```

A is `e955d16`, B uses the [candidate and synthetic fixture](player_cost.md).
Swift schedules 60 calls/s to move the divider across a 735 × 259 CSS px
canvas at 2× with three backing lanes. I holds A stationary with the same
bridge calls. After two 120-call warmups, run I–AB–I–BA–I–BA–I–AB–I,
360 calls per block. Sample AGXAccelerator PerformanceStatistics every
250 ms after skipping 1.2 s per block. Retain only renderer, tiler and device
percentages, in that order. Report medians across blocks, averaging GPU polls
within each block. Repeated polls can share the same hardware reporting interval.

A는 `e955d16`, B는 [후보와 합성 입력](player_cost.md)을 사용한다. 반주 3개를
표시한 735 × 259 CSS 픽셀 캔버스에서 2배 해상도로 초당 60회 구분선을
이동한다. I는 같은 횟수로 호출하되 A 화면을 고정한다. 120회씩 두 번 준비한 뒤
I–AB–I–BA–I–BA–I–AB–I 순으로 구간마다 360회 호출한다. 구간별 첫 1.2초를
제외하고 250ms마다 렌더러·타일러·장치 사용률만 순서대로 수집한다. GPU 값은
구간 안에서 평균을 내고 전체 지표는 구간 사이의 중앙값을 쓴다. 하드웨어 갱신
주기 때문에 여러 번 같은 값을 읽을 수 있다.

| Block / 구간 | Polls / 표본 | Renderer % | Tiler % | Device % | JS round trips, ms / 왕복 합계 | Swift CPU ms | Swift peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| I |95|9.68|3.32|9.68|150.66|158.22|88.56|
| A |76|12.45|5.63|12.47|353.76|214.91|88.56|
| B |77|10.86|4.20|10.88|223.65|238.23|88.56|

**GPU improvement remains unverified.** All 13 blocks failed the window
visibility check. The probe allows inactive scheduling on macOS 14+.
Calls averaged about 60/s but the longest gap was 85.8 ms. JS round trips
include IPC and scheduling and do not wait for presentation. The system-wide
device ranges overlap (A 10.47–13.63%, B 9.00–11.58%). Four pairs cannot
attribute the lower readings to this canvas. The host used more CPU with B.
Its cumulative peak RSS and CPU exclude WebKit subprocesses. Whole-player
memory, displayed frames and energy use remain unknown.

**GPU 성능 개선은 미확인이다.** 13개 구간 모두 창 가시성 검사를 통과하지
못했다. macOS 14 이상에서는 시험 창이 비활성이어도 실행을 허용했다. 평균
초당 약 60회 호출했지만 최장 간격은 85.8ms였다. JS 왕복 합계는 프로세스 간
통신과 스케줄링을 포함하며 화면 표시까지 기다리지 않는다. 시스템 전체 장치
사용률 범위도 겹친다(A 10.47–13.63%, B 9.00–11.58%). 네 쌍만으로 관측값
감소를 파형 처리 효과로 단정할 수 없다. B에서 호스트 CPU는 증가했다. 호스트의
누적 최대 RSS와 CPU는 WebKit 하위 프로세스를 제외한다. 플레이어 전체 메모리,
실제 표시 프레임 수와 전력 소비도 미확인이다.
