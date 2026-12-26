# Optional beat feature memory / 선택형 박자 분석의 특징 추출 메모리

2026-12-26 · Apple silicon, local CPython environment, NumPy 2.5.5,
SciPy 1.18.1, one OpenBLAS thread. Compare `582caa6` and the source
candidate (`scripts/models/beat_this.py` SHA-256 prefix `439b69f6f277`).
The measured stage is the log-mel input shared by Small, Full and
Ensemble. No activation, weight loading, inference, download or user
settings. These figures exclude decoding WAV, selecting channels,
starting the worker and running ONNX. They cannot predict whole-app RSS.

로컬 개발 환경에서 Small, Full, 앙상블 공통의 로그 멜 입력 생성만
측정했다. 팩 활성화, 가중치 로드, 추론, 다운로드, 사용자 설정 변경은
없었다. WAV 읽기, 채널 선택, 별도 프로세스 시작과 ONNX 실행은 제외했다.
이 수치로 앱 전체 메모리를 추정할 수 없다.

## Protocol / 검증 방법

Use [the same public recording subsets](beat_ensemble.md), highest-energy
channel, GuitarSet batch 3 (181–240) center up to 16 seconds and GMD long
center 60 seconds. Primary metric is median peak bytes tracked by
`tracemalloc` per call in a separate pass. Require identical shape, dtype
and bytes, with median elapsed time at most 5% slower. Warm once per
corpus, alternate order, four timed calls per clip per arm. Include
resampling and output allocation. Native scratch may escape tracking.

기타 181~240번 중앙 최대 16초와 GMD 긴 녹음 중앙 60초에서 에너지가
가장 큰 채널을 사용했다. 주 지표는 시간 측정과 별도로 호출마다 추적한
최대 할당량의 중앙값이다. 배열 형태·자료형·바이트 일치와 중앙 처리 시간
증가 5% 이내를 요구했다. 자료별 한 번 예열 후 구간당 각 방식 네 번씩
순서를 교대로 실행했다. 표본율 변환과 결과 배열을 포함하며 네이티브
라이브러리의 임시 할당 일부는 추적되지 않을 수 있다.

## Findings / 결과

The initial 128-frame FFT and projection blocks changed all 14 GMD
feature arrays (maximum difference 4.77e−7). Retain the original
1,500-frame projection groups and the final short matrix, including
a one-row tail. Process only the FFTs in 128-frame batches, reuse one
magnitude buffer, keep the Hann window read-only and apply scaling
and log operations in place. The source candidate matched all 74
recordings and 60 synthetic boundaries at six sample rates byte for
byte. The table gives baseline → source candidate, decimal MB and ms.

첫 실험에서 FFT와 행렬 곱을 모두 128프레임씩 처리하니 GMD 14개
배열 모두 달라졌다. 최대 차이는 4.77e−7이었다. 최종 소스에서는 행렬
곱을 기존 1,500프레임과 마지막 잔여 행 단위로 유지하고 FFT만
128프레임으로 나눴다. 크기 배열을 재사용하고 읽기 전용 Hann 창을
보관하며 배율과 로그 연산은 결과 배열에 직접 적용한다. 녹음 74개와
6개 표본율의 합성 경계값 60건에서 바이트 단위로 일치했다.
표는 기존 → 변경 순서이며 MB는 100만 바이트 단위다.

| Input / 입력 | Median peak MB / 최대 할당 중앙값 | Reduction / 감소 | Elapsed ms / 경과 | CPU ms | Feature SHA-256 prefix / 특징 해시 |
|---|---:|---:|---:|---:|---|
| GuitarSet 60 | 9.812 → 5.933 | 39.5% | 5.014 → 4.973 | 5.011 → 4.969 | c9f7a9a63bafd68d |
| GMD 14 | 27.509 → 16.255 | 40.9% | 17.904 → 18.248 | 18.007 → 18.391 | a2c1e541745b144f |

At 256 frames or less the final implementation skips the extra buffer.
A warm 3 s mono float32 input at 22,050 Hz (NumPy default RNG seed 182,
standard normal) took 1.517 → 1.513 MiB traced peak. The GMD run took
1.9% longer, inside the 5% limit. No general speedup claim.

최종 구현은 256프레임 이하면 추가 버퍼를 생략한다. 22,050Hz 단일 채널
3초 합성 입력의 예열 후 최대 할당량은 1.517→1.513MiB였다. GMD에서는
시간이 1.9% 늘었다. 허용 범위 5% 이내이며 전반적인 속도 개선 주장은 하지 않는다.

## Replay / 재현

Use a trusted source checkout and the local archives listed above.
Omit `--production` for the research implementation or use `--first`
instead to reproduce the rejected trial. The last mode reports mismatches
without failing. The other modes require exact parity.

신뢰하는 소스 체크아웃과 위 로컬 압축 파일을 사용한다. 실험 구현을
검사하려면 마지막 옵션을 빼고, 기각한 첫 실험은 대신 `--first`를
붙인다. 첫 실험만 불일치를 보고하고 계속하며 나머지는 완전 일치를
요구한다.

```sh
dir=$(mktemp -d)
git show 582caa6:scripts/models/beat_this.py > "$dir/beat_this.py"
OPENBLAS_NUM_THREADS=1 PYTHONPATH=scripts .venv/bin/python -B research/pack_cost_round.py \
  "$guitarset" "$jams" "$gmd_long" "$gmd_midi" --baseline "$dir/beat_this.py" --production
```
