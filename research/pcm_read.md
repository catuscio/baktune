# WAV read memory / WAV 읽기 메모리

Source test of `assets/player/audio_io.py`, SHA-256 prefixes 13d61a8f →
c2bd4442. Conversions fill the requested array in blocks of 262,144
interleaved samples. One input block occupies at most 2 MiB, or 768 KiB
for PCM24. Matching native FLOAT, DOUBLE and PCM32 use a checked direct
read on little-endian machines. Partial reads raise an error. The output
array still scales with the requested duration. Raw PCM copying, metadata,
writers and optional decoders are unchanged.

소스 판독기의 변환은 채널을 교차 배치한 샘플 262,144개씩 출력 배열에
기록한다. 입력 블록은 최대 2MiB이며 PCM24는 768KiB다. 리틀 엔디언에서
출력 자료형이 일치하는 FLOAT·DOUBLE·PCM32는 출력 버퍼로 직접 읽고
읽은 길이를 검사한다. 중간에 잘리면 오류를 낸다. 결과 배열은 요청한
길이에 비례한다. 원본 PCM 복사·메타데이터·저장·선택 디코더는 그대로다.

## Local measurement / 로컬 실측

Apple silicon, macOS 27.2.1, Python 3.12.13, NumPy 2.5.5. Each path
ran in a separate child process. We alternated order by case and compared
SHA-256 of every output with the prior full-buffer calculation. Seed 855,
one synthetic second repeated. Each column reports the median of three
runs. Each run reports median read wall time over N repetitions and peak
process RSS including Python, NumPy and output. Seeking, hashing and
opening the file are outside the timer. All rows are stereo except the
first. Timing is for local, repeatedly read files.

경로별 별도 프로세스에서 조건마다 실행 순서를 바꾸고, 시드 855로 생성한
1초를 반복해 읽었다. 모든 출력의 SHA-256을 기존 전체 버퍼 계산과 비교했다.
각 회차는 N회 읽기의 경과 시간 중앙값과 프로세스 최대 RSS를 기록했다.
표는 3회차의 지표별 중앙값이다. 시간에서 파일 열기·탐색·해시를 제외했다.
메모리에는 파이썬·NumPy·출력 배열이 포함된다. 첫 행만 모노이며 나머지는
스테레오다. 같은 로컬 파일을 반복해서 읽은 수치다.

| kHz / s | Input → output / 입출력 | N | ms before → after / 전후 | MiB before → after / 전후 |
|---|---|---:|---:|---:|
| 44.1 / 14 mono | PCM24 → float32 | 51 | 0.381 → 0.429 | 40.05 → 36.88 |
| 48 / 14 | PCM24 → float32 | 41 | 0.845 → 0.880 | 47.83 → 39.53 |
| 44.1 / 60 | PCM24 → float32 | 13 | 3.771 → 3.757 | 89.12 → 54.55 |
| 384 / 60 | PCM24 → float32 | 5 | 35.940 → 35.570 | 516.97 → 211.03 |
| 96 / 58 | PCM24 → float64 | 5 | 9.894 → 8.559 | 193.06 → 119.41 |
| 48 / 14 | FLOAT → float32 | 41 | 0.182 → 0.123 | 43.78 → 38.73 |
| 384 / 60 | FLOAT → float32 | 5 | 12.856 → 10.034 | 385.06 → 209.31 |
| 44.1 / 14 | PCM16 → float32 | 51 | 0.522 → 0.409 | 45.50 → 39.34 |
| 48 / 14 | PCM24 → int32 | 41 | 0.462 → 0.472 | 42.58 → 39.50 |
| 44.1 / 14 | PCM32 → float32 | 41 | 0.580 → 0.463 | 47.80 → 39.34 |
| 48 / 14 | FLOAT → float64 | 41 | 0.315 → 0.306 | 49.09 → 45.88 |

Exploratory blocks of 64, 256, 512 and 1024 Ki samples showed no
consistent speed advantage for larger blocks. The 256 Ki choice kept
peak memory low with fewer reads than 64 Ki. At 384 kHz the PCM24 case
saved 59.2% of RSS. Short PCM24 reads cost up to 0.048 ms more in the
table. Run-to-run variation exceeded that difference. Cold disks, app
launch, inference, concurrent readers and end-to-end playback were not timed.

64·256·512·1024 × 1024샘플을 비교했을 때 큰 블록의 일관된 속도 이점은
없었다. 64보다 읽기 횟수가 적고 최대 메모리가 낮은 256을 선택했다.
384kHz PCM24에서 RSS가 59.2% 감소했다. 표의 짧은 PCM24 읽기는 최대
0.048ms 늘었고 회차 간 편차는 이보다 컸다. 디스크 최초 접근·앱 실행·추론·
동시 읽기·전체 재생 시간은 측정하지 않았다.

## Reproduce / 재현

All 16,777,216 signed PCM24 codes matched at float32, float64 and int32.
720 range comparisons covered WAV and WAVEX, 1/2/3/12 channels, six input
types, three outputs and five ranges. Unit tests also truncate after open,
split frames across blocks, and check cursor positions. The script uses a
temporary WAV of up to 176 MiB and exits on any mismatch. Run three times
for the table. Each result ends in old and new [milliseconds, MiB].

PCM24 전 범위를 세 출력 형식에서 비트 단위로 대조했다. WAV·WAVEX ×
1·2·3·12채널 × 입력 6종 × 출력 3종 × 구간 5종의 720건도 일치했다.
단위 검사에는 연 뒤의 잘림, 블록 경계에 걸친 프레임, 파일 위치가 포함된다.
임시 WAV는 최대 176MiB이며 차이가 있으면 중단한다. 표를 재현하려면
3회 실행한다. 각 행 끝 두 값은 이전과 현재의 [밀리초, MiB]다.

```sh
export PYTHONPATH=assets/player OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python -B -m unittest test_audio_io test_stems
for i in 1 2 3; do python -B research/pcm_read.py || exit 1; done
```
