# Join placement cost / 접합 위치 탐색 비용

Source comparison, J22 `61e5e48d` → `063daae4` (adaptive_joins.py SHA-256
prefixes). All filters keep the same padded input. The bank copies each
required slice promptly. Private ranking arrays become blend scratch space.
The reduced-rate check packs independent columns for a shared matrix product,
keeping mono and large kits on the original path. Two bounded caches hold
timing grids only. Plan-only calls release checked renders early.

J22와 같은 범위로 필터링하고 필요한 부분만 즉시 보관한다. 점수 계산에
쓰던 복사본으로 혼합 신호를 계산하고, 축소 표본의 독립 열을 묶어 행렬곱을
수행한다. 모노와 대형 키트는 기존 계산을 유지한다. 크기를 제한한 두 캐시에
시간 격자만 저장한다. 계획만 요청해도 검증을 마친 후 렌더 메모리를 반환한다.

[Schedules](joins_transfer.py) · arm64 lightweight runtime, NumPy 2.5.5.
Mean complete CPU and wall ms per movement on confirm (288), alternating
order per case. Separately, mean peak temporary MB during warm placement on
dev (72), via tracemalloc. This excludes filter cache and native RSS.
CPU includes parallel verification threads. Other work can affect wall time.

| Instrument / 악기 | CPU ms | Wall ms / 경과 | Peak MB / 임시 최대 |
|---|---:|---:|---:|
| Drums / 드럼 |60.93 → 54.95|44.53 → 38.58|4.48 → 2.79|
| Guitar / 기타 |75.24 → 69.15|51.66 → 45.44|5.44 → 3.16|
| Bass / 베이스 |72.85 → 66.67|50.77 → 44.56|5.48 → 3.17|

With 1/2/6 channels at 24/44.1/48/96 kHz, all 11,655 shortlisted options
and scores, chosen maps, rendered bytes and full verification records matched
exactly within each of the lightweight and development runtimes. Lightweight
output digest prefixes were `e46e7b2109a5` (dev) and `3fb66922c6bc` (confirm).
Different numerical libraries need their own paired checks.

전체 CPU·경과 시간은 confirm 288건에서 구·신 순서를 번갈아 측정한 평균이며
병렬 검증도 포함한다. 임시 메모리는 dev 72건의 준비된 위치 탐색 중
tracemalloc 최대치 평균이다. 캐시나 전체 상주 메모리는 제외했다. 동시 실행
부하에 따라 경과 시간이 달라질 수 있다. 1/2/6채널, 24/44.1/48/96kHz에서
두 런타임 각각 후보 11,655개와 점수·선택·렌더 바이트·검증 기록이 모두
일치했다. 수치 라이브러리가 바뀌면 같은 환경 안에서 다시 비교해야 한다.

Replay each pair with the same interpreter and dependencies. Add `--placement`
to both dev commands for memory. 같은 인터프리터에서 두 소스를 비교하고
메모리는 dev 양쪽에 `--placement`를 추가한다.

```sh
d=$(mktemp -d)
PYTHONPATH="$J22/scripts" python -B research/joins_cost.py --split confirm > "$d/old.json"
PYTHONPATH="$PWD/scripts" python -B research/joins_cost.py --split confirm --against "$d/old.json"
```
