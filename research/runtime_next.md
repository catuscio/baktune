# Local Mac performance / Mac 성능 비교

2026-12-20 · Apple silicon, production profile, local ad hoc signatures.
A is a fresh build of `e955d16`. B includes analyze `0a1ae022`, fusion
`c297b1ff`, spill `8a5c3176`, flux `2d2d219e`, groove `e92544a1` and
quantize `0dcec928` (SHA-256 prefixes). None of the timed engine or MCP
processes had models installed or active. Compare the [accuracy tests](accuracy_next.md)
separately. B changes which markers appear in the report.

Apple Silicon에서 두 버전을 새로 빌드하고 로컬 서명을 검증했다.
A는 Preview 12, B는 위 소스 지문으로 고정한 개발 앱이다. 엔진과 MCP
비교에는 모델을 설치하거나 켜지 않았다. B는 보고서에 표시되는 마커가
달라진다. [정확도 시험](accuracy_next.md)과 처리 비용을 구분한다.

## Size / 용량

Logical bytes summed over regular files, in decimal MB. The source tree
includes guides and tests. The final documentation can change the exact total.
일반 파일의 바이트 수를 더한 십진 MB다. 안내서·테스트도 들어 있어
최종 문서 크기에 따라 합계가 조금 달라진다.

| Component / 항목 | A MB | B MB | Reduction / 절감 |
|---|---:|---:|---:|
| App / 앱 | 177.676 | 96.819 | 45.5% |
| Local ZIP / 로컬 압축 파일 | 61.636 | 40.426 | 34.4% |
| Embedded Python / 내장 런타임 | 159.762 | 81.323 | 49.1% |
| App and updater binaries / 앱·업데이터 실행 파일 | 11.883 | 9.469 | 20.3% |

The [runtime build](../tools/mac/embedded_runtime.py) first checks the original
Python 3.12.13 and complete locked wheel tree. The [private subset](../tools/mac/runtime_profile.py)
keeps the signal operations and NumPy ILP64 backend. It excludes unused
SciPy families and a second BLAS library, delays compatibility imports and
defaults OpenBLAS to one thread unless already configured. The Mac binaries
use link-time optimization. The relocated libpython copy is signed after
stripping local symbols. The [archive rules](../tools/mac/pack_policy.py)
allow a single pinned standard library ZIP containing source and selected
startup bytecode. The full CLI and development environments retain upstream
packages. Third-party notices stay with the app. The [numerical probes](../tools/mac/runtime_probe.py)
returned identical bytes before and after profiling.

내장 환경에서만 쓰지 않는 SciPy 모듈과 중복 BLAS를 제외했다.
NumPy의 ILP64 연산을 유지하고 기존 설정이 없을 때 OpenBLAS를 한
스레드로 제한한다. Mac 실행 파일은 링크 시 최적화하고 복사한
libpython의 로컬 심벌을 제거한 뒤 서명한다. 표준 라이브러리 원문과
시작 시 자주 쓰는 바이트코드를 정해진 위치의 ZIP 하나에 담고 그 해시를
검증한다. CLI·개발 환경과 저작자 고지는 유지한다. 대표 수치 연산은
경량화 전후 출력 바이트가 같았다.

| SHA-256 | Digest / 지문 |
|---|---|
| Original tree / 원본 | `a0e7da2f59d25caafa124c150a7aa98497edf3b1e9f5094cca7adcb5d76d1f1f` |
| Final runtime / 내장 환경 | `66c36191381b9b529283b44856195a5047208416738025fabf30e4bd928e1d20` |
| Standard library / 표준 라이브러리 | `b571d42748a57a63a360b69e9a6109d89c1e6f2ed30c47dfb6c393e60e5d809c` |
| Probe result / 수치 연산 | `d4364feb50ce817d41db2be8a34c611c974203fa23fdac0d0298051e440e304f` |

## Drum analysis / 드럼 분석

[Replay script](runtime_cost.py) and [synthetic source](drum_cost.py).
Each trial starts a new worker with a temporary HOME. The initial elapsed
time includes interpreter and imports. Engine time isolates the analysis
call. CPU adds user and system time across the process's threads. Peak is
the high-water mark through the first call in MiB. The input is 44.1 kHz
mono PCM24 per channel, 120 BPM with delayed leakage and jitter. Build order
alternates. Each cell shows the median of five trials. File-system caches
were not flushed. No network, DAW, playback or UI was timed here.

