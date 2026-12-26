# External drum checks · 외부 드럼 평가

2026-12-20 · Research build / 연구 빌드

Baseline A is `e955d16`. B uses `dual-flux-5` with the following SHA-256
prefixes. These two protocols separate a real mixed-kit recording from
controlled microphone mixtures. The recordings and annotations stay outside Git.

기준 A는 `e955d16`, 후보 B는 아래 해시의 소스다. 실제 드럼 믹스와 실험용
다중 마이크 조합을 따로 측정했다. 음원과 주석은 저장소에 포함하지 않는다.

| Module / 모듈 | B |
| --- | --- |
| flux | f675dfa4 |
| envelope | 7f5922b7 |
| drum_edge | 12732ef5 |
| fusion | 40509cb3 |
| spill | 26b8888a |

## Inputs / 입력

- [Southall et al., MDB Drums](https://github.com/CarlSouthall/MDBDrums/tree/b29e2d63c3a023506f4bf353c5b2e8a558eed135), [paper, Table 1](https://www.open-access.bcu.ac.uk/6179/1/Southall2017a.pdf).
  [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
  Separate noncommercial audit only. Use all 23 files in each of
  `MDB Drums/audio/drum_only` and `MDB Drums/annotations/subclass`.
  비영리 연구용으로만 별도 평가했다. 두 폴더에서 23개씩 사용했다.
- [DRSKit v1.0, Lars Muldjord and Bent Bisballe Nyeng, DrumGizmo team, Jes Eiler, SFZ mapping by kinwie](https://github.com/sfzinstruments/DrumGizmo.DRSKit/tree/b01448990a31f722542f1812e56159a97a6a2a82).
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Select 678
  FLACs using the full-path expression below. The 113 recorded hits
  each supply six simultaneous microphones. Earlier snare research used
  some of the same samples.
  실제 타격 113개에 마이크 여섯 개씩 대응한다. 이전 스네어 연구와 일부
  표본을 공유한다. 아래 전체 경로 정규식으로 선택한다.
- [Google Groove MIDI v1.0.0](https://magenta.withgoogle.com/datasets/groove),
  Google LLC, Gillick et al., ICML 2019. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  Use the [official MIDI-only archive](groove_transfer.md) unchanged.
  공식 MIDI 전용 압축 파일을 그대로 사용한다.

```text
DrumGizmo/DRSKit/Samples/(Snare|Kdrum_with_contact|Hihat_closed|Tom1)/\d+-\1-(Kdrum_front|Kdrum_back|Hihat|Snare_top|Snare_bottom|Tom1)\.flac
```

Flatten each collection into its own directory without renaming files.
All Git blobs were checked locally. The harness verifies aggregate SHA-256.
Use Python 3.12 with project dependencies, soundfile 0.14.0 and mido 1.3.3.
Set A and B to the corresponding scripts directories.

파일 이름을 유지한 채 자료별로 한 폴더에 모은다. Git 객체를 확인했고
도구는 SHA-256을 다시 검증한다. 위 버전으로 환경을 구성하고 A와 B에
각 빌드의 scripts 디렉터리를 지정한다.

```sh
for build in "$A" "$B"; do
  PYTHONPATH="$build" python research/kit_external.py --mdb "$MDB" --drs "$DRS" --midi "$GMD"
done
PYTHONPATH="$A" python research/kit_external.py --validation --drs "$DRS" --midi "$GMD" > "$work/base.json"
PYTHONPATH="$B" python research/kit_external.py --validation --drs "$DRS" --midi "$GMD" --against "$work/base.json"
```

## Recorded music / 실제 연주

Each MDB metadata file identifies one drum-set channel and no bleed.
Run the normal drum detector on each mono stem. Combine onsets within
10 ms of the first in each group, retaining the earliest time. Count a
ghost only if an SDG annotation has no other label within 30 ms.
Match chronologically one-to-one with no offset fit. Use ±20 ms as
primary because many [annotations lie on a 10 ms grid](mdb_audit.md).
This evaluates any attack in a mix. It cannot evaluate microphone spill.

MDB 원본 메타데이터에는 전곡이 드럼 단일 채널이며 블리드가 없다고 표시된다.
모노 스템에 일반 드럼 검출을 적용했다. 그룹 첫 타격에서 10ms 이내의 주석을
첫 시각으로 합치고 전후 30ms에 다른 주석이 없는 SDG를 고스트로 집계했다.
시간 보정 없이 앞에서부터 일대일 대응했다. 10ms 격자에 놓인 주석이 많아
±20ms를 주 지표로 삼았다. 악기 구분과 마이크 유입은 평가하지 않는다.

| Tolerance / 허용 범위 | TP / FP / FN A → B | F1 A → B | Isolated SDG / 단독 고스트 |
| --- | --- | --- | --- |
| ±5 ms | 3861/1571/2667 → 3861/1536/2667 | .6457 → .6475 | 237/787 → 237/787 |
| ±10 ms | 5060/372/1468 → 5060/337/1468 | .8462 → .8486 | 358/787 → 358/787 |
| ±20 ms | 5209/223/1319 → 5209/188/1319 | .8711 → .8736 | 369/787 → 369/787 |

At ±20 ms both had one editable FP and zero editable isolated SDG.
±20ms에서 양쪽 모두 편집 가능 오검출은 한 건이며 단독 고스트를 편집
가능으로 표시한 경우는 없었다.

## Remixed acoustic kit / 실제 타격의 재조합

Use the first 20 seconds of 40 GMD test eval_session schedules for
development and 42 validation beat performances of at least 20 seconds
for confirmation. Map selected MIDI pitches to kick, snare, closed hat
and one tom as specified in the script. Rank hits by direct peak per
voice and choose by velocity percentile. Anchor the first 10% peak
crossing, preserve channel gains, polarity, timing and overlap, and scale
the whole kit once to peak 28000 in PCM16. No model or manual edit.
The resulting PCM and labels matched across builds (SHA-256 prefixes
`717ccf32` and `8dc4109a` including matched controls).

GMD 시험 평가 세션 40개의 앞 20초를 개발용으로 썼다. 검증에는 20초
이상인 별도 검증 분할의 비트 연주 42개를 썼다. 지정된 MIDI 음을 킥,
스네어, 닫힌 하이햇, 탐 한 개로 단순화했다. 악기별 직접음 피크 순위와
벨로시티를 대응하고 첫 10% 피크 도달점을 정렬했다. 채널 간 레벨과
극성·시차·겹침을 보존하고 전체 피크만 28000으로 조절했다. 두 빌드의
PCM과 주석 해시가 일치했다. 다른 연주 시각을 사용하지만 음원은 공유한다.

Normal post-fusion markers are matched per voice at ±5 ms. Editable
means the marker flag before any timing plan. Quiet means MIDI velocity
≤45, a proxy distinct from SDG. A coincident leaked marker can count as
a match. This test does not cover live multitrack performances.

통합 후 정상 마커를 악기별 ±5ms로 집계했다. 편집 가능은 계획 전 마커의
속성이다. 약한 타격은 MIDI 벨로시티 45 이하를 뜻한다. 우연히 시각이
맞은 블리드도 정답이 될 수 있다. 라이브 멀티트랙 녹음 검증은 남아 있다.

| Metric / 지표 | Development / 개발 A → B | Validation / 검증 A → B |
| --- | --- | --- |
| TP / FP / FN | 4305/6052/410 → 4310/5194/405 | 4964/7961/587 → 4976/7351/575 |
| F1 | .5713 → .6062 | .5373 → .5567 |
| Editable TP / 편집 가능 정답 | 1798 → 1798 | 2414 → 2410 |
| Editable FP / 편집 가능 오검출 | 861 → 130 | 946 → 517 |
| Quiet TP / 약한 타격 정답 | 1409 → 1414 of 1730 | 1636 → 1643 of 2039 |
| Quiet editable TP / 약한 편집 가능 정답 | 458 → 458 | 387 → 388 |
| Snare paired / 스네어 양면 통합 | 898 → 900 of 1360 | 1525 → 1540 of 2002 |
| Kick paired / 킥 양면 통합 | 1059 → 1059 of 1277 | 1112 → 1112 of 1374 |

A paired hit requires both raw microphones and a linked marker within
5 ms of truth. The retained sample must be an original observed frame.
Mean absolute inter-mic lag in paired validation hits was 1.491 ms for
kick in both builds, and 3.418 → 3.425 ms for snare. This includes
physical propagation and changes to the paired population.

양쪽 마이크와 통합 마커가 모두 정답에서 5ms 이내이고 원래 검출 프레임을
보존하는지 확인했다. 검증에서 통합된 타격의 마이크 간 절대 시차 평균은
킥 1.491ms 유지, 스네어 3.418→3.425ms였다. 물리적 전파 시간과 통합
대상 변화가 포함된다.

The prespecified validation check passed (fewer editable FP, higher F1,
recall loss below one percentage point). Most of the gain came from
recognizing recurrent snare leakage into sparse tom channels. Validation
tom editable FP fell 498 → 79 with 459 true tom hits retained in both.
Hat editable FP rose 208 → 214. Kick FP rose 3768 → 3783. The candidate
still produced more false markers than true ones here.

검증 전 정한 조건인 편집 가능 오검출 감소, F1 상승, 재현율 하락 1%p
미만을 통과했다. 주요 개선은 탐 마이크의 반복 유입 판별이었다. 탐의 편집
가능 오검출은 498→79건, 정답은 459건 유지였다. 하이햇 편집 가능 오검출은
208→214건, 킥 전체 오검출은 3768→3783건으로 늘었다. 여전히 오검출
마커가 정답 마커보다 많다.

Balanced controls cover all 12 ordered voice pairs. Keep the same leader
at velocity 112 and add or omit the other hit at velocities 20, 28, 36,
44 and offsets −4, 0, +4 ms. Both builds marked 129/144 present targets
(36 editable) and 39/144 absent targets (zero editable) within ±5 ms.
These controls repeat across runs and count once.

대조군은 방향을 구분한 악기 쌍 12개다. 주 타격은 112로 고정하고 상대
타격을 벨로시티 20·28·36·44와 시차 −4·0·+4ms로 넣거나 제외했다.
두 빌드 모두 ±5ms 이내에서 연주 129/144건(편집 가능 36), 미연주
39/144건(편집 가능 0)에 마커를 냈다. 반복한 같은 대조군은 한 번만 센다.

## New kit transfer / 새 드럼 세트 전이

C changes B's fusion module to SHA-256 prefix `5fd72c91`. The DRSKit
schedules above were used for development of C, including the earlier
validation split. The new test uses a different recorded kit and previously
unused combinations of samples and human MIDI schedules. Both protocols
use constructed mixes. They cannot establish accuracy on a continuous
live performance or determine edit approval.

C는 B의 통합 모듈을 `5fd72c91`로 교체했다. 앞서 검증용이었던 DRSKit
구간도 C 개발에 사용했다. 별도 평가에는 다른 세트로 녹음한 타격과
실제 연주 MIDI의 새로운 조합을 썼다. 두 평가 모두 합성한 믹스다.
연속 녹음에서의 정확도와 편집 승인 여부는 판단할 수 없다.

- [MuldjordKit v1.0, Lars Muldjord, DrumGizmo team, SFZ adaptation by kinwie](https://github.com/sfzinstruments/DrumGizmo.MuldjordKit/tree/fc165714974aa843125ce88597f341b31376e1d5),
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  Use 113 recorded hits from five simultaneous channels each. The
  two kick drums are separate instruments, so use the right one only.
  Some isolated snare samples overlap earlier single-channel experiments.
  타격 113개에 동시 녹음 5채널씩을 사용한다. 킥은 두 악기 중 오른쪽만
  쓴다. 이전 단일 채널 연구와 스네어 단발음 일부가 겹친다.
- GMD train beats of at least 20 s, sorted by SHA-256 of UTF-8 ID.
  Select the first six per drummer where available, then use the first
  20 s of each. All three runs reproduced input digest
  `35030ab2da267f35af31c4f13b9f6e57827fcda19c5ab40f1033d970d6bc0173`.
  GMD train에서 20초 이상인 beat의 ID를 UTF-8로 인코딩하고 SHA-256
  순으로 정렬해 연주자별 최대 6개씩 총 57개를 골랐다. 앞 20초씩 사용했다.

```text
DrumGizmo/MuldjordKit/Samples/(Snare|HihatClosed|KdrumR|Tom1)/\d+-\1-(Snare_top|Snare_bottom|Hihat|KdrumR|Tom1)\.flac
```

```sh
PYTHONPATH="$A" python research/kit_external.py --muldjord "$MUL" --midi "$GMD"
PYTHONPATH="$B" python research/kit_external.py --muldjord "$MUL" --midi "$GMD" > "$work/previous.json"
PYTHONPATH="$C" python research/kit_external.py --muldjord "$MUL" --midi "$GMD" --against "$work/previous.json"
```

| MuldjordKit, ±5 ms / 7,114 labels · 정답 | A | B | C |
| --- | ---: | ---: | ---: |
| Normal TP / FP / FN · 정답 / 오검출 / 누락 | 6693/5411/421 | 6700/4914/414 | 6700/4026/414 |
| F1 | .6965 | .7155 | .7511 |
| Editable TP / FP · 편집 가능 정답 / 오검출 | 5316/1176 | 5318/1100 | 5318/869 |
| Quiet TP / 2238 · 약한 타격 정답 | 1978 | 1981 | 1981 |
| Quiet editable TP · 약한 편집 가능 정답 | 1097 | 1097 | 1097 |
| Paired snares / 2753 · 양면 통합 | 2376 | 2385 | 2385 |
| Present / absent markers out of 144 each · 연주 / 미연주 | 144/37 | 144/26 | 144/26 |
| Present / absent editable · 편집 가능 | 101/0 | 94/0 | 94/0 |

The predeclared C vs B gate passed. It requires higher pooled F1, no
increase in editable FP, ≥99% retention of total, quiet and editable TP
counts separately, and at most two fewer present controls marked.
The tom accounts for 767 of 888 FP removed. Hat FP remained 1,504,
including 186 editable. The hat improvement on DRSKit did not transfer.

C는 B 대비 사전 기준을 통과했다. 통합 F1 상승, 편집 가능 오검출 증가
없음, 전체·약한·편집 가능 정답 수 각각 99% 이상 유지, 연주 대조군의
검출 감소 2건 이하다. 줄어든 오검출 888건 중 탐이 767건이다. 하이햇은
편집 가능 186건을 포함한 오검출 1,504건 그대로였다. DRSKit에서의
하이햇 개선이 새 세트에서는 재현되지 않았다.

### Timing sensitivity / 허용 오차별 누락과 오검출

Counts below are FN/FP. Time zero is each direct sample's first 10%
of peak crossing. The secondary mic's median lag at this crossing was
1.485 ms for DRSKit kick, 0.522 ms for DRSKit snare and 0.635 ms for
Muldjord snare. No fitted offset is subtracted. Widening tolerance
helps the tight snare measure, yet most false tom markers remain.

아래는 누락/오검출 수다. 주 마이크별 첫 피크 10% 도달 시각을 기준으로
잡았다. 같은 방식으로 본 보조 마이크 지연 중앙값은 DRSKit 킥 1.485ms,
스네어 0.522ms, Muldjord 스네어 0.635ms다. 지연을 빼지 않았다.
허용 오차를 늘리면 스네어 누락은 줄지만 탐 오검출 대부분이 남는다.

| Kit / 악기 | B ±5 ms | C ±2 ms | C ±5 ms | C ±10 ms | C ±20 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| DRS validation kick / 킥 | 74/3783 | 172/3096 | 79/3003 | 35/2959 | 32/2956 |
| DRS snare / 스네어 | 246/1508 | 374/1067 | 246/939 | 240/933 | 226/919 |
| DRS tom / 탐 | 78/1581 | 113/1338 | 78/1303 | 76/1301 | 69/1294 |
| DRS hat / 하이햇 | 177/479 | 325/389 | 177/241 | 116/180 | 105/169 |
| Muldjord kick / 킥 | 68/383 | 113/365 | 68/320 | 39/291 | 39/291 |
| Muldjord snare / 스네어 | 261/400 | 1253/1334 | 261/342 | 248/329 | 242/323 |
| Muldjord tom / 탐 | 22/2627 | 38/1876 | 22/1860 | 20/1858 | 20/1858 |
| Muldjord hat / 하이햇 | 63/1504 | 201/1642 | 63/1504 | 61/1502 | 55/1496 |

C checks recurring ratios of level and attack energy together with
spectral agreement on both microphones. Similar matches need different
source levels unless a hat candidate lacks its high-frequency component
under a strong drum body. Isolated ambiguous hats remain visible with
editing disabled. A secondary kick observation can become a protected
tail after a paired hit when neither energy nor onset edge renews.
All decisions keep source samples and timing witnesses.

C는 두 마이크의 스펙트럼과 음량·어택 에너지 비율이 반복되는지 검사한다.
강한 드럼 저역에 하이햇 고역이 없는 경우를 제외하면 주 타격의 강도도
달라져야 한다. 모호한 단독 하이햇은 표시하되 편집을 막는다. 두 마이크가
확인한 킥 직후 음량과 어택의 재상승이 없는 단일 관측은 보호 잔향으로
남길 수 있다. 원래 타격 시각과 근거 마이크를 유지한다.

DRS validation C had 4,971 TP and 5,486 FP (F1 .6211), including
2,410 editable TP and 193 editable FP. Five quiet kick matches were
lost vs B, leaving 1,638 quiet TP. Editable hats retained 236 TP with
214 → 53 FP. Present controls retained 129 markers, with 36 → 35
editable. Absent controls stayed at 39 markers and zero editable.
DRS development C had 4,309 TP and 3,829 FP (F1 .6705).

DRS 검증 C의 정답은 4,971건, 오검출은 5,486건(F1 .6211)이며 편집
가능 정답과 오검출은 각각 2,410건과 193건이다. B 대비 약한 킥 5건을
놓쳐 약한 타격 정답은 1,638건이다. 편집 가능 하이햇 정답 236건 유지,
오검출 214→53건이다. 연주 대조군 검출 129건 중 편집 가능 수는
36→35건이며 미연주 대조군 마커 39건 중 편집 가능은 계속 0건이다.
개발 구간은 정답 4,309건, 오검출 3,829건(F1 .6705)이었다.

On the synthetic test split, standard/soft six-mic FP fell 313→302
and 126→124, TP stayed 720 and 766. Ensemble present stayed 3395/3456
and stress detected mixed stayed 2848/2880. A single five-minute
12-mic cold check took 3.58→3.62 s, insufficient to infer a slowdown.

합성 시험에서 6마이크 표준·약음 오검출은 313→302건, 126→124건으로
줄고 정답은 720건과 766건을 유지했다. 앙상블 연주 3395/3456건과
스트레스 혼합 검출 2848/2880건도 유지했다. 12마이크 5분 최초 분석
단일 측정은 3.58→3.62초였으며 속도 저하를 판정하기에는 부족하다.

## Independent gain transfer / 마이크별 게인 변화 검증

D is C with fusion SHA-256
`25dea48fa18468535e470a1cd218f3e0855cbecd5716406b0815aaa1c89d5d0c`.
The old DRS validation and Muldjord reserve both informed this iteration.
All five lost DRS kick matches were 52–63 ms from the previous paired
observation, and one in development was 39 ms away. The two-mic decay
guard now stops at 36 ms. On a weak drum mic, D checks for missing bass
and low harmonics in a delayed contact. For very attenuated sound it also
checks spectral similarity. A distant hat mic can contain more high
frequency spill than DRSKit suggested. Require recurring ratios across
levels even when using the looser spectral threshold on these quiet paths.

D는 C에서 마이크 통합 모듈만 위 해시로 바꾼 후보로 이전 두 세트를
개발에 사용했다. DRS에서 누락된 약한 킥은 앞선 양면 타격 이후 검증
52~63ms, 개발 39ms였다. 잔향 판정 범위를 36ms 미만으로 좁혔다.
지연된 약음에서는 저역과 저차 배음의 부족을 살피고, 감쇠가 매우 클 때는
스펙트럼 유사도도 확인한다. 하이햇 마이크로 들어오는 타 악기 고역이
DRSKit보다 강할 수 있어 음량과 어택이 모두 작은 경로에 한해 고역 조건을
완화했다. 이때도 여러 강도에서 유입 비율의 반복을 요구한다.

Freeze D before testing 30 different GMD test beats ≥20 s outside
`eval_session`. Take the first 20 s and independently vary each channel
by a uniform −3 to +3 dB before peak normalization. Use NumPy
`default_rng(475219)` per kit. Controls reuse the previous nominal gains.
The paired gate on each kit requires fewer FP, no higher editable FP
and no decrease in pooled TP, quiet TP, editable TP or marked and
editable present controls. Both kits passed. The two renders share the
same 3,627 labels and 1,574 quiet strokes. This tests musical schedules
and gain variation on known instruments. See [ENST](kit_enst.md) for
continuous recordings.

이전에 사용하지 않은 20초 이상 GMD test beat 중 `eval_session`을 제외한
30개를 D 고정 후 평가했다. 첫 20초를 뽑고 피크 정규화 전에 마이크별로
−3~+3dB의 균일 난수 게인을 적용했다. 두 키트 각각 위 난수 시드를 썼다.
대조군 게인은 이전과 같다. 키트별 오검출 감소, 편집 가능 오검출 증가
없음, 전체·약음·편집 가능 정답과 연주 대조군의 검출·편집 가능 수 유지
이상을 모두 통과했다. 같은 정답 3,627건과 약음 1,574건을 두 키트에
적용했다. 이미 사용한 악기에 새 연주와 게인을 적용한 결과다. 연속 녹음은
[ENST](kit_enst.md)에 따로 기록했다.

| ±5 ms | A | C | D |
| --- | --- | --- | --- |
| DRS TP / FP | 3310 / 5293 | 3312 / 3910 | 3313 / 3865 |
| DRS F1 | .5413 | .6106 | .6132 |
| DRS editable TP / FP · 편집 가능 | 1522 / 490 | 1521 / 130 | 1521 / 125 |
| DRS quiet TP · 약음 | 1317 | 1320 | 1321 |
| Muldjord TP / FP | 3492 / 2834 | 3494 / 1937 | 3494 / 1259 |
| Muldjord F1 | .7017 | .7715 | .8339 |
| Muldjord editable TP / FP · 편집 가능 | 2712 / 534 | 2716 / 384 | 2716 / 141 |
| Muldjord quiet TP · 약음 | 1476 | 1478 | 1478 |

```sh
for kit in drs muldjord; do
  folder="$DRS"
  if [ "$kit" = muldjord ]; then folder="$MUL"; fi
  PYTHONPATH="$C" python research/kit_external.py --transfer --"$kit" "$folder" --midi "$GMD" > "$work/$kit.json"
  PYTHONPATH="$D" python research/kit_external.py --transfer --"$kit" "$folder" --midi "$GMD" --against "$work/$kit.json"
done
```

New input SHA-256 prefixes DRS `b3cc497e271f898d`, Muldjord
`af2aa1246d76cd7c`. DRS hat FP stayed 116. Muldjord hat FP fell
584→213, but 137 of 141 remaining editable FP came from the tom mic.
On earlier inputs D restored the six weak kick matches. DRS validation
FP fell 5486→5282, Muldjord FP 4026→2486. Six-mic standard/soft test
FP changed 302→301 and 124→124. Development soft FP rose 120→123.
All six-mic TP, mixed stress and ensemble present counts stayed unchanged.

새 입력 해시 접두사는 위와 같다. DRS 하이햇 오검출은 116건 유지,
Muldjord 하이햇은 584→213건이다. 후자의 편집 가능 오검출 141건 중
137건은 탐 마이크에 남았다. 이전 구간에서는 약한 킥 6건을 복구했고
DRS 검증 오검출 5486→5282건, Muldjord 4026→2486건이었다. 합성
6마이크 시험의 표준·약음 오검출은 302→301건과 124→124건이며 개발
약음 오검출은 120→123건으로 늘었다. 6마이크 정답과 혼합 스트레스 및
앙상블 연주 대조군 검출 수는 유지했다.
