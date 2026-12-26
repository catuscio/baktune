# Monotone matching / 순서 보존 타격 대응

2026-12-26 · Local development, Apple silicon / 로컬 개발 실험

Baseline `scripts/core/alignment.py` SHA-256 c2fd12e1 vs b4b44f22. Compare
median wall time for the same assignment, rejecting any changed match. The
old prefix maximum tree required logarithmic work per nearby pair. Sorted
samples move the eligible reference band in one direction. The new sweep
folds expired endpoints into a running maximum. Within a row it reads
each old endpoint before replacement, so one strike cannot consume two
references. Equal scores retain the latest row-major pair. Traceback is
iterative. Time is linear in inputs plus candidate pairs. Space is bounded
by references, output and retained path links, at worst proportional to
the input lengths plus nearby pairs. Many simultaneous attacks can still
yield a quadratic candidate count.

| Hits / 타격 | Interval / 간격 (samples) | Output SHA-256 | Median ms / 중앙값 | Speedup / 배율 | Traced peak bytes / 할당 최대치 |
|---:|---:|---|---:|---:|---:|
| 7200 | 6000 | db3d92020004 | 12.756 → 2.566 | 4.97× | 1669532 → 1309532 |
| 7200 | 2400 | 5929dfd1d395 | 37.029 → 4.575 | 8.09× | 3469484 → 1309704 |
| 7200 | 960 | 5b1285ba4a47 | 87.055 → 9.100 | 9.57× | 7394760 → 1166012 |
| 480 | 6000 | d0ad9c416a27 | 0.648 → 0.170 | 3.81× | 48916 → 38308 |

Python 3.12, one process, 10 paired rounds per row alternating which
implementation ran first, `perf_counter_ns` timed only the function call.
Each row got one prior equality run and one subsequent `tracemalloc` peak
run per version. Peaks exclude prebuilt inputs and are not process RSS.
Use one `random.Random(1226)` stream in table order. For each row set
`refs = [i * interval for i in range(hits)]` and
`samples = sorted(t + rng.randrange(-1200,1201) for t in refs)`.
Hash `str(align(samples, refs, 4080)).encode()`. The 85 ms band assumes
48 kHz. These synthetic workloads include deliberately dense overlaps.
They do not measure the full planner or app.

Baseline assignments also matched on 63,504 exhaustive input pairs
(all nondecreasing lists of length 0–4 over 0–4, radii 1, 2, 3, 6)
and 2,048 seeded random cases. The regression suite independently checks
a dense optimal-path oracle, ties, strict radius and long chains.

정렬된 타격 순서에서 후보 창이 앞으로만 이동하므로, 지나간 기준점들의
최적 경로를 한 번씩만 합친다. 같은 타격을 중복 사용하지 않도록 이전 행의
값을 읽고 갱신하며, 동점 순서도 그대로 유지한다. 매우 촘촘한 입력에서는
후보 쌍 수가 여전히 제곱으로 늘어날 수 있다. 같은 입력으로 실행 순서를
번갈아 10회 측정했다. Python 할당량은 별도 측정으로 프로세스 전체 메모리와
다르다. 합성 타격의 대응 함수만 측정한 값이며 앱 전체의 가속 배율은 아니다.
전수 비교 63,504건과 무작위 2,048건에서 대응 결과가 모두 같았다.