[합성 입력](drum_cost.py)은 채널별 44.1kHz 모노 PCM24, 120 BPM에 시간
흔들림과 지연 누음을 더했다. 실행마다 빈 홈에서 새 프로세스를 띄워 두
빌드의 순서를 바꿨다. 각 값은 5회 중앙값이다. 최초 시간은 인터프리터와
모듈 로딩을 포함한다. 엔진 시간은 분석 함수만, CPU는 스레드의 사용자·
시스템 시간 합, 메모리는 첫 호출까지의 최고 상주 메모리다. 파일 시스템
캐시는 비우지 않았다. 네트워크·DAW·재생·UI 시간은 제외했다.

| Minutes × mics / 분 × 마이크 | Initial ms / 최초 | Engine ms / 엔진 | CPU ms | Peak MiB / 최고 | Markers / 마커 |
|---|---:|---:|---:|---:|---:|
| 1 × 2 | 1,442.70 → 391.48 | 105.91 → 159.28 | 8,338 → 440 | 157.30 → 93.67 | 486 → 174 |
| 1 × 6 | 1,567.93 → 567.14 | 295.93 → 331.84 | 8,853 → 806 | 190.53 → 126.38 | 513 → 462 |
| 1 × 12 | 1,981.76 → 779.53 | 571.86 → 545.10 | 9,376 → 1,258 | 201.17 → 129.02 | 570 → 539 |
| 15 × 12 | 10,139.22 → 8,285.93 | 8,777.60 → 8,048.63 | 29,151 → 15,476 | 245.25 → 180.13 | 8,076 → 7,746 |

| Minutes × mics | Exact repeat ms / 동일 반복 | 120 → 137 BPM ms / 재계산 |
|---|---:|---:|
| 1 × 2 | 4.767 → 0.536 | 4.736 → 3.613 |
| 1 × 6 | 6.378 → 0.723 | 6.703 → 5.427 |
| 1 × 12 | 7.052 → 1.054 | 7.442 → 6.458 |
| 15 × 12 | 101.728 → 1.236 | 91.864 → 80.701 |

The 15-minute initial call used 46.9% less CPU time, 26.6% less peak
RSS and 18.3% less elapsed time. The 82× repeat speedup applies to a
direct engine caller retaining `attack_cache()` and requesting identical
reports. B keeps at most one snapshot of up to 2 MiB and always writes a
fresh output directory. Regridding still computes a new plan. All trials
checked input hashes and within-build report digests. The 2- and 6-mic
engine calls cost **more** before startup is counted. The extra analysis
is measurable on short recordings. Absolute CPU gains depend on BLAS
thread settings, hardware and system load.

15분 최초 요청은 CPU 시간 46.9%, 최고 메모리 26.6%, 경과 시간 18.3%가
줄었다. 약 82배 빨라진 경우는 `attack_cache()`를 유지한 직접 호출에서
동일한 보고서를 요청했을 때다. 최대 2MiB 한 건만 보관하고 출력은 새로
쓴다. BPM을 바꾸면 계획을 다시 계산한다. 입력 해시와 빌드별 반복 출력
일치를 확인했다. 모듈 로딩을 빼면 1분 2·6마이크 분석은 추가 판정 비용으로
더 느려졌다. CPU 절감 폭은 스레드 설정·기기·부하에 따라 달라진다.

## Marker totals / 마커 수 확인

The replay generator also returns the original strike schedule without
changing the PCM. Count only voices with a corresponding close mic,
combine the two tom mics, and count ride as hat in the 12-mic layout.
For each voice, match the earliest available report time in each window
without reuse. This includes uneditable report markers. These one-minute
signals exercise a fixed kit sound and delay. They cannot measure
generalization to new musicians.

파형을 바꾸지 않고 합성 시각을 함께 기록했다. 근접 마이크가 있는 악기만
정답에 포함했다. 두 탐 마이크는 한 악기로, 12마이크의 라이드는 하이햇과
같은 역할로 집계했다. 편집 불가 마커를 포함해 악기별 허용 구간 안에서
가장 이른 마커를 한 번씩만 대응했다. 고정된 음색과 지연을 쓴 1분 시험이다.

| Mics / 마이크 | Targets / 정답 | Matches ±5 / ±20 ms, both builds / 공통 | Unmatched ±5 ms / 오탐 | F1 ±5 ms |
|---|---:|---:|---:|---:|
| 2 | 157 | 155 / 157 | 331 → 19 | 48.21 → 93.66% |
| 6 | 397 | 395 / 397 | 118 → 67 | 86.81 → 91.97% |
| 12 | 418 | 406 / 415 | 164 → 133 | 82.19 → 84.85% |

