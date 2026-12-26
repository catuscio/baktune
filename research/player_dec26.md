# Player retest / 플레이어 성능 재검사

2026-12-26 · Apple silicon, macOS 27.2.1, Node v25.8.1. Synthetic
development fixtures only. A is `e955d16`, B uses the local
`engine/waves/peaks/interact.js` (SHA-256 prefixes
`3fa45788/c10366e6/6da7f422/60b4a378`). Reproduce in separate staging
directories with the commands in [waveform cost](player_cost.md) and
[shared GPU](player_gpu.md). No user sessions or recordings were opened.
The player sources are unchanged from the previous benchmark. This
measures reproducibility rather than a new optimization.

합성 개발용 입력만 사용했다. 이전과 같은 소스의 재현 시험이며 사용자의
앱과 녹음은 열지 않았다. 기본 비교 대상은 Preview 12다.

## Visible waveform / 화면에 표시한 파형

After two warmups, 360 callbacks per six-second block in order
I–AB–I–BA–I–BA–I–AB–I. I is a static A frame with scheduled calls.
Use the median across blocks of each type. GPU readings are block means
after the initial 1.2 s. Gap is the maximum across all calls in each
group. Host CPU and cumulative peak memory exclude WebKit subprocesses.
Other development and system work ran concurrently. At GPU launch the
one-minute load average was 8.89 with 14 logical CPUs.

준비 2회 후 6초에 360회씩 구분선 이동을 호출했다. I는 A 화면에 구분선을
고정한 대조군이다. GPU는 각 구간의 첫 1.2초를 제외한 평균, 표는 각 조건의
구간별 중앙값이다. 최장 간격만 모든 호출 중 최대값이다. CPU와 누적 최대
메모리는 Swift 호스트만 포함한다. 개발 작업을 동시에 진행했고 측정 시작 시
논리 CPU 14개에서 1분 평균 부하는 8.89였다.

| Group | Polls | Renderer % | Tiler % | Device % | JS round trip sum ms | Host CPU ms | Host peak MiB | Elapsed ms | Max gap ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| I | 96 | 27.58 | 9.35 | 27.79 | 57.74 | 66.41 | 87.45 | 6000.64 | 17.7 |
| A | 77 | 34.45 | 12.77 | 34.78 | 173.56 | 154.59 | 87.45 | 6001.35 | 17.72 |
| B | 76 | 30.87 | 10.29 | 31.05 | 97.36 | 153.85 | 87.45 | 6001.09 | 17.7 |

All 13 blocks passed the visibility check. Device ranges overlapped
(A 30.84–37.42%, B 30.00–33.05%, I 25.74–39.26%). Three of four
pairs yielded lower device utilization, but only two reduced host CPU.
The GPU counter covers the entire system. Four pairs under concurrent
load cannot isolate app GPU or energy savings. JS round trips include
IPC and scheduling and do not measure presented frames.

13구간 모두 시험 창이 보였다. 네 쌍 중 세 쌍에서 시스템 장치 사용률이
낮아졌고 두 쌍에서만 호스트 CPU가 감소했다. 정지 상태의 시스템 장치
사용률만 해도 25.74~39.26%여서 앱 단독 GPU 및 전력 절감은 확인할 수
없다. JS 왕복에는 IPC와 스케줄링이 포함되며 화면 표시 시각은 측정하지 않았다.

## Detached canvas and offline audio / 분리된 캔버스와 오프라인 오디오

| 120 moves / 이동 120회 | Regular / 일반 | Pair / 두 마디 |
|---|---:|---:|
| Node fillRect | 647,998 → 3,474 | 324,956 → 6,468 |
| WebKit 735 px @2× median ms | 58 → 4 | 39 → 4 |

All 130 RGBA frame comparisons across five scales matched. Both versions
passed the offline playback and PCM reconstruction checks for 1,179,702
sample values. Reachable WAV buffers after displaying two lanes shrank from
2,359,932 to 393,322 bytes. Float playback buffers are additional. These
are component measurements and do not establish whole-app speed or RSS.

5가지 배율의 130프레임에서 RGBA가 일치했다. 두 버전 모두 1,179,702개
샘플의 재생 값과 PCM 복원 검사를 통과했다. 두 트랙을 표시한 직후 유지된
WAV 배열은 2,359,932→393,322바이트였다. 실수형 재생 버퍼는 별도다.
앱 전체의 속도나 상주 메모리 절감으로 해석할 수 없다.
