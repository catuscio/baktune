# Acoustic guitar measurements / 어쿠스틱 기타 측정

2026-12-20 · Development comparison. [Inputs and credits](precise_guitar.md)
for [AG-PT-set](https://zenodo.org/records/10159492), Stefani and Turchet
et al., [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The [annotation study](https://domenicostefani.com/publications/2024AM-preciseonset.pdf)
motivates checking a tight tolerance. Reference A is `e955d16`.
The first B pass used guitar_attack SHA-256 prefix `d8ff03ba` and
precise_guitar `3e114a42`. The built-in detector combines waveform
onsets, log spectral change, an estimate of where sustained energy begins
and a check for damped clicks. All measurements here use the picked setting
and 100 BPM without a grid or a neural model.

With guitar_attack `841d854a` and performance_analysis `5a7a9543` the native
and resampled JSON results on all 516 extra clips matched the earlier B run
exactly. The independent comparison routines were not rerun in this pass.

AG-PT-set 네 주법에 대해 Preview 12와 개발 소스를 비교했다. 개발 버전은
파형과 로그 스펙트럼 변화, 에너지가 지속해서 상승하기 시작한 시점,
댐핑 잡음을 함께 검사한다. 피킹 설정, 100 BPM, 그리드 없이 기본 분석만
사용했다. 자료·주석과 출처는 위 링크에 있다.
후속 코드로 추가 516개를 다시 실행해 원본·재표본화 출력이 이전 B와 모두
일치했다. 후속 검사에서 외부 비교 루틴은 다시 실행하지 않았다.

## Expanded split / 추가 분할

Remove the one clip per player and technique already used in the
[28-file comparison](precise_guitar.md). Keep the same player and guitar
partition. Use natural harmonics, palm muting, bridge and soundhole picking.
Quarantine `acoustic_guitar_pitched_allstring1_soundholepick_mf_MicRos_20230202.wav`
on every path. Its ZIP member passes CRC but has 8,148,702 bytes in place of
the manifest's 7,603,110, with a different SHA-256. The other 544 WAVs passed
the metadata check. Only the 516 additional recordings enter the next table.
These share players with the earlier comparison. Score chronological
one-to-one matches independently at each tolerance, pooling event counts.

기존 28개 녹음과 한 파일을 제외했다. 해당 파일은 ZIP의 CRC가 맞지만
메타데이터와 크기·SHA-256이 달랐다. 나머지 WAV 544개의 해시를 확인했다.
연주자와 기타를 기존 기준으로 나누고 하모닉스·팜뮤트·브리지·사운드홀 피킹
추가 516개만 아래 표에 넣었다. 기존 평가와 연주자는 겹친다. 허용 오차마다
일대일 대응을 다시 계산하고 타격 수를 합산했다.

| Native-rate input / 원본 | Takes / 녹음 | Labels / 정답 | F1 ±2 ms | F1 ±5 ms | F1 ±30 ms | TP / FP / FN ±5 ms |
|---|---:|---:|---:|---:|---:|---|
| Development A / 개발 A | 197 | 10,059 | 83.37% | 90.86% | 92.21% | 9,868 / 1,795 / 191 |
| Development B / 개발 B | 197 | 10,059 | 86.15% | 91.82% | 93.10% | 9,877 / 1,578 / 182 |
| Test A / 시험 A | 319 | 13,232 | 82.63% | 92.02% | 93.03% | 13,043 / 2,074 / 189 |
| Test B / 시험 B | 319 | 13,232 | 89.53% | 93.30% | 94.04% | 13,082 / 1,728 / 150 |

The test ±5 ms take mean rose from 91.79% to 92.82%. The worst take
scored zero with both builds. In the 22,050 Hz PCM24 comparison the
same test labels gave 94.63% for A and 95.33% for B. The pinned
[MK Slicer](mkslicer.md) and [ReaBeatDetective](reabeat.md) routines
gave 87.18% and 83.07% using those resampled inputs. At ±30 ms the
scores were 95.37%, 95.85%, 90.32% and 95.32%, respectively. These
are isolated, fixed-setting detector runs. They do not rank the full
applications. [Other references and GuitarSet](guitar_reference.md)
show a reversal at a tight tolerance. On GuitarSet's 360 microphones,
B gave 20.50% at ±5 ms versus 28.38% for librosa, and 80.42% versus
72.79% at ±30 ms. See the [landmark audit](guitar_refine.md) and
[optional Basic Pitch results](guitar_pack.md) before interpreting errors.

시험의 ±5ms 녹음별 평균은 91.79%에서 92.82%로 올랐지만 최저점은
양쪽 모두 0%였다. 같은 파일을 22,050Hz PCM24로 변환하면 A 94.63%,
B 95.33%, MK Slicer 87.18%, ReaBeatDetective 83.07%다. ±30ms에서는
차이가 좁아진다. 고정 조건에서 검출 루틴만 비교했고 제품 전체 순위는
판정할 수 없다. GuitarSet 360개에서는 B와 librosa가 ±5ms에 20.50%와
28.38%, ±30ms에 80.42%와 72.79%였다. 마이크 상승과 주석의 시점 차이,
선택 모델의 누락은 위 별도 검증을 참고한다.

```sh
# Local archives and the exact revisions linked above. Run once per source tree.
HOME="$EMPTY_HOME" PYTHONPATH="$TREE/scripts" python research/precise_guitar.py \
  "$AG" --audio-zip "$AUDIO_ZIP" --split dev-rest
HOME="$EMPTY_HOME" PYTHONPATH="$TREE/scripts" python research/precise_guitar.py \
  "$AG" --audio-zip "$AUDIO_ZIP" --split test-rest --mkslicer "$MK" --reabeat "$RBD"
```

Use the inner ZIP with `audio/*.wav` and the metadata directory. Omit both
Lua flags for DSP only. The development harness verifies individual WAV
digests on both runs. Keep per-file measurements and audio local.

메타데이터 폴더와 `audio/*.wav`가 담긴 내부 ZIP을 사용한다. DSP만
비교할 때는 Lua 인수 두 개를 생략한다. 각 실행에서 WAV 해시를 확인하며
오디오와 파일별 측정값은 로컬에 둔다.
