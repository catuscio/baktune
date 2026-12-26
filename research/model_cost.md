# 선택 팩 실행 비용 / Optional model cost

개발 소스 실험입니다. 설치만으로 모델을 실행하지 않습니다. 합성 입력과 별도 임시 HOME에서 검증한 로컬 팩만 사용했습니다. 실제 연주 승인이나 앱 전체의 속도를 측정한 결과가 아닙니다.

Source experiment only. Installation alone enables nothing. The timing probe uses synthetic inputs and verified local packs in disposable homes. It measures optional inference, not approval or end-to-end app speed.

## 방법 / Method

- Apple Silicon, bundled Python 3.12 with `-EsB`, NumPy 2.5.5, SciPy 1.18.1, CPU ONNX Runtime 1.32.0. Run from the repository root, using an absolute path for the interpreter and a directory of already acquired packs. No pack fetch. Drum Bleed requires its separate file.
- Apple Silicon용 번들 Python으로 저장소 루트에서 실행합니다. Python과 보유한 팩 폴더의 절대 경로를 지정합니다. 다운로드는 없으며 Drum Bleed는 별도 파일이 필요합니다.
- Baseline / 기준 SHA-256 prefixes in `model_inference.py`, `models/runtime.py`, `models/beat_this.py` order are `9a9fa1f2 / d9254291 / 419f83da`. Candidate / 개선안 `9ee90066 / 48872c52 / 712e0925`. The uncapped exploratory run used `6a7d505b` for the last file, before catching spurious BLAS flags and rejecting invalid features explicitly. 제한 전 탐색에서는 마지막 파일에 BLAS 경고 처리와 결과 유효성 확인을 추가하기 전 버전을 썼습니다.
- Each case has a fresh parent and four timed calls. The first includes lazy imports after setup. Warm values are medians of the following three calls. Each call starts a fresh worker. CPU sums parent and child user and system time. RSS is the child high-water mark in decimal MB across the four trials. It excludes parent memory, including mel preparation moved there. No filesystem cache flush. Shared development machine, fixed order, small sample.
- 조건별 새 부모 프로세스에서 설치 후 첫 호출과 이어지는 세 호출의 중앙값을 구했습니다. 호출마다 새 자식 프로세스를 띄웁니다. CPU는 부모와 자식의 사용자·시스템 시간 합계입니다. RSS는 네 실행 중 자식의 최대 상주 메모리이며 부모로 옮긴 멜 계산 메모리는 제외했습니다. 디스크 캐시를 비우지 않았고 병행 작업이 있어 특히 첫 호출의 편차가 큽니다.

```sh
for case in small:16 full:16 ensemble:16 small:60 full:60 ensemble:60 bass:168 guitar:168 drums:16; do
  OPENBLAS_NUM_THREADS=1 "$PYTHON" -EsB -c 'import runpy, sys; sys.path.insert(0,"scripts"); runpy.run_path("research/model_cost.py",run_name="__main__")' "$PACKS" "${case%:*}" "${case#*:}" --repeat 4
done
```

## 비교 / Comparison

Beat inputs are mono 44.1 kHz float32. Strings include reading three 56 s cores with the original one-second context and ownership rules. Drum input is 2,048 synthetic feature rows regardless of duration argument. Setup, file generation, DSP detection and user interface are outside the timer.

박자 입력은 모노 44.1 kHz float32입니다. 현악기는 기존 1초 문맥과 구간별 귀속 규칙대로 56초씩 세 구간을 읽는 시간도 포함합니다. 드럼은 길이 인자와 관계없이 합성 특징 2,048행입니다. 설정, 파일 생성, DSP 검출, UI는 측정에서 제외했습니다.

### 기존 번들 기준 → 경량 번들 개선안 / Original baseline → optimized slim bundle

| Mode | First s / 첫 실행 | Warm s / 반복 | CPU s / 반복 | Worker RSS MB / 최대 |
|---|---:|---:|---:|---:|
| Small 16 | 2.50 → 0.83 | 2.43 → 0.81 | 7.19 → 0.87 | 464 → 305 |
| Full 16 | 2.71 → 1.08 | 3.06 → 1.01 | 7.18 → 1.18 | 728 → 498 |
| Ensemble 16 | 3.51 → 1.29 | 3.37 → 1.28 | 8.12 → 1.86 | 753 → 562 |
| Small 60 | 3.28 → 1.31 | 3.17 → 1.27 | 8.75 → 2.05 | 476 → 307 |
| Full 60 | 3.58 → 1.75 | 3.67 → 1.59 | 9.16 → 2.90 | 748 → 495 |
| Ensemble 60 | 4.53 → 2.42 | 5.00 → 2.36 | 12.00 → 4.63 | 768 → 570 |
| Bass 168 | 8.91 → 1.69 | 8.30 → 1.79 | 22.08 → 3.81 | 306 → 160 |
| Guitar 168 | 8.28 → 1.80 | 7.97 → 1.64 | 22.99 → 3.57 | 308 → 152 |
| Drums | 0.78 → 0.47 | 0.76 → 0.51 | 3.10 → 0.19 | 182 → 81 |

### 동일 런타임의 소스 대조 / Same-runtime controls

반복 시간과 CPU 초 단위 중앙값입니다. 각 열은 해당 런타임에서 기존 소스 → 개선 소스입니다. A는 기존 번들 기본값, B는 같은 번들에서 OpenBLAS 스레드 1개, C는 경량 번들과 OpenBLAS 스레드 1개입니다.

