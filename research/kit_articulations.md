# Recurrent shell bleed on hi-hat mics / 하이햇 마이크의 반복 공진

2026-12-20 · Source experiment / 소스 실험

The [D detector](kit_external.md) and I share flux `f675dfa4`, envelope
`7f5922b7`, analyze `e1da3f36`, quantize `30bc78fe` and groove `19ccbc03`.
Only fusion changes from `25dea48f` to `7b7b552b`. These SHA-256 prefixes
identify the isolated snapshots used here. Results exclude subsequent
snare recovery and planner changes. No model, approvals or exports.

[D](kit_external.md)와 I의 차이는 마이크 통합 코드뿐이다. 위 SHA-256
앞자리는 각각 고정한 소스의 값이다. 이후 스네어 복원·계획 변경은
제외했다. 모델이나 승인·내보내기 과정은 사용하지 않았다.

A mono hat mic can carry a drum's low resonance with very little metal
attack. I checks the first 24 ms for energy concentrated below 500 Hz and
a strong spectral peak. It vetoes demotion if any overlapping 12 ms
window from −6 to +48 ms contains appreciable energy above 5 or 10 kHz.
At least two other **editable** contacts must have a similar spectrum on
the same hat channel and a matching kick, snare or tom mic on the same
path. This uses a bounded history of 20 profiles. At 24 kHz or above,
such markers remain available for protection and detail as bleed.
The test cannot establish the source of arbitrary wideband transients.

모노 하이햇 마이크에서 첫 24ms의 저역 집중과 공진을 찾는다.
−6~+48ms 구간을 12ms씩 겹쳐 분석해 5 또는 10kHz 위에 뚜렷한
어택이 있으면 보존한다. 같은 하이햇과 같은 킥·스네어·탐 마이크에서
비슷한 스펙트럼이 확인된 **편집 가능** 후보가 두 개 더 있어야 한다.
경로당 최근 20개만 비교한다. 24kHz 이상에서 해당 마커는 블리드로
분류해 보호와 상세 검토를 위해 남긴다. 광대역 어택의 출처는 여전히
구분하기 어렵다.

## Replay / 재현

