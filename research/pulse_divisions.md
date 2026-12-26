# Tempo choices and abstention / 템포 선택과 보류

2026-12-20 · Local source experiment on Preview 12 plus the working DSP
changes. [Earlier stages](pulse_next.md) use different candidate sets.
The comparison immediately below holds the existing harmonic comb fixed
and adds subdivision and weak-singleton checks. The separate e955d16 row uses an archive of its scripts and player modules. Absolute tempo error must be within
3% of the target. Single and pair cells count correct / offered. First
counts the first entry of each nonempty list, including singletons. A pair
requires a musician's choice. It never supplies a draft tempo or bar one.

2026년 12월 20일 소스 실험이다. [이전 단계](pulse_next.md)의 고조파 결합에
세부박과 약한 단일 추천 검사를 추가했다. e955d16 행은 그 커밋의 스크립트와 플레이어 모듈로 별도 측정했다. 기준 템포의 ±3% 이내를 정답으로 집계한다. 단일과
두 후보 열은 각각 정답 포함 수 / 제시 수다. 첫 순서는 단일과 쌍을 합쳐 첫
값만 채점했다. 두 후보는 연주자가 선택해야 하며 템포나 첫 박을 채우지 않는다.

| GuitarSet 1.1.0 | Single / 단일 | Pair / 두 후보 | Unknown / 보류 | First / 첫 순서 |
| --- | ---: | ---: | ---: | ---: |
| Whole e955d16 / 원본 Preview 12 | 2/2 | 14/14 | 344 | 10/16 |
| Whole before / 원본 직전 | 2/2 | 189/191 | 167 | 136/193 |
| Whole after / 원본 현재 | 2/2 | 205/207 | 151 | 148/209 |
| Center 16 s before / 중앙 직전 | 4/4 | 194/197 | 159 | 133/201 |
| Center 16 s after / 중앙 현재 | 3/3 | 214/217 | 140 | 148/220 |

The nominal filename BPM is checked against the official microphone ZIP
order and CRC. Production reads at most three 16-second passages from
each original. Center is a separate call with the middle 16 seconds as
the entire recording. The 16 new original-file choices contain 16 hits,
12 first. No previous pair changed. The centered test adds 19 correct pairs
and moves one correct singleton to an open pair. Across either span no
additional answer passes at half/double tolerance. No downbeat was offered.

공식 마이크 ZIP의 순서와 CRC를 검사하고 파일명의 명목 BPM을 채점에만 쓴다.
원본에서는 최대 세 구간을 16초씩 읽는다. 중앙 발췌는 가운데 16초만 별도
파일로 분석했다. 새 원본 쌍 16개 모두 정답을 포함했고 12개는 첫 값이 맞았다.
기존 쌍은 유지됐다. 중앙 발췌에서는 정답 쌍 19개가 추가되고 기존 정답 단일
1개가 쌍으로 전환됐다. 어느 조건에서도 배속 허용으로 추가 적중은 없었다.
첫 박 제안은 없었다.

## Mechanism and scope / 원인과 범위