Each cell compares old → new source on the same interpreter. Warm wall and CPU medians in seconds. A uses original bundle defaults, B the original bundle with one OpenBLAS thread, C the slim bundle with one OpenBLAS thread.

| Mode | A wall | A CPU | B wall | B CPU | C wall | C CPU |
|---|---:|---:|---:|---:|---:|---:|
| Small 16 | 2.43 → 1.11 | 7.19 → 3.74 | 2.21 → 1.15 | 2.24 → 1.25 | 0.90 → 0.81 | 0.91 → 0.87 |
| Full 16 | 3.06 → 1.54 | 7.18 → 3.96 | 2.50 → 1.28 | 2.69 → 1.68 | 1.09 → 1.01 | 1.23 → 1.18 |
| Ensemble 16 | 3.37 → 1.79 | 8.12 → 4.80 | 3.03 → 1.79 | 3.49 → 2.56 | 1.45 → 1.28 | 1.86 → 1.86 |
| Small 60 | 3.17 → 1.74 | 8.75 → 5.10 | 3.07 → 2.03 | 3.73 → 2.78 | 1.56 → 1.27 | 2.12 → 2.05 |
| Full 60 | 3.67 → 2.11 | 9.16 → 6.36 | 3.89 → 2.13 | 4.96 → 3.75 | 1.93 → 1.59 | 2.88 → 2.90 |
| Ensemble 60 | 5.00 → 3.20 | 12.00 → 8.48 | 4.28 → 2.84 | 6.24 → 5.63 | 2.88 → 2.36 | 4.68 → 4.63 |
| Bass 168 | 8.30 → 3.44 | 22.08 → 9.92 | 7.25 → 2.81 | 7.86 → 4.63 | 3.34 → 1.79 | 4.07 → 3.81 |
| Guitar 168 | 7.97 → 3.01 | 22.99 → 10.24 | 7.10 → 2.80 | 7.69 → 4.58 | 3.43 → 1.64 | 4.16 → 3.57 |
| Drums | 0.76 → 0.76 | 3.10 → 2.67 | 0.65 → 0.65 | 0.36 → 0.36 | 0.50 → 0.51 | 0.21 → 0.19 |

경량 번들과 소스 변경을 합쳐도 반복 처리 시간은 최대 약 4.9배 개선됐습니다. 같은 경량 번들에서 소스만 바꾸면 드럼 시간은 0.50초에서 0.51초로, Full 60초의 CPU는 2.88초에서 2.90초로 변했습니다. 이 정도 차이는 표본이 작아 우열을 판단하기 어렵습니다.

The largest combined warm wall speedup was about 4.9×. On the slim interpreter alone, drum wall rose from 0.50 to 0.51 s and Full 60 s CPU from 2.88 to 2.90 s. These small differences are inconclusive with three repeats.

## 검증과 한계 / Checks and limits

- 실행마다 SHA-256으로 비교한 최종 JSON이 9개 조건 각각에서 모두 일치했습니다. 별도 GuitarSet 공개 녹음 점검에서는 121번째부터 시작하는 묶음의 첫 마이크 파일을 필요 길이만큼 반복했습니다. Small 16초, Full·Ensemble 각 60초, 기타·베이스 각 56초로 ONNX 반환 배열 80개 묶음이 개발용 Python에서 바이트 단위로 같았습니다. 베이스 경로는 계산 동등성 확인용이며 실제 베이스 정확도 자료는 아닙니다.
- Final JSON digests matched within each of nine cases. A separate development-Python probe looped the first mono mic file from the GuitarSet slice starting at member 121. All 80 ORT call outputs were byte-identical for Small 16 s, Full and Ensemble 60 s each, guitar and bass 56 s each. Guitar input tests bass adapter parity only. See [public input provenance](pack_comparison.md).
- 기존 엔진의 SciPy로 멜 특징을 만들고 길이와 유한성을 검사한 출력을 디코딩합니다. ONNX 로딩과 실행은 임시 자식에서만 진행합니다. CPU 메모리 재사용을 켜고 유휴 스핀을 끄며 박자 3개, 현악기 4개, 드럼 2개 스레드로 한정했습니다. 검증한 런타임의 압축은 256 KiB씩 해제합니다. 설치나 활성화를 자동화하지 않습니다.
- The parent reuses its SciPy front end and decodes shape-checked finite logits. Only the temporary child loads ORT. CPU arena on, spinning off, three beat threads, four string threads and two drum threads. Extraction copies verified runtime entries in 256 KiB blocks. No automatic install or activation.
- 긴 현악기 트랙 하나에만 익명 로컬 통신으로 작업자를 재사용합니다. 구간마다 60초 제한과 활성 상태 확인을 유지하고 자식이 원본 팩 해시를 다시 확인합니다. 중간 실패 시 부분 결과를 폐기하고 DSP로 돌아갑니다. 별도 임시 HOME에서 두 번째 구간 전 비활성화 및 런타임·기타 파일 손상, Ensemble의 필수 팩 세 개 개별 손상, 복구 후 재시도를 확인했습니다.
- One long string track can reuse one worker over anonymous local IPC. Each window retains the 60-second timeout, activation checks and child verification of pinned pack bytes. Any failure discards partial evidence. A disposable home exercised disablement and damage to the runtime or guitar file before window two, corruption of each required ensemble file, and recovery after restoration.