## Agent requests / 에이전트 호출

FastMCP `screen_performance` with `performance_bridge.py` at `613a826f`.
Three fresh processes per build, with the median of 31 exact repeats in
each process. The agent already retained recent reports in A. B additionally
reuses the last ordered set of WAV headers for that connection while
checking path and file identity on every request. Each new tempo produced
a new report ID. Client transport and rendering are excluded.

FastMCP 경로는 빌드당 프로세스 세 개에서 각각 동일 요청 31회의 중앙값을
썼다. A도 최근 보고서를 보관한다. B는 같은 연결에서 순서가 같은 마지막
녹음 묶음의 WAV 헤더도 재사용하며 요청마다 파일과 경로를 다시 확인한다.
템포를 바꿀 때마다 새 보고서 ID가 생겼다. 외부 전송·렌더링은 제외했다.

| Minutes × mics / 분 × 마이크 | Initial ms / 최초 | Repeat ms / 반복 | New grid ms / 재계산 | Initial peak MiB / 최고 |
|---|---:|---:|---:|---:|
| 1 × 12 | 2,281.82 → 1,191.44 | 1.255 → 0.638 | 11.94 → 10.19 | 221.38 → 165.98 |
| 15 × 12 | 10,623.64 → 8,764.82 | 1.294 → 0.667 | 129.63 → 123.17 | 267.98 → 205.98 |

## Desktop inventory and recovery / 파일 목록과 복구

The [restart test](../tools/mac/check-engine.py) terminates a worker during
a scan, measures recovery and starts 100 more workers per arm. The source
is one second of silent 48 kHz mono PCM24.
The last build (`audio_io.py` `13d61a8f`, `projects.py` `2bd77e8e`) loads
NumPy only for samples and package metadata only for analysis. Timing starts
before process launch. Each arm closed 101 sessions with the original
digest intact. This is a small-folder latency test on a shared machine.
Loading signal modules still costs time on first use.

[재시작 실험](../tools/mac/check-engine.py)에서 빌드별로 목록 조회 중 한 번
강제 종료한 뒤 복구를 측정하고 작업자를 100번 더 실행했다.
48kHz 모노 PCM24 1초 무음 한 파일로 프로세스 시작 전부터 측정했다.
최종 경량화에서 NumPy는 샘플을 읽을 때, 패키지 정보는 분석할 때 불러온다.
각 빌드에서 101회 정상 종료와 원본 해시 유지를 확인했다. 작은 폴더와
한 기기에서 얻은 수치이며 나중에 분석 모듈을 처음 여는 비용은 남는다.

| Metric / 항목 | e955d16 | Reduced bundle / 경량 앱 | Header-only scan / 헤더 전용 |
|---|---:|---:|---:|
| Handshake median ms / 첫 응답 | 106.47 | 39.17 | 41.92 |
| Cold scan median ms / 최초 조회 | 300.28 | 149.17 | 61.20 |
| Cold scan p95 ms | 409.90 | 160.22 | 63.41 |
| Recovery ms / 복구 1회 | 297.65 | 149.62 | 61.46 |
| Child peak MiB / 최고 | 49.69 | 45.33 | 30.50 |

## Player, workers and graphics / 플레이어·추론·그래픽

After the paired runs below, [bounded WAV decoding](pcm_read.md) reduced
peak RSS from 517 to 211 MiB in a 384 kHz, 60 s stereo PCM24 read.
[Selecting a model input channel](channel_cost.md) reduced extra memory
from 184.35 to 0.56 MB for a separately prepared float32 buffer of that
length. These are separate stages with different units and baselines.

아래 비교 이후 [WAV 판독](pcm_read.md)은 384kHz 스테레오 PCM24 60초
시험에서 최대 RSS가 517→211MiB로 줄었다. 별도로 준비한 같은 길이의
float32 버퍼에서 [모델 입력 채널 선택](channel_cost.md)의 추가 메모리는
184.35→0.56MB로 줄었다. 단위와 기준이 다른 단계별 측정이라 합산할 수 없다.

- [Waveform scheduling](player_cost.md) measured 120 regular WKWebView
  updates at 57 → 4 ms and paired updates at 38 → 4 ms. The 2-of-12
  visible case retained 2,359,932 → 393,322 bytes of encoded WAV data.
  Decoded playback audio remained resident. Showing every lane removes this saving.
