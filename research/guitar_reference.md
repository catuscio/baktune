# Microphone guitar references · 기타 마이크 비교

Research snapshot with SHA-256 prefixes guitar_attack d8ff03ba,
core/events 42d9f237 and performance_analysis 608744a2. No models,
retiming, resampling, audio edits or parameter fitting. This comparison
uses recordings already available for development.

위 해시로 고정한 개발 소스와 기존 연구용 녹음을 사용했다. 모델,
시각 이동, 재표본화, 오디오 편집, 매개변수 학습은 없다.

- [GuitarSet v1.1.0](https://zenodo.org/records/3371780) by Xi, Bittner,
  Pauwels, Ye and Bello, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  Use the mono microphone, annotation BPM and the [same grouping](guitar_contacts.py).
  Retain the first note_midi time and the next time more than 35 ms after
  the last retained time. Use strum for comp and picked for solo. Keep
  both [reported timing issues](https://github.com/marl/GuitarSet/issues/5)
  in the primary result. The exclusion sensitivity check drops both takes
  and leaves every other label unchanged.
  모노 마이크와 주석 BPM을 쓴다. 첫 음을 남기고 직전 유지 음에서
  35ms를 초과한 다음 음을 남긴다. 반주는 strum, 솔로는 picked로
  처리한다. 주석 문제 두 건도 전체에 포함하며 별도 비교에서만 두 녹음을
  제외한다. 주석은 이동하지 않는다.
- [AG-PT-set](precise_guitar.md) test uses 16 mono files from four players,
  picked at 100 BPM and original sample labels. Reuse the SHA-256 checks
  from precise_guitar. The separate test-rest command uses 319 recordings
  after the documented manifest mismatch is quarantined.
  기존 테스트는 4명 16개 모노 파일과 표본 단위 주석, 100 BPM picked를
  쓴다. 기존 SHA-256 검사를 유지한다. 별도 test-rest 명령은 목록과
  불일치한 파일을 빼고 319개를 검사한다.

Use [the reference detector settings](bass_reference.md). aubio default
uses 1024/256 frames and built-in delay compensation. librosa onset_detect
uses its default 512-sample hop. Each method gets the original sample
rate. Different frame steps influence precise timing. Only BakTune uses
style and tempo. Match chronologically within each take without reuse,
separately at each tolerance. Pool counts for F1, precision and recall.
Δ is BakTune minus each reference in percentage points at ±5 ms.
Resample players in pairs, 4,000 draws with seed 348691. Percentile
intervals from six or four players are descriptive.

[비교기 설정](bass_reference.md)은 aubio 기본 방식의 창 1024·간격 256과
자체 지연 보상, librosa onset_detect의 기본 간격 512다. 원래 표본율을
쓰며 분석 간격 때문에 정밀 시각에 차이가 날 수 있다. 주법과 템포는
박튠만 활용한다. 허용 오차마다 녹음별 시간순 일대일 대응을 다시 구하고
수를 합산해 F1, 정밀도, 재현율을 계산한다. Δ는 ±5ms 박튠과 비교기의
F1 차이(%p)다. 시드 348691로 연주자를 짝지어 4,000회 재표집했다.
연주자가 6명 또는 4명뿐이므로 백분위 구간은 참고용이다.

Signed errors use detection minus label, in milliseconds, only among ±50 ms
pairs. Positive means late. An early duplicate can claim a label. Wide
windows and rhythmic repetition can hide shifts through neighboring
matches. These estimates cannot justify a global delay correction.

부호 있는 오차는 ±50ms 대응에 한해 검출 시각에서 주석 시각을 뺀 ms다.
양수면 늦다. 앞선 중복 검출이 정답을 차지하거나 반복 리듬의 이웃 음이
대신 대응할 수 있다. 일괄 시각 보정의 근거로 삼지 않는다.

## Results · 결과

F1, P and R are percentages. Error percentiles, mean and population
standard deviation use ms. P and R use ±5 ms.
F1과 정밀도 P, 재현율 R은 백분율이다. 오차 백분위와 평균, 모집단
표준편차는 ms다. P와 R은 ±5ms 기준이다.

| Split / 분할 | Method | Markers | F1 ±2/5/10/30/50 | P/R | Δ95% |
| --- | --- | ---: | --- | --- | --- |
| GS 360 | BakTune | 37594 | 4.307/20.497/60.288/80.423/82.275 | 20.165/20.840 | — |
| GS 360 | aubio | 57822 | 7.297/20.542/40.476/53.109/66.561 | 16.732/26.596 | -1.855/1.729 |
| GS 360 | librosa | 53207 | 11.285/28.382/52.902/72.794/73.877 | 23.893/34.948 | -12.708/-3.710 |
| strum 180 | BakTune | 20042 | 6.456/21.557/54.057/76.661/78.569 | 21.759/21.358 | — |
| strum 180 | aubio | 28299 | 9.142/23.531/44.407/61.394/70.795 | 20.255/28.072 | -4.756/0.828 |
| strum 180 | librosa | 25552 | 12.216/29.862/54.352/75.378/76.779 | 26.863/33.616 | -15.751/-3.055 |
| picked 180 | BakTune | 17552 | 1.713/19.218/67.813/84.966/86.750 | 18.345/20.178 | — |
| picked 180 | aubio | 29523 | 5.321/17.339/36.266/44.234/62.026 | 13.356/24.709 | 0.144/3.414 |
| picked 180 | librosa | 27655 | 10.304/26.822/51.375/70.071/70.818 | 21.150/36.652 | -13.131/-4.019 |
| AG 16 | BakTune | 654 | 87.192/93.556/95.465/95.625/95.784 | 89.908/97.512 | — |
| AG 16 | aubio | 935 | 33.810/64.109/68.791/71.391/78.414 | 52.727/81.758 | 19.605/35.805 |
| AG 16 | librosa | 1201 | 1.885/10.865/38.581/66.851/66.851 | 8.160/16.252 | 78.108/85.220 |
| AG 319 | BakTune | 14810 | 89.530/93.303/93.859/94.038/94.266 | 88.332/98.866 | — |
| AG 319 | aubio | 26031 | 24.063/48.977/55.248/59.914/67.162 | 36.937/72.665 | 34.623/50.925 |
| AG 319 | librosa | 25010 | 1.747/11.882/41.410/69.165/69.180 | 9.084/17.170 | 79.173/85.409 |

| Split / 분할 | Method | Signed 10/50/90% / 부호 있는 오차 | Mean / 평균 | SD / 표준편차 |
| --- | --- | --- | ---: | ---: |
| GS 360 | BakTune | -12.948/-6.987/-0.746 | -6.302 | 9.712 |
| GS 360 | aubio | -41.449/-7.191/0.873 | -12.536 | 16.66 |
| GS 360 | librosa | -30.557/2.474/11.643 | -2.73 | 16.598 |
| strum 180 | BakTune | -14.694/-6.662/4.363 | -5.685 | 11.008 |
| strum 180 | aubio | -35.548/-6.609/3.512 | -9.496 | 15.292 |
| strum 180 | librosa | -18.552/3.402/13.039 | 0.849 | 14.051 |
| picked 180 | BakTune | -11.629/-7.255/-3.268 | -6.978 | 8.004 |
| picked 180 | aubio | -44.606/-7.792/-1.801 | -16.254 | 17.489 |
| picked 180 | librosa | -36.346/1.191/10.247 | -6.819 | 18.258 |
| AG 16 | BakTune | -0.271/0.167/1.708 | 0.478 | 1.886 |
| AG 16 | aubio | -37.688/1.542/4.475 | -4.132 | 15.456 |
| AG 16 | librosa | -35.183/6.104/12.583 | -3.084 | 18.849 |
| AG 319 | BakTune | -0.396/0.250/1.292 | 0.449 | 2.276 |
| AG 319 | aubio | -35.388/1.729/4.896 | -4.735 | 15.751 |
| AG 319 | librosa | -33.250/6.917/12.708 | -0.423 | 17.386 |

GuitarSet contains 36,377 grouped labels, 20,419 strum and 15,958 picked.
At ±5 ms librosa leads the pooled microphone comparison, while BakTune
has the highest pooled F1 at ±10, 30 and 50 ms. The AG subsets have 603
and 13,232 labels respectively and a very different timing distribution. A single offset would
move these near-zero AG matches as well. The scores describe detector
and annotation agreement, without judging edit quality.

GuitarSet에는 묶은 주석 36,377개가 있으며 반주 20,419개와 솔로
15,958개다. 전체 마이크 합산 ±5ms는 librosa가 가장 높고 ±10/30/50ms는
박튠이 가장 높다. AG 두 집합은 각각 603개와 13,232개 주석이며 오차 분포가 다르다. 일괄 시차를
적용하면 AG의 0ms 부근 대응도 움직인다. 점수는 검출과 주석의 일치도이며
편집 품질은 평가하지 않았다.

## Annotation sensitivity · 주석 민감도

Each triple gives F1 at ±5 and ±50 ms, then median signed error in ms.
각 칸은 ±5ms F1, ±50ms F1, 부호 있는 오차 중앙값(ms) 순서다.

| Cases / 조건 | Labels | BakTune | aubio | librosa |
| --- | ---: | --- | --- | --- |
| 358 recordings | 36240 | 20.530/82.359/-6.990 | 20.581/66.628/-7.191 | 28.468/73.951/2.483 |
| 178 strum | 20282 | 21.625/78.694/-6.664 | 23.633/70.962/-6.610 | 30.043/76.950/3.424 |
| 04_BN3-154-E_comp | 74 | 10.345/58.621/-8.820 | 11.382/47.154/-7.505 | 8.368/55.230/-13.627 |
| 04_Jazz1-200-B_comp | 63 | 16.107/68.456/-4.687 | 12.500/57.955/-5.934 | 11.765/61.176/-3.519 |

## Reproduction · 재현

Use an isolated environment as in [the bass reference](bass_reference.md).
Set SOURCE to the snapshot root containing scripts and assets/player.
GS holds the six consecutive 60-member microphone ZIPs in the original
archive order, named audio, validation, test, confirm, next-a and next-b
with .zip suffixes. The script checks annotation MD5 and hashes each
ordered sequence of filename, NUL and uncompressed WAV bytes. Keep the
per-take reports private. The separate test-rest run requires the fully
populated local AG ZIP. It is outside the 16-file table above.

[베이스 비교](bass_reference.md)와 같은 격리 환경에서 SOURCE를 scripts와
assets/player가 들어 있는 소스 사본으로 설정한다. GS에는 원래 순서대로
60개씩 나눈 마이크 ZIP 여섯 개를 위 이름으로 둔다. 주석 MD5와 각 묶음의
파일명·NUL·압축 해제 WAV 바이트를 차례로 연결한 SHA-256을 확인한다.
녹음별 결과는 로컬에 둔다. 남은 test-rest 실행에는 모든 대상 파일을
확보한 AG ZIP이 필요하다. 위 16개 표에 섞지 않는다.

```sh
d=$(mktemp -d)
export PYTHONPATH="$SOURCE/scripts" OPENBLAS_NUM_THREADS=1 NUMBA_CACHE_DIR="$d/numba"
python -B research/guitar_reference.py --guitarset "$GS" --annotations "$ANN" --output "$d/gs.jsonl"
python -B research/guitar_reference.py --ag "$AG" --output "$d/ag.jsonl"
python -B research/guitar_reference.py --summarize "$d/gs.jsonl"
python -B research/guitar_reference.py --summarize "$d/ag.jsonl"
# Optional verified remaining test files / 검증한 나머지 테스트 파일 선택 실행
python -B research/guitar_reference.py --ag "$AG" --audio-zip "$AG/audio.zip" --output "$d/rest.jsonl"
python -B research/guitar_reference.py --summarize "$d/rest.jsonl"
```