In the original 240-take development set, 78 of 105 refusals had a rival
outside half/double above 90% of the best lag score. For 48, 22 and 24
takes respectively, the dominant modulation was near 2, 3 or 4 times
the reference. Strong subdivision locking rarely settles the meter.
[Percival and Tzanetakis](https://webhome.csc.uvic.ca/~gtzan/output/taslp2014-tempo-gtzan.pdf)
motivate checking pulse regularity alongside repetition. [MIREX tempo
evaluation](https://music-ir.org/mirex/wiki/2016%3AAudio_Tempo_Estimation)
distinguishes perceived rates. Our strict notated-tempo scoring has no
perceptual weights.

첫 240곡에서 보류 105곡 중 78곡은 배속 이외의 경쟁 주기가 최고 상관값의
90%를 넘었다. 가장 강한 진폭 변화 주기가 기준의 2·3·4배인 곡은 각
48·22·24곡이었다. 촘촘한 타격이 일정해도 몇 개씩 묶어야 하는지는 모호하다.
위 연구의 주기성과 박동 규칙성 구분을 참고했다. 지각 가중치는 쓰지 않았다.

The first prototype returned the two strongest compatible lags. It hit
51/57 new development pairs. Four-way lag recurrence across the first 16
subdivision lags hit 47/49. A broader phase-and-accent rule hit 29/29 on
development and 15/15 on previously unopened microphones 241–360.
It also misread longer accent cycles in synthetic tests. We discarded
that rule. The final narrower check only considers 200–400 subdivisions
per minute (exclusive lower bound), requires distinct ternary or binary
accents and vetoes strong spectral peaks outside the two harmonic series.
Its 12/12 and 4/4 new pairs are exploratory after exposure. The six batches
share players and repertoire. No independent genre-wide guarantee follows.

상위 지연 두 개를 택하면 개발 구간의 추가 쌍은 51/57, 세부박 지연 16개
범위에서 주기별 반복을 비교하면 47/49였다. 위상과 강세를 함께 쓰는 넓은
조건은 개발 29/29와 당시 미노출 241~360번 15/15를 기록했으나 긴 강세
주기의 합성 반례를 오인해 제외했다. 현재는 분당 세부박이 200 초과 400
이하이고 3분할과 2·4분할의 강세가 뚜렷이 갈리며 두 배음열 밖의 강한
경쟁 주기가 없을 때만 제시한다. 최종안의 추가 12/12와 4/4는 모두 노출 후
탐색 결과다. 연주자와 레퍼토리도 겹친다.

The first four harmonic energies order the new alternatives for listening.
Applying this to all 191 old pairs would raise first hits from 134 to 144,
with 13 gains, 3 losses and extra reads. We left them unchanged.
Median / p95 incremental time inside the new branch was 0.004 / 0.185 ms
over 151 calls, averaging 0.012 ms per original take. It reuses existing
spectra. The separate research-only reorder rereads windows.

새 후보의 청취 순서는 1~4차 배음 에너지로 정한다. 기존 191쌍에도 적용하면
첫 값 적중이 134→144로 늘지만 13곡 개선과 3곡 후퇴가 함께 발생하고 다시
읽어야 해 제외했다. 새 분기 151회 소요시간은 중앙값 0.004ms, 95백분위
0.185ms, 전체 음원당 평균 0.012ms였다. 기존 스펙트럼을 재사용한다.

## Other genres / 다른 장르

[The Salsa Dataset](https://zenodo.org/records/13120822) by Gómez-Marín,
Ospina-Caicedo, Díaz-Cely and colleagues supplies 30-second excerpts and
full-track beat times. See [their paper](https://doi.org/10.5334/tismir.183).
The primary reference is 60,000 divided by the median full-track inter-beat
interval in milliseconds. The first 30 seconds of annotations give a
sensitivity check only. We could not verify exact excerpt offsets.
The second block of 24 was opened after the singleton check was fixed.
[The Freesound Loop Dataset](https://zenodo.org/records/3967852) by Ramires
et al. provides loop annotations. We ran the ordinary mix.wav role (other)
in isolation with no active packs on the working tree and archived e955d16.

살사 자료는 30초 발췌와 전곡 박 주석을 제공한다. 전곡 박 간격의 중앙값을
주 기준으로 사용했다. 음원 시작 위치를 정확히 확인하지 못해 첫 30초 주석은
민감도 비교용으로만 사용했다. 뒤 24곡은 단일 보호 조건을 정한 뒤 열었다.
루프는 Freesound 전문가 주석 기준이다. 선택 팩 없이 mix.wav 한 파일로
분류한 other 역할을 e955d16과 현재 소스에서 각각 실행했다.

| Inputs / 입력 | Single / 단일 | Pair / 두 후보 | Unknown / 보류 | First / 첫 순서 | Reordered / 재정렬 |
| --- | ---: | ---: | ---: | ---: | ---: |
| e955d16 all 88 / 전체 | 7/10 | 12/12 | 66 | 9/22 | — |
| Salsa 1–24 | 1/1 | 4/4 | 19 | 3/5 | 2/5 |
| Salsa 25–48 | 1/1 | 2/3 | 20 | 2/4 | 1/4 |
| Freesound 40 | 5/6 | 14/14 | 20 | 7/20 | 15/20 |
| Current 88 / 전체 | 7/8 | 20/21 | 59 | 12/29 | 18/29 |

The full-track salsa pair miss passes against opening beats. One other
excerpt had too few opening labels. Assigning mixes the rhythm guitar role
as a deliberate mismatch yields 29/38 salsa pairs and 21/21 loop pairs.
This does not justify expanding the stem fallback to mixes. The stronger
first-choice ordering on loops also lost two previously correct first
choices there and two on salsa.

살사 쌍 오답 1건은 첫 30초 주석에 맞았다. 다른 한 곡은 시작 주석이 부족했다.
믹스를 리듬 기타로 잘못 지정하면 살사 29/38쌍과 루프 21/21쌍이 맞았다.
단일 악기용 분기를 믹스에 확대하지 않았다. 재정렬은 루프 적중이 늘지만
기존 정답이 루프 2개와 살사 2개에서 밀렸다.

Two existing octave errors had weak lag scores (0.327 and 0.345), stronger
subdivision than beat phase and recurring half-rate support. They now
require a choice. A 200 BPM loop still yields 100. Its double-rate lag
ratio of 0.484 resembles a regular 100 BPM click (0.480). No exception
was made. The second salsa block had no qualifying singleton.
The error-cost vector (wrong single, wrong pair, refusal, correct pair
requiring a choice) changes from (3, 0, 66, 12) to (1, 1, 59, 20) on mixes
and from (0, 2, 167, 189) to (0, 2, 151, 205) on original guitars versus
the preceding comb. No cost weights or success claims for edits are implied.

기존 배속 오답 2건은 자기상관이 0.327과 0.345로 약하고 세부박 위상이
더 뚜렷하며 절반 속도 반복도 지지돼 선택을 요청한다. 주석 200 BPM을
100으로 읽은 오류는 남았다. 두 배 주기 지지가 0.484로 100 BPM 클릭의
0.480과 비슷하다. 추가 살사 24곡에선 이 조건을 검증할 단일 사례가 없었다.
오답 단일·오답 쌍·보류·선택이 필요한 정답 쌍 순으로 믹스는 (3, 0, 66, 12)에서
(1, 1, 59, 20), 기타 원본은 직전 결합 대비 (0, 2, 167, 189)에서
(0, 2, 151, 205)로 변했다. 가중치나 편집 승인 기준은 설정하지 않았다.

## Rejected ordering trials / 후보 순서 실험과 보류

Only two-choice cases count here. We tested putting the faster octave
first when its weighted onset phases concentrated most strongly at the
fourth harmonic in every passage. Mean concentration had to exceed 0.6
and 1.1 times both lower harmonics (1 and 2), with at least 0.4 at the
fundamental. Correct first choices rose from 146 to 148 of 207 GuitarSet
pairs and 5 to 9 of 21 earlier mix pairs. Additional recordings gave
4→8 of 14 pairs in 50 [Groove](beat_decode.md) drum tracks, 6→7 of 14
in 40 Freesound loops from other uploaders and 5→5 of 18 in the remaining
76 salsa clips. Salsa uses whole-song reference tempo.

The rule displaced 231 of 368 correct first choices in a 1,800-pattern
stress test with accented beats and weaker 32nd notes at 60–90 BPM.
Separately, preferring the only candidate supported by the kick and snare
cue gained 45 and lost zero across 177 pairs from 496 [Groove MIDI
schedules](downbeat_next.md) using the first 16 seconds. A 67.5 BPM
alternating kick (1.0, 0.6) with offbeat snares (0.4) still flipped to
135 BPM. Both rules remain outside the engine.

두 후보 중 첫 값만 비교했다. 빠른 후보의 4차 고조파에 타격 위상이 집중되면
그 후보를 앞세웠다. 기타 207쌍에서 146→148개, 기존 믹스 21쌍에서 5→9개,
추가 드럼 50곡의 14쌍에서 4→8개, 다른 제작자 루프 40개의 14쌍에서 6→7개,
살사 76곡의 18쌍에서 5→5개였다. 살사는 곡 전체의 템포를 기준으로 삼았다.
그러나 60~90 BPM에서 강박 사이에 약한 32분음표를 넣은 1,800개 패턴 중
기존 첫 후보가 맞은 368쌍에서 231개가 틀렸다. 별도로 킥·스네어가 한쪽만
지지할 때 우선하면 Groove MIDI 496개의 첫 16초에서 177쌍 중 45개 개선,
손실 0개였다. 67.5 BPM에서 킥 강도를 1.0과 0.6으로 교대하고 엇박에
스네어 0.4를 넣자 135 BPM을 앞세웠다. 두 방식 모두 적용을 보류했다.

## Reproduce / 재현

Supply the official ZIP or matching ordered subsets. Add `--before` to either GuitarSet run to disable the two new checks. The stress test
exercises only the dense fallback. With 140 trials per group and seed,
the new branch added 43 correct 3/4 subdivision pairs and no 5–8 cycle
offers across four seeds. It did admit 4/560 superimposed clocks.
Existing paths admitted 140/560 such mixtures and missed the target
on 117 triplet and 5 four-way patterns. Five earlier negative cohorts
(1,800 inputs) still yielded no dense fallback choices.

공식 ZIP이나 순서와 CRC가 같은 부분 ZIP을 사용한다. GuitarSet은 `--before`로 두 검사를 끈다. 합성 시험은 촘촘한
타격 분기만 실행한다. 각 시드와 조건별로 140회 시험했다. 새 분기에서
3·4분할 정답 쌍 43개가 추가되고 5~8분할 제안은 없었다. 독립 박동을 겹치면
새 분기가 4/560, 기존 경로가 140/560을 통과시켰다. 기존 경로의 오답은
3분할 117개와 4분할 5개였다. 이전 음성 대조군 1,800개는 모두 보류했다.

```sh
export PYTHONPATH=scripts
PYTHONPATH="$preview12/scripts" python research/pulse_next.py --all-microphones "$mono"
python research/pulse_divisions.py "$mono" "$mono" "$mono" "$mono" "$mono" "$mono"
python research/pulse_divisions.py --crop "$mono" "$mono" "$mono" "$mono" "$mono" "$mono"
python research/pulse_divisions_stress.py 541203 884231 910607 666505
python research/pulse_genres.py "$salsa" "$beats" "$loops" --later "$salsa"
PYTHONPATH="$preview12/scripts" python research/pulse_genres.py "$salsa" "$beats" "$loops" --later "$salsa" --legacy
```

## Loop credits / 루프 출처

We selected 40 distinct uploaders in archive order, well-cut files
1,460,000–3,200,000 bytes, defined integer tempo 55–200 with no disagreement
among retained expert labels. After the first 16 we required new genre
lists. Audio was analyzed locally and is not included. Original terms
are [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) or
[CC0](https://creativecommons.org/publicdomain/zero/1.0/).

ZIP 순서로 업로더 40명을 골랐다. 잘 잘린 루프 1,460,000~3,200,000바이트 중
유효 전문가 주석이 일치하는 정수 55~200 BPM만 썼다. 첫 16개 이후에는
장르 목록이 겹치지 않게 골랐다. 원본은 위 조건에 따라 로컬에서만 분석했다.

| ID | Creator / 제작자 | BPM | License / 이용 조건 | Genres / 장르 |
| --- | --- | ---: | --- | --- |
| [101122](https://freesound.org/s/101122/) | jordanielmills | 93 | BY 3.0 | bass music, hip hop |
| [104109](https://freesound.org/s/104109/) | Keygenerator | 140 | CC0 | bass music, electronic, house / techno |
| [108540](https://freesound.org/s/108540/) | jmguru | 120 | CC0 | bass music, electronic, house / techno |
| [11116](https://freesound.org/s/11116/) | JimPurbrick | 120 | BY 3.0 | electronic, house / techno |
| [112810](https://freesound.org/s/112810/) | juskiddink | 85 | BY 3.0 | global |
| [119561](https://freesound.org/s/119561/) | Ongitak | 130 | BY 3.0 | bass music |
| [123900](https://freesound.org/s/123900/) | DirtyJewbs | 140 | BY 3.0 | bass music, global, hip hop, electronic |
| [136983](https://freesound.org/s/136983/) | CmdRobot | 109 | BY 3.0 | cinematic, electronic |
| [137031](https://freesound.org/s/137031/) | NenadSimic | 113 | BY 3.0 | bass music, electronic |
| [144863](https://freesound.org/s/144863/) | Derek Lotek | 100 | BY 3.0 | electronic, house / techno |
| [146688](https://freesound.org/s/146688/) | thatjeffcarter | 110 | BY 3.0 | global |
| [151006](https://freesound.org/s/151006/) | Khoon | 95 | CC0 | live sounds, electronic |
| [151539](https://freesound.org/s/151539/) | rap2h | 200 | BY 3.0 | electronic |
| [151815](https://freesound.org/s/151815/) | k2tr | 120 | CC0 | bass music, electronic |
| [152670](https://freesound.org/s/152670/) | sumsun | 124 | CC0 | live sounds, hip hop, house / techno |
| [154911](https://freesound.org/s/154911/) | Owl | 105 | BY 3.0 | bass music, electronic, other dance music |
| [157406](https://freesound.org/s/157406/) | Snapper4298 | 113 | CC0 | electronic, house / techno, other dance music |
| [15833](https://freesound.org/s/15833/) | beatbed | 111 | BY 3.0 | live sounds, electronic, other dance music |
| [160372](https://freesound.org/s/160372/) | day_tripper13 | 93 | BY 3.0 | live sounds, hip hop |
| [165855](https://freesound.org/s/165855/) | guitarelement | 110 | BY 3.0 | live sounds |
| [166069](https://freesound.org/s/166069/) | afleetingspeck | 80 | CC0 | bass music, live sounds, hip hop |
| [174452](https://freesound.org/s/174452/) | Link-Boy | 110 | CC0 | bass music, live sounds |
| [176321](https://freesound.org/s/176321/) | Goup_1 | 110 | BY 3.0 | live sounds, other dance music |
| [179200](https://freesound.org/s/179200/) | StonedB | 95 | BY 3.0 | hip hop, electronic |
| [179564](https://freesound.org/s/179564/) | Corporatist | 109 | CC0 | bass music, live sounds, electronic |
| [180657](https://freesound.org/s/180657/) | luketande | 140 | CC0 | bass music, live sounds, house / techno |
| [198494](https://freesound.org/s/198494/) | waveplay_old | 70 | CC0 | bass music, cinematic, electronic, house / techno, other dance music |
| [200864](https://freesound.org/s/200864/) | LoopPacks | 92 | BY 3.0 | hip hop |
| [202784](https://freesound.org/s/202784/) | kasa90 | 110 | CC0 | cinematic |
| [203099](https://freesound.org/s/203099/) | Lemoncreme | 90 | BY 3.0 | other dance music |
| [204746](https://freesound.org/s/204746/) | hatchetgirl | 120 | CC0 | global, other dance music |
| [206123](https://freesound.org/s/206123/) | billdancourtney | 100 | CC0 | house / techno |
| [214514](https://freesound.org/s/214514/) | cocojammin | 112 | BY 3.0 | bass music, cinematic, house / techno |
| [216809](https://freesound.org/s/216809/) | mauxuam | 87 | CC0 | bass music, global, hip hop, house / techno |
| [23042](https://freesound.org/s/23042/) | kkz | 80 | CC0 | global, hip hop, electronic |
| [240971](https://freesound.org/s/240971/) | drandarko | 120 | CC0 | cinematic, electronic, house / techno |
| [244338](https://freesound.org/s/244338/) | Insidebeat | 118 | CC0 | bass music, hip hop, electronic |
| [252624](https://freesound.org/s/252624/) | oymaldonado | 110 | BY 3.0 | bass music, live sounds, global |
| [25766](https://freesound.org/s/25766/) | jim68000 | 90 | BY 3.0 | bass music, global |
| [261318](https://freesound.org/s/261318/) | Xinematix | 120 | BY 3.0 | cinematic, global, other dance music |