- Use the [DRSKit, MuldjordKit, Google Groove MIDI v1](kit_external.md)
  and [additional articulations](kit_three.md) inputs, credits and setup.
  The [TD-11 map](https://magenta.withgoogle.com/datasets/groove) distinguishes
  closed, open, foot, ride, bell and crash. Muldjord has no separate pedal
  sample here, so its pedal labels use closed sounds. The other kits use
  dedicated pedal samples.
- Add DrumGizmo's [CrocellKit 1.1](https://www.drumgizmo.org/wiki/doku.php?id=kits:crocellkit)
  with Crocell and Jacob Olsen of JBOSound, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  From the [archive](https://drumgizmo.org/kits/CrocellKit/CrocellKit1_1.zip)
  take the twelve instrument directories in `CRO` in [the probe](kit_articulations.py).
  Sort each directory's `samples/N-name.wav` numerically by N and take
  zero-based indices `round(i*(n-1)/4)` for i=0…4. Flatten 60 WAVs
  unchanged into a separate directory. Selected members passed CRC32,
  and the script verifies aggregate SHA-256. The whole ZIP was not fetched.
  We discarded a pilot that used DrumGizmo output order. All 12 instrument
  XMLs confirm WAV **filechannel** 6/13/5 for kick inside/snare top/hat,
  14/11/10 for tom/ride/right overhead (one-based, 48 kHz).
- Use the earlier [six-mic](kit_external.md) and [three-mic](kit_three.md)
  setup for DRS and Muldjord. All inputs and generated WAVs stay local.

기존 두 키트와 GMD는 위 링크의 출처·구성과 같다. TD-11의 닫힘·열림·페달·
라이드·벨·크래시를 구분했다. Muldjord의 페달만 닫힌 소리로 대체했다.
추가 CrocellKit 1.1은 코드의 CRO 12개 폴더에서 파일 번호순으로 위의
다섯 인덱스를 뽑아 WAV 60개를 이름 그대로 모은다. 선택 파일의 CRC32와
전체 선택분 SHA-256을 검증했다. ZIP 전체는 받지 않았다. 출력 순서를 쓴
예비 실험은 폐기하고 악기 XML 12개에서 확인한 WAV 채널 순서를 적용했다.
음원은 모두 로컬에 둔다.

```sh
# Repeat with each frozen scripts directory, changing OUT.
export PYTHONPATH="$BUILD/scripts:$RESEARCH_DEPS"
python research/kit_articulations.py --kit drs --samples "$DRS" --more "$MORE" \
  --midi "$GMD" --split dev > "$OUT/art-drs-dev.json"
# For candidate comparisons append --against "$BASE/art-drs-dev.json".
# Repeat for mul with "$MUL", then both for test and reserve.
# For cro use "$CRO" without --more on test and reserve.
```

Within each GMD train drummer sort beat takes ≥20 s by SHA-256 of id.
Use zero-based indices 6…13 (even dev, odd test), then 14…21 as new
reserve schedules frozen before measuring I. The latter reuse test samples.
This is schedule separation with overlapping players and microphones.
Render the first 20 s with 0.5 s padding each side, nearest peak-ranked
velocity layers, a 10% reference peak onset and 18 ms choke on closing.
Use ±4 dB channel variation with seed 803341. Run the real analysis path
on the three synthetic tracks with nominal BPM, 0.5 s origin and default
meter. Match normal hat markers chronologically one-to-one. Count editable
and nonzero suggested moves from those pairs. Matching proposal IDs says
nothing about the quality or size of a move.

GMD train의 20초 이상 beat를 드러머별 id 해시순으로 정렬했다.
0부터 세어 6~13번은 짝수 개발·홀수 시험, 14~21번은 I 측정 전 고정한
추가 검증이다. 추가 검증은 시험 샘플을 재사용한다. 연주자와 마이크는
겹친다. 앞 20초에 양쪽 0.5초 여백을 두고 피크 순으로 벨로시티에
대응시켰다. 기준 피크 10%가 시작점이며 닫힐 때 18ms 페이드한다.
채널별 ±4dB 편차를 주고 세 트랙의 원래 BPM·0.5초 시작점·기본 박자로
분석했다. 일반 하이햇 마커를 시간순 일대일 대응해 편집 가능 수와
0이 아닌 제안을 셌다. 제안 ID 보존은 이동량·음질 검증과 별개다.

## Hat results at ±20 ms / 하이햇 ±20ms 결과

Each pair is true/false. Arrows show changes from D to I. True marker,
editable and proposed IDs were identical at ±5, 10 and 20 ms on every
row. The primary reserve check required no losses and no additional
false proposal count at ±20 ms. The test split had already been examined
for an earlier variant. Each row pools multiple schedules.

각 쌍은 정답/오검출이며 화살표는 D에서 I로의 변화다. 모든 행에서
±5·10·20ms 정답·편집 가능·제안 ID가 동일했다. 추가 검증의 주 기준은
±20ms 정답 손실과 오제안 수 증가가 없는 것이다. 시험 분할은 이전
후보에도 사용했다. 각 행은 여러 연주를 합친 값이다.

| Split / 구간 | Kit | Input SHA-256 | Normal / 일반 | Editable / 편집 가능 | Proposed / 제안 |
| --- | --- | --- | --- | --- | --- |
| Dev 29 | DRS | 264aa2d25790 | 1320/610→562 | 168/74→26 | 1/0 |
| Dev 29 | Mul | 056acb9240e4 | 1441/684 | 963/65 | 149/9 |
| Test 26 | DRS | 8b80e6b7d8f7 | 1036/884→846 | 92/71→33 | 0/0 |
| Test 26 | Mul | a97aab082bc6 | 1136/767 | 662/103 | 90/0 |
| Test 26 | Cro | 789ef66612bb | 983/1081→1057 | 328/205→181 | 39/2 |
| Reserve 40 | DRS | 50066b941a27 | 2205/902→857 | 441/139→94 | 25/0 |
| Reserve 40 | Mul | 094c6aeae5c7 | 2342/814 | 1436/98 | 186/1 |
| Reserve 40 | Cro | fc04ffcff923 | 1881/1366→1343 | 778/336→313 | 83/1 |

Reserve editable FP fell 573→505. The nearest non-hat label within 20 ms
was a tom for 58 of the 68 removed events, kick for six, snare for three
and ride for one. Proximity cannot prove the acoustic cause. Ride and
bell still account for 66 and 22 editable FP. Closed/open/pedal matches
were 4849/5385, 260/318 and 1319/1587. Quiet (velocity ≤45) matches
were 1963/2532, and simultaneous (other instrument within 10 ms)
2051/2259. The unchanged proposal counts matter. A rejected variant
allowed same-mic brightness to substitute for peer evidence and reduced
Muldjord dev editable FP 65→62 while **increasing false proposals 9→12**.

추가 검증에서 편집 가능한 오검출은 573→505였다. 감소한 68개 중 ±20ms
내 가장 가까운 다른 악기가 탐인 경우가 58개, 킥 6개, 스네어 3개,
라이드 1개였다. 시간 근접만으로 원인을 확정할 수 없다. 라이드·벨
부근에는 여전히 편집 가능 오검출 66·22개가 남았다. 닫힘·열림·페달
대응은 4849/5385·260/318·1319/1587, 약음(벨로시티 ≤45)은 1963/2532,
동시 타격(다른 악기 10ms 이내)은 2051/2259였다. 제안 수는 줄지 않았다.
다른 마이크 대신 같은 마이크의 밝은 소리도 근거로 인정한 초기안은
Muldjord 개발 편집 오검출이 65→62로 줄어도 **오제안은 9→12로 늘어**
폐기했다.

## Other checks / 추가 검증

[Three-mic controls](kit_three.md) and six-mic standard, soft, ensemble
and stress summary counts held. In the earlier DRS validation, ±5 ms
editable hat FP fell 53→22 with 236 editable TP retained. The earlier
Muldjord reserve and gain-varied transfer totals were unchanged.

In the independent [ENST noncommercial audit](kit_enst.md), Gillet and
Richard, 146 takes, the frozen I removed only 11 editable false markers
near other instruments at ±20 ms (722→711). Hat TP remained 4344/4917,
editable TP 1965, quiet TP 1039 and simultaneous TP 2180. At ±5 and
±50 ms TP counts also held. This small effect limits generalization.
Only closed and open annotations were hat references. Unmarked pedal
contacts cannot be ruled out. No ENST labels guided parameter selection.
There was no real-recording proposal or listening test.

세 마이크 대조군과 여섯 마이크 표준·약음·앙상블·스트레스의 요약
수치는 유지됐다. 기존 DRS 검증에서 ±5ms 하이햇 편집 오검출은 53→22,
편집 정답은 236개였다. 기존 Muldjord 검증과 채널 게인 변화 시험은
전체 수치가 같았다.

별도 비영리 ENST 146개 실연 검증에서 고정된 I가 줄인 ±20ms 편집
오검출은 다른 악기 부근의 11개뿐이었다(722→711). 하이햇 정답
4344/4917·편집 정답 1965·약음 1039·동시 2180이 유지됐다. ±5·50ms
정답 수도 유지됐다. 실연 개선 폭은 작다. 닫힘·열림 주석만 정답으로
사용해 미표기 페달 가능성이 남는다. ENST 주석으로 조정하지 않았으며
실연 녹음의 이동 제안·청취는 검증하지 않았다.
