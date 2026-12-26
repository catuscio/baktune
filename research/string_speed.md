# String measurement cost / 현악 분석 비용

Source comparison, SHA-256 prefixes for events 42d9f237 → c2b7ba72,
guitar_attack d8ff03ba → 841d854a and performance_analysis
5b721ba2 → a9f27a4d. Each channel is contiguous before overlapping
FFT windows. Intermediate arrays are reused and RMS reduction works
in bounded blocks. A smaller FFT batch changed intermediate values
in some cases and was dropped. FFT sizes, batches and thresholds stay fixed.
소스 비교다. 겹치는 FFT 창을 만들기 전에 채널별 표본을 연속 배치하고
임시 배열을 재사용했다. RMS는 구간별로 계산한다. FFT 묶음을 줄이는
실험에서 일부 중간값이 달라져 기각하고 창 크기·묶음·임계값을 유지했다.

Local macOS lightweight Python 3.12.13, NumPy 2.5.5, SciPy 1.18.1.
60 s synthetic PCM16, 100 BPM, five fresh processes per cell and version,
alternating order. Median CPU for `_measure` includes reading, without
interpreter startup or planning. Peak resident memory covers the whole
process through measurement, in MiB. Concurrent development work and
allocator state can affect both numbers. No models, app or player timings.
로컬 macOS 경량 런타임에서 60초 합성 PCM16을 100 BPM으로 측정했다.
버전 순서를 바꿔 조건별 새 프로세스 5회 중앙값을 구했다. CPU 시간은
읽기를 포함한 측정 단계만, 최대 상주 메모리는 측정까지 프로세스 전체다.
동시 작업과 할당 상태에 따라 달라진다. 모델·앱·플레이어는 제외했다.

| kHz | Channels / 채널 | Style / 주법 | CPU ms | Peak MiB / 최대 |
|---:|---:|---|---:|---:|
| 48 | 1 | finger | 161→158 | 108.6→91.9 |
| 48 | 1 | strum | 234→212 | 106.4→90.4 |
| 48 | 1 | picked | 247→233 | 106.9→89.6 |
| 48 | 2 | finger | 583→296 | 140.6→126.3 |
| 48 | 2 | strum | 686→401 | 146.9→115.6 |
| 48 | 2 | picked | 729→416 | 147.0→114.5 |
| 96 | 2 | finger | 856→604 | 144.8→133.1 |
| 96 | 2 | strum | 1,225→856 | 150.9→117.7 |
| 96 | 2 | picked | 1,208→830 | 151.0→117.2 |

All 45 synthetic pairs and 82 cached public recordings matched exactly by
digest of positions, 5 ms envelope, attack levels, body mappings and edit
eligibility. [IDMT 17 and the first five FiloBass stems](bass_next.md) gave
1,001 and 5,900 markers. [GuitarSet microphone first 60](guitar_reference.md)
gave 5,993 markers (picked for solo and strum for comp). All used 100 BPM
without a grid. Single-run CPU for the stereo FiloBass group fell from
16.48 to 8.17 s. Mono GuitarSet varied across runs (6.89→6.96 s first,
7.16→6.34 s median of three). These are equivalence checks, with no
claim about label accuracy. In a separate stress check, 712 generated
inputs per runtime (8–384 kHz, mono and stereo, partial blocks and
noncontiguous views) matched down to pre-threshold flux, markers and
RMS in both development and lightweight Python.
합성 45쌍과 공개 녹음 82개에서 위치·5ms 음량·어택 크기·바디 대응·편집
가능 여부의 해시가 일치했다. IDMT 17곡 1,001개, FiloBass 앞 5곡 5,900개,
GuitarSet 마이크 앞 60곡 5,993개 마커다. 전부 그리드 없이 100 BPM을
썼고 솔로는 피크, 반주는 스트럼으로 분석했다. 스테레오 FiloBass CPU는
1회 16.48→8.17초, 모노 GuitarSet은 첫 회 6.89→6.96초, 3회 중앙값
7.16→6.34초였다. 주석 정확도를 평가한 결과는 아니다. 별도 검사에서
8~384kHz 모노·스테레오, 마지막 불완전 블록과 비연속 배열 등 712개씩
개발·경량 환경 모두 임계값 적용 전 플럭스와 마커·RMS가 정확히 일치했다.

## Reproduce / 재현

Use the lightweight interpreter and frozen scripts folders above.
Choose a fresh path per format. Repeat for each style, alternating versions.
위 경량 인터프리터와 두 소스 폴더를 사용한다. 형식별로 빈 경로를 정하고
주법별로 실행 순서를 바꿔 반복한다.

```sh
"$PY" -EsB research/string_speed.py "$WAV" --generate 48000 2
"$PY" -EsB research/string_speed.py "$WAV" --scripts "$BASE" --style finger
"$PY" -EsB research/string_speed.py "$WAV" --scripts "$NEW" --style finger
```
