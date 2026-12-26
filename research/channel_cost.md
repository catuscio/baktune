# Model input channel selection / 모델 입력 채널 선택

Source experiment, 2026-12-20. The optional beat and string adapters keep the
channel with the largest sum of squares, taking the first on ties. They retain
its polarity. The mono path now returns the only channel directly. For long
C-contiguous stereo float32 or float64 inputs, each block of 65,536 frames
starts with the previous sum. Independently summing blocks can reverse a close
decision. Other layouts retain NumPy's original reduction and allocation,
including column-major inputs where the summation order differs.

개발 소스 실험이다. 선택형 박자·현악기 모델은 제곱합이 큰 채널을 극성 그대로
사용하고 동률이면 첫 채널을 고른다. 모노는 계산 없이 그대로 반환한다. 긴
C 연속 스테레오 float32·float64 입력은 65,536프레임씩 처리하며 이전 누적값을
첫 행에 넣어 합산 순서를 지킨다. 블록 합을 따로 더하면 근소한 차이에서 승자가
바뀔 수 있다. 열 우선 배열 등 다른 배치는 기존 합산과 메모리 할당을 유지한다.

## Measurement / 실측

Apple Silicon, Python 3.12.13, NumPy 2.5.5. Original `scripts/models/runtime.py`
SHA-256 prefix `fa20c661` → `c8548545`. Each cell compares the original
expression with the candidate on 60 s of synthetic float32 samples, seed 302.
Separate process per condition. Time is the median of seven calls. RSS is
the increase in process high-water mark over the resident input. Peak allocation
uses a separate eighth call under tracemalloc. MB means 1,000,000 bytes.

기존 식과 개선 코드를 60초 합성 float32 입력으로 비교했다. 조건마다 새
프로세스에서 7회 중앙 시간을 측정했다. RSS는 입력 생성 직후 대비 프로세스
최고 상주 메모리 증가분이다. 8번째 호출에서 tracemalloc 최대 할당량을
별도로 측정했다. MB는 100만 바이트다.

| Channels / 채널 | kHz | Time / 시간 (ms) | Extra RSS / 추가 RSS (MB) | Peak / 최대 할당 (bytes) |
|---|---:|---:|---:|---:|
| Mono | 44.1 | 0.508 → <0.001 | 10.617 → 0 | 10,585,096 → 96 |
| Mono | 96 | 1.000 → <0.001 | 23.085 → 0 | 23,041,096 → 96 |
| Mono | 384 | 4.074 → <0.001 | 92.193 → 0 | 92,161,096 → 96 |
| Stereo | 44.1 | 12.751 → 12.758 | 21.201 → 0.557 | 21,169,100 → 525,820 |
| Stereo | 96 | 27.846 → 28.093 | 46.121 → 0.590 | 46,081,100 → 525,820 |
| Stereo | 384 | 111.285 → 111.525 | 184.353 → 0.557 | 184,321,100 → 525,820 |

All six selected channel indices and SHA-256 digests matched. All three stereo
power vectors matched byte for byte. Stereo medians were slightly slower
(under 1%). The probe excludes file decoding, inference and app startup.
It loads no packs. RSS may vary with allocator reuse.

여섯 조건의 선택 채널 번호와 SHA-256, 스테레오 세 조건의 누적값 바이트가
모두 일치했다. 스테레오 시간 중앙값은 1% 미만 늘었다. 파일 디코딩·모델
추론·앱 시작은 제외했고 팩을 불러오지 않았다. RSS는 메모리 재사용에 따라 달라진다.

## Reproduction / 재현

Run at the repository root. Compare `channel`, `power` and `sha256` within
each pair. 저장소 루트에서 실행하고 각 쌍의 세 필드를 비교한다.

```sh
export PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1
for channels in 1 2; do
  for rate in 44100 96000 384000; do
    for mode in original candidate; do
      .venv/bin/python -B research/channel_cost.py "$mode" "$rate" "$channels"
    done
  done
done
.venv/bin/python -B -m unittest test_model_transport
```