- [Shared GPU probe](player_gpu.md) gave system-wide device utilization
  of 9.68% idle, 12.47% A and 10.88% B. All 13 blocks were occluded.
  Over 360 callbacks the Swift host CPU rose from 215 to 238 ms while
  JS round trips fell from 354 to 224 ms. A visible display, isolated GPU
  load, energy and whole-app CPU savings remain unverified.
- [String analysis](string_speed.md), [fusion](spill_cost.md),
  [fade refinement](joins_cost.md) and [optional workers](model_cost.md)
  have separate same-task probes. Child peak RSS excludes the caller.

[파형 갱신](player_cost.md) 120회는 57→4ms, 두 마디 비교는 38→4ms였다.
12개 중 두 트랙만 열 때 보관하는 WAV 데이터는 2,359,932→393,322바이트다.
디코딩된 재생 오디오는 남으며 모두 열면 이 절감은 사라진다.
[시스템 GPU](player_gpu.md) 사용률은 정지 9.68%, A 12.47%, B 10.88%였다.
13개 구간 모두 창이 가려져 있었다. 360회에서 Swift 호스트 CPU는
215→238ms로 늘었고 JS 왕복은 354→224ms로 줄었다. 실제 표시·단독 GPU
부하·전력·앱 전체 CPU 개선은 확인하지 못했다. 현악기·마이크 통합·접합·
선택형 추론은 위 별도 실험을 참고한다.

<a id="listening-order"></a>

## Listening order / 청취 순서

In a later build, changing 120 to 137 BPM through MCP took 129.97 → 135.28 ms
over three pairs. Another eight alternating pairs gave 131.77 → 134.17 ms.
The second sample contains both gains and losses. This prompted a separate
test of the shared player and agent CSV reader. It now looks up column
positions and conversions once per file and checks the width of each row.

후속 빌드에서 MCP로 120→137 BPM 변경 시 세 쌍의 중앙값이 129.97→135.28ms,
추가 교차 측정 여덟 쌍에서는 131.77→134.17ms였다. 두 번째 실험은
개선과 후퇴가 함께 있었다. 별도로 확인한 에이전트·플레이어 공용 CSV
판독기는 열 위치와 변환 규칙을 파일마다 한 번만 준비하고 행 길이를 확인한다.

Use the same two reports for both readers. Generate 15 minutes and 12 mics
with [drum_cost.source](drum_cost.py), run `analyze` at 120 then 137 BPM
with the same attack cache, and pass the saved summary and directory to
`projects.ranked_hits(folder, False, summary, "backing")`. Compare the
function in `e955d16` and projects.py SHA-256 prefix `6b922f4a` with
the same dependencies in one process. After one warmup per function,
alternate order for 16 pairs. Wall time excludes detection and serialization
of the returned cues. Both functions returned byte-identical JSON in every
pair. A separate check varied column order, missing optional columns,
blanks, quoted delimiters, reference roles and instruments on 384 synthetic
reports. Regressions in `test_projects.ListeningReports` also cover files
with no sample column and rejection of a truncated proposal.

같은 분석 보고서 두 개를 두 판독기에 제공했다. 위 함수의 의존성을
고정하고 한 프로세스에서 한 번씩 예열한 뒤 16쌍을 교대로 실행했다.
표는 검출과 응답 직렬화를 뺀 청취 순서 계산 시간의 중앙값이다.
모든 쌍에서 반환한 JSON이 바이트 단위로 일치했다. 합성 보고서 384개의
열 순서, 선택 열, 빈값, 따옴표 안 구분자, 기준 트랙과 악기를 바꿔도
결과가 같았다. 회귀 검사는 샘플 열이 없는 형식과 잘린 행도 다룬다.

| BPM | CSV SHA-256 prefix | Rows / 행 | Cues / 후보 | Bars / 마디 | Median / 중앙값 ms |
|---:|---|---:|---:|---:|---:|
| 120 | `c3a95d10` | 7,746 | 456 | 450 | 31.60 → 19.29 |
| 137 | `f1204416` | 7,746 | 515 | 514 | 32.30 → 19.73 |

## Replay / 재현

```sh
for n in 2 6 12; do
  python research/runtime_cost.py "$A" "$B" --minutes 1 --channels "$n" --repetitions 5
done
python research/runtime_cost.py "$A" "$B" --minutes 15 --channels 12 --repetitions 5
python research/runtime_cost.py "$A" "$B" --minutes 1 --channels 12 --repetitions 3 --bridge
python research/runtime_cost.py "$A" "$B" --minutes 15 --channels 12 --repetitions 3 --bridge
python tools/mac/check-engine.py "$A" --restarts 100
python tools/mac/check-engine.py "$B" --restarts 100
```
