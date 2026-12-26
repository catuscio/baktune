# Close-mic CPU check / 근접 마이크 비용

Unreleased source pair, SHA-256 prefixes for spill/fusion
`26b8888a/2eb00176` → `8a5c3176/c297b1ff`. The comparison isolates these
two files. It reuses source FFTs within a cluster and up to 63 sampled
spectra per recurrent path, builds the short causal fit in one matrix
and skips residual checks only where their result cannot change the
threshold decision. No change to source frames, protection or model policy.

미출시 소스의 두 파일만 교체했다. 같은 묶음 안의 발음원 FFT와 반복 경로당
최대 63개 표본 스펙트럼을 재사용하고, 짧은 전달 경로 추정 행렬을 한 번에
구성한다. 판정에 영향이 없는 잔차 계산만 생략한다. 원음 위치, 보호 정책과
모델 설정은 유지했다.

| Median ms / 중앙값 | Before / 이전 | After / 이후 |
|---|---:|---:|
| Fusion process CPU / 통합 CPU |275.10|239.21|
| Fusion elapsed / 통합 경과 |275.12|239.24|
| Analysis process CPU / 분석 CPU |996|951|
| Analysis elapsed / 분석 경과 |565|527|

Use [drum_cost.source](drum_cost.py) with one minute and 12 channels,
then set BPM to 137 as in its regrid step. The sorted WAV bytes hash to
`11cc5d382d57`. Use isolated homes, inactive packs and the same local
arm64 runtime with four analysis workers and single-threaded BLAS.
For the first two rows, capture the arguments of `analyze.fuse` on the
first pass. Replay on each source version in alternating order for ten
pairs, excluding the first. Compare all returned events including sources,
confidence and edit flags (1,574 events, SHA-256 of UTF-8 repr `f6ef173e1926`).
For full analysis run five fresh attack caches per process in A/B/B/A
order, excluding imports. All 20 hits.csv and summary.json files matched
(`cfe4e0431af3`, `cdd56b225808`). Process peaks varied, with no demonstrated
memory reduction. Times do not predict every session or a full 15-minute run.

위 생성기의 1분 12채널 입력을 재계산 단계와 같은 137 BPM으로 설정했다.
동일한 arm64 런타임, 격리한 홈, 모델 비활성, 분석 작업자 4개와 단일 스레드
BLAS를 사용했다. 통합은 첫 분석의 인수를 번갈아 10쌍 재생하고 첫 쌍을
제외했다. 1,574개 이벤트의 출처·신뢰도·편집 정보 포함 전체 표현이 같았다.
전체 분석은 A/B/B/A 순서로 프로세스마다 새 캐시 5회씩 실행하고 임포트는
제외했다. 20회 모두 두 결과 파일이 일치했다. 메모리 절감은 확인되지 않았고
15분 전체나 다른 세션의 속도로 일반화할 수 없다.

Additional event comparisons matched on the first three dev schedules per
[kit](transient.md) (seed 563210, DRS→Muldjord→Crocell→Aasimonster in one
RNG stream) and the first 25 [Naked Drums](snare_next.md) phrases per snare
(two tops and bottom). These are constructed scenarios. Run
`PYTHONPATH=scripts python -B -m unittest test_spill_cost` for numeric checks.

추가로 위 4개 키트의 dev 첫 3개씩을 명시한 순서와 단일 난수열로 재생하고,
Naked Drums의 각 스네어 첫 25개 패턴에서 위쪽 두 마이크와 아래쪽을 통합했다.
구성한 시험 입력에서 이벤트가 모두 일치했다. 위 명령으로 수치 회귀를 확인한다.
