# A/B playback cost / A/B 재생 비용

Source experiment against `e955d16`. Candidate SHA-256 prefixes for
`engine/waves/peaks/interact.js` are `3fa45788/c10366e6/6da7f422/60b4a378`.
Synthetic 48 kHz stereo, 2 s viewport. The regular view includes three backing
lanes, the paired view compares two bars. Drag the divider 120 times across 80%
of the viewport and back. Alternate order, discard three warmups, report the
median of seven batches. The primary work counter is Canvas fillRect calls
including fades. Wall times vary with scheduler and display implementation.

`e955d16` 대비 소스 실험이다. 48kHz 합성 스테레오의 2초 구간에서 일반 화면은
반주 3개, 비교 화면은 두 마디를 표시했다. 화면 80%를 왕복하는 120회 이동을
번갈아 실행해 준비 3회 제외 후 7회 중앙값을 기록했다. 주 지표는 페이드 포함
fillRect 호출 수다. 소요 시간은 실행 환경에 따라 달라진다.

| Probe / 측정 | Regular / 일반 | Pair / 두 마디 |
|---|---:|---:|
| Node 1440 px, fillRect |647,998 → 3,474|324,956 → 6,468|
| WKWebView 735 px @2×, ms |57 → 4|38 → 4|

Node counts draw submissions using a stub canvas. WebKit draws to real detached
canvases with a one-pixel readback per batch. Both isolate the waveform handlers
with mocked controls. No whole-app, idle, GPU-time, power or audio latency claim.
The two-window cache adds at most one column array per track (4 bytes per CSS
column). Integer scales redraw only the traversed strip. A prototype at 1.25×
changed edge pixels, so fractional scales retain full redraws. RGBA matched on
all 130 frames (13 positions × 2 views × 1, 1.25, 1.5, 2 and 3×).

Node는 제출 횟수, WebKit은 분리된 실제 캔버스에서 묶음마다 한 픽셀을 다시
읽는 시간까지 측정했다. 조작부는 모의 구현이다. 앱 전체, 유휴 자원, GPU 시간,
전력이나 오디오 지연으로 환산할 수 없다. 트랙마다 최대 한 배열(CSS 열당 4바이트)을
더 저장한다. 정수 배율에서는 지나간 영역만 다시 그린다. 1.25배에서 경계 차이를
발견해 분수 배율은 전체를 다시 그린다. 5개 배율, 두 화면, 13개 위치 총 130프레임의
RGBA가 일치했다.

OfflineAudioContext, 12 alternating mono/stereo buffers of 65,539 frames.
After scheduling playback with two lanes displayed, reachable WAV array bytes
fell from 2,359,932 to 393,322. The 4,718,808 bytes of float samples remain.
All 1,179,702 playback samples and reconstructed PCM16 values matched exactly.
A newly opened lane needs a one-time copy and its own waveform storage. The
saving vanishes if all lanes have been displayed. No resident-memory estimate.

모노·스테레오 교대 12개 트랙, 각 65,539프레임을 재생 예약하고 두 트랙을 표시했다.
남은 WAV 배열은 2,359,932 → 393,322바이트, 실수 오디오 4,718,808바이트는 동일했다.
재생 샘플과 복구한 PCM16은 1,179,702개 모두 일치했다. 처음 펼친 트랙은 한 번
복사하고 파형을 보관하므로 모두 표시하면 절감 효과는 사라진다. 앱 상주 메모리는
측정하지 않았다.

Trusted local sources only. Run the optional macOS command in a GUI session.
신뢰하는 로컬 소스만 사용한다. macOS 추가 검사는 GUI 세션에서 실행한다.

```sh
d=$(mktemp -d)
git archive e955d16 assets/player | tar -xf - -C "$d"
node research/player_cost.mjs "$d/assets/player" assets/player
swiftc research/player_cost.swift -o "$d/probe"
node research/player_cost.mjs "$d/assets/player" assets/player --webkit | "$d/probe"
python -m unittest discover -s assets/player
```
