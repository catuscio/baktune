# ENST-Drums close microphones / ENST-Drums 근접 마이크

2026-12-20 · Independent noncommercial research / 독립 비영리 연구

We evaluated the frozen [A, C and D builds](kit_external.md) on actual
performances. No ENST training, threshold selection or parameter updates.
No recordings, labels or event lists are included. The emitted scores
describe detector markers before timing planning or approval.

[세 빌드 A·C·D](kit_external.md)를 고정하고 실제 연주에서 측정했다.
ENST로 학습하거나 임계값과 파라미터를 조정하지 않았다. 음원·주석·개별
타격 목록은 저장소에 포함하지 않는다. 수치는 보정 계획과 승인 전 마커다.

## Sources / 출처

- [ENST-Drums v1, Olivier Gillet and Gaël Richard](https://zenodo.org/records/7432188).
  [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/),
  research use only, no commercial use. Drummers Louis Cavé, Bertrand
  Clouard and Frédéric Rottier.
- Olivier Gillet and Gaël Richard,
  [ENST-Drums: an extensive audio-visual database for drum signals processing](https://archives.ismir.net/ismir2006/paper/000027.pdf),
  Proc. ISMIR 2006, Victoria, Canada. Sections 2.3 and 3.5 describe
  separate mic recordings, semiautomatic annotation and manual review
  with video. Some very quiet timekeeping taps were intentionally omitted.
  A mismatch does not necessarily mean an acoustic false alarm.

위 논문과 데이터셋은 비상업적 연구용이다. 개별 마이크 녹음과 반자동
주석을 영상으로 검토했다. 일부 아주 약한 박자 유지용 타격은 주석에서
제외했으므로 불일치가 전부 음향 오검출이라는 뜻은 아니다.

## Replay / 재현

Use unchanged files under `ENST-drums-public/drummer_{1,2,3}` from the
v1 audio archive. Retain every published `*_phrase_*` and `*_solo_*` text
annotation and corresponding mono PCM16 44.1 kHz WAV in `audio/kick`,
`audio/snare` and `audio/hi-hat`. The audit used the official archive
stream and partial byte ranges, extracted only complete files and checks
per-drummer SHA-256 over relative names and bytes. We did not verify the
whole archive checksum. No mix, onset shift, resampling or level change.
Run each frozen build separately. The reference requires a separate
librosa 0.11.0 environment. Add `--drummer 1`, `2` or `3` for one player.

v1 음원 압축 파일에서 위 세 마이크의 원본과 공개된 프레이즈·솔로
주석을 폴더 구조 그대로 사용한다. 공식 압축 파일을 스트리밍하고 일부
구간만 읽어 완전한 파일을 선별했다. 연주자별 상대 경로와 내용을
SHA-256으로 대조한다. 전체 압축 파일의 체크섬은 확인하지 않았다.
믹싱·시각 이동·리샘플링·레벨 변경 없이 빌드별로 실행한다. 비교용
librosa는 별도 환경에 설치한다. 연주자별 실행은 위 옵션을 사용한다.

```sh
PYTHONPATH="$D" python research/kit_enst.py "$ENST"
"$LIBROSA_PYTHON" research/kit_enst.py "$ENST" --librosa
```

We map bd to kick, sd, sd-, rs and cs to snare, and chh and ohh to
hat. Other labels count only in overlap analysis. Each role uses
chronological one-to-one matches, pooled across takes. Low energy means
below the per-role, per-take 25th percentile of the first 15 ms mean
square, for roles with ≥4 events. This proxy includes spill. Simultaneous
means another role within 10 ms. The reference uses
[librosa.onset.onset_detect](https://librosa.org/doc/0.11.0/generated/librosa.onset.onset_detect.html)
per channel, default settings with either 512 or 128 sample hop, no
backtracking. Assignment follows the microphone on all systems.

킥은 bd, 스네어는 sd·sd-·rs·cs, 하이햇은 chh·ohh로 통합했다. 나머지는
동시성 분석에만 썼다. 악기별 시간순 일대일 대응을 전체 구간에 합산했다.
악기당 4건 이상이면 그 구간의 첫 15ms 평균 제곱이 하위 25% 미만인
타격을 약음으로 간주했다. 블리드도 섞일 수 있다. 다른 악기 주석이
10ms 이내면 동시 타격이다. 비교 DSP는 마이크별 기본 설정과 128샘플
홉 설정을 사용했다. 모든 방식이 마이크 역할을 미리 안다.

## Pooled F1 / 전체 F1

146 takes, 438 WAVs, 2,733.56 s, 14,398 targets / 146구간, WAV 438개,
2,733.56초, 정답 14,398건.

| Method / 방식 | ±5 ms | ±10 ms | ±20 ms | ±30 ms | ±50 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| librosa 512 | .01659 | .14065 | .48591 | .59391 | .62397 |
| librosa 128 | .13997 | .43670 | .59040 | .62403 | .63126 |
| A · e955d16 | .44594 | .59114 | .66477 | .67483 | .67801 |
| D before fusion / 통합 전 | .43310 | .57575 | .64698 | .65634 | .65895 |
| C | .45950 | .60963 | .68555 | .69586 | .69913 |
| D | .46058 | .61105 | .68715 | .69749 | .70077 |

| D, ±20 ms | Takes / 구간 | Seconds / 초 | TP / FP / FN | Editable TP / FP · 편집 가능 |
| --- | ---: | ---: | --- | --- |
| Drummer 1 | 47 | 745.04 | 2769 / 2848 / 216 | 1534 / 408 |
| Drummer 2 | 52 | 980.84 | 4741 / 3519 / 483 | 2948 / 260 |
| Drummer 3 | 47 | 1007.68 | 5258 / 3629 / 931 | 3061 / 213 |
| Total / 합계 | 146 | 2733.56 | 12768 / 9996 / 1630 | 7543 / 881 |

At ±20 ms A gave 12,756 TP, 11,223 FP and 7,546/920 editable TP/FP.
C and D matched the same total, low-energy (2792/3632) and simultaneous
(6724/7220) target counts. D removed a further 87 FP, including three
editable. Relative to unfused D, fusion lost 94 matches including 90
simultaneous. Librosa 128 recovered 6915 simultaneous events and 12,730
overall with 15,995 FP. At ±5 ms, D had 8558 TP and 14,206 FP. Hop
resolution and onset latency matter a great deal at this tolerance.

±20ms에서 A는 정답 12,756건, 오검출 11,223건, 편집 가능 정답·오검출
7,546·920건이다. C와 D는 전체·약음(2792/3632)·동시(6724/7220)
정답 수가 같고 D는 편집 가능 3건을 포함해 오검출 87건이 더 적었다.
D 단독 마이크 대비 통합 시 동시 타격 90건을 포함한 94건을 놓쳤다.
librosa 128은 동시 6915건, 전체 12,730건을 맞혔고 오검출은
15,995건이다. ±5ms에서 D는 정답 8558건과 오검출 14,206건이었다.
이 범위에서는 홉 크기와 검출 지연의 영향이 크다.

### Unmatched markers / 미대응 마커

Exclusive FP bins at ±20 ms, first matching column wins. The final
column counts entire takes with no target label and overlaps the bins.
Here “other” includes toms, cowbell and cymbals without a dedicated input.

±20ms 오검출을 왼쪽부터 처음 해당하는 구간에 한 번만 셌다. 마지막 열은
해당 악기 주석이 전혀 없는 구간에서 나온 건수로 앞 열과 겹친다.
기타 악기에는 전용 마이크를 입력하지 않은 탐·카우벨·심벌도 포함한다.

| Mic / 마이크 | Same ≤20 · 중복 | Other ≤20 · 타 악기 | Same ≤50 · 같은 악기 | Other ≤50 · 타 악기 | None ≤50 · 무주석 | Role absent / 악기 주석 없음 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kick / 킥 | 33 | 1152 | 154 | 146 | 198 | 179 |
| Snare / 스네어 | 73 | 4133 | 95 | 59 | 211 | 157 |
| Hat / 하이햇 | 171 | 2998 | 149 | 162 | 262 | 661 |
| All / 전체 | 277 | 8283 | 398 | 367 | 671 | 997 |
| Editable / 편집 가능 | 0 | 848 | 16 | 8 | 9 | 331 |

Of the 881 unmatched editable events, 722 were on the hat mic. Its
2,998 foreign neighbors within 20 ms included 885 snare-family strikes,
760 rides, 594 toms, 316 kicks, 263 cowbells and 180 other labels.
Across channels, gaps from the previous normal marker on that role
were ≤20 ms for 479 FP, (20,50] for 481, (50,100] for 782, (100,200]
for 2,916 and >200 for 5,131. Another 207 were the first marker.
Temporal proximity alone cannot prove a leakage path.

편집 가능 오검출 881건 중 하이햇이 722건이다. 하이햇에서 20ms 이내의
타 악기 2,998건은 스네어 계열 885, 라이드 760, 탐 594, 킥 316,
카우벨 263, 기타 180건이다. 같은 악기 직전 일반 마커부터의 간격이
20ms 이하인 오검출은 479건이고 이후 50·100·200ms까지 구간별로
481·782·2,916건, 200ms 초과는 5,131건, 첫 마커는 207건이다.
시간상 가까운 것만으로 블리드 여부를 확정할 수 없다.

## Public comparison limits / 공개 비교의 한계

The [MIREX 2019 task](https://music-ir.org/mirex/wiki/2019%3ADrum_Transcription)
uses ±30 ms and a stricter snare class. Its [results](https://music-ir.org/mirex/wiki/2019%3ADrum_Transcription_Results)
aggregate different datasets. A [published ENST Conformer study](https://www.mdpi.com/2076-3417/16/13/6746)
uses ±50 ms and session-level splits with drum-only and accompanied
conditions, merging hats for three classes and splitting open and
closed hats for eight. Neither is a leaderboard for this close-mic test.

MIREX 2019는 ±30ms에서 스네어 범위가 더 좁고 다른 자료를 묶어 평가한다.
ENST Conformer 논문은 ±50ms, 세션 단위 분할과 드럼 단독·반주 조건을
사용했다. 3종 분류에서는 하이햇을 통합하고 8종에서는 열림·닫힘을
구분한다. 두 자료의 순위를 이 근접 마이크 실험에 적용할 수 없다.
