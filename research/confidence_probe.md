# Marker confidence audit · 마커 신뢰도 점검

**Decision / 결론** · Keep the scores heuristic. No probability remapping,
new threshold or change to edit eligibility from calibration. The
[fusion follow-up](#fusion-5fd72c91) changes which markers survive. Even the same high score
can mean a plausible transient in the wrong microphone. A timestamp
match cannot show that an edit is wanted.

점수는 휴리스틱으로 유지한다. 확률 변환·새 임계값·편집 자격 변경을
점수 보정으로 채택하지 않았다. [후속 통합](#fusion-5fd72c91)에서
살아남는 마커는 달라졌다. 높은 점수라도 다른 악기에서 유입된 타격일 수 있다.
시각 일치 여부만으로 연주자가 편집을 원한다고 판단할 수 없다.

## Reproduction · 재현

2026-12-20 · Local source experiment with dual-flux-5. SHA-256 prefixes
flux f675dfa4, envelope 7f5922b7, fusion 40509cb3, spill 26b8888a,
guitar_attack d8ff03ba, bass_overlap 1f00c3ed. No data download, model
training, runtime change or rendering of an edit. Run from the source
root with Python 3.12, project dependencies, soundfile 0.14.0 and mido
1.3.3. All inputs except the generated controls are optional.

로컬 소스 버전과 해시 앞자리를 위에 기록했다. 내려받기·학습·실행 코드
변경·편집 렌더링은 없다. Python 3.12와 위 의존성으로 실행한다. 생성
대조군 외 자료는 선택 사항이다.

```sh
PYTHONPATH=scripts python research/confidence_probe.py \
  --virtuosity "$S" --mdb "$MDB" --drs "$DRS" --midi "$GMD" \
  --ag "$AG" --idmt "$IDMT_ROOT"
```

- [Synthetic snare](snare_decay.md) · Ten seed families, four patterns
  and three decay conditions. [Virtuosity](real_snare_next.md) · 496
  schedules, each with two mixes of recorded hits. 합성 스네어 시드 10개,
  패턴 4개, 감쇠 3조건과 실제 타격음 496개 배치의 두 믹스.
- [External drums](kit_external.md) · MDB Drums, 23 actual kit stems,
  CC BY-NC-SA 4.0, separate noncommercial audit. Merge annotations within
  10 ms of the first onset. Use ±20 ms because of grid granularity.
  GMD uses CC BY 4.0 DRSKit microphone samples with Google Groove MIDI
  schedules, separately matched per voice after fusion. The 40 test and
  42 validation schedules reuse the same samples. MDB 실연 23곡은 비영리
  연구로 분리했다. 첫 주석과 10ms 이내인 주석을 합치고 격자 정밀도를
  고려해 ±20ms를 썼다. GMD는 DRSKit 녹음과 연주 MIDI의 재조합이다.
  통합 후 악기별로 대응했다. 두 분할의 시간표는 다르지만 음원을 공유한다.
- [AG-PT-set](precise_guitar.md) · All 28 selected files from seven players.
  [IDMT](strings_transfer.md) · 17 bass recordings. The streaming
  measurement path exports string event confidence and eligibility for
  each detected note. Use picked guitar and finger bass at 100 BPM with
  no reference or learned offsets. AG 기타 7명 28개와 IDMT 베이스 17개는
  스트리밍 측정의 음별 점수와 편집 가능 표시를 사용했다. 100 BPM에서
  기타는 피크, 베이스는 핑거로 설정하고 기준 악기와 시차 보정은 생략했다.

## Measures · 지표

All comparisons are conditional on detection. Normal uses the drum
normal selection or all reported string notes. Edit uses the drum edit
selection or string editable flag before planning. Coverage divides the
selected count by the normal count. Recall divides matches by labels.
Match earliest feasible pairs chronologically, without reuse, separately
after each selection. A lower-scored earlier observation can consume a
label in the normal set. The output also counts editable matches using
that original assignment for comparison with the external drum tables.

검출된 마커를 대상으로 한다. 일반은 드럼 normal 또는 현악기 측정 전체,
편집은 계획 전 드럼 edit 또는 현악기 편집 가능 표시를 뜻한다. 유지율은
일반 마커 중 남은 비율이며 재현율은 정답 중 대응한 비율이다. 선택마다
시각순으로 가능한 가장 이른 일대일 대응을 다시 계산했다. 먼저 나온
낮은 점수 마커가 정답을 차지할 수 있어 최초 대응의 편집 가능 정답 수도
별도로 출력한다.

For diagnostics only, let y indicate a match and s denote the score.
Brier is mean (s−y)². Constant uses the in-sample match fraction as a
descriptive frequency baseline. ECE is the count-weighted absolute
difference of mean s and mean y within ten equal-width bins, with 1
in the last bin. AUC ranks matched above unmatched marks with half
credit for ties. It is undefined for a single outcome class.

진단 목적으로 대응 여부 y와 점수 s의 제곱 오차 평균을 Brier로 삼았다.
상수 비교는 같은 자료의 평균 정답률이다. ECE는 0.1 폭 구간별 평균
점수와 정답률 차이의 절댓값을 마커 수로 가중 평균한다. 1은 마지막
구간에 포함한다. AUC는 정답이 오검출보다 높은 순위인 비율로 동점은
절반을 인정한다. 한 결과만 있으면 계산하지 않는다.

## Earlier fusion 40509cb3 · 이전 통합 결과

Primary tolerance is ±5 ms except ±20 ms on MDB. P is precision, C is
coverage, R is label recall. All other tolerances and bins are in JSON.
주 기준은 MDB만 ±20ms, 나머지는 ±5ms다. P는 정밀도, C는 유지율,
R은 재현율이다. 각 허용 범위와 구간을 JSON으로 출력한다.

| Normal / 일반 | Count / 수 | Mean / 평균 | P | Brier | Constant / 상수 | ECE | AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Synthetic | 1,674 | 0.8964 | 1.0000 | 0.0220 | 0.0000 | 0.1036 | – |
| Virtuosity | 1,426 | 0.9278 | 0.9488 | 0.0380 | 0.0486 | 0.0358 | 0.9245 |
| MDB | 5,397 | 0.9085 | 0.9652 | 0.0359 | 0.0336 | 0.0567 | 0.8378 |
| GMD test | 9,504 | 0.9360 | 0.4535 | 0.4522 | 0.2478 | 0.4825 | 0.7563 |
| GMD validation | 12,327 | 0.9168 | 0.4037 | 0.4718 | 0.2407 | 0.5131 | 0.7808 |
| AG | 1,383 | 0.8706 | 0.8691 | 0.0941 | 0.1137 | 0.0257 | 0.8241 |
| IDMT | 1,001 | 0.8132 | 0.1938 | 0.5524 | 0.1562 | 0.6194 | 0.5338 |

| Selection / 선택 | Normal R | Edit P | Edit C | Edit R | ≥.95 P | ≥.95 C | Edit P − normal P, 95% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Synthetic | 0.9964 | 1.0000 | 0.2001 | 0.1994 | 1.0000 | 0.5358 | 0.0000 to 0.0000 |
| Virtuosity | 0.8015 | 0.9899 | 0.4853 | 0.4058 | 0.9952 | 0.5905 | 0.0285 to 0.0545 |
| MDB | 0.7979 | 0.9994 | 0.3231 | 0.2670 | 0.9972 | 0.4556 | 0.0206 to 0.0539 |
| GMD test | 0.9141 | 0.9352 | 0.2029 | 0.3824 | 0.6177 | 0.6309 | 0.4564 to 0.5060 |
| GMD validation | 0.8964 | 0.8254 | 0.2374 | 0.4352 | 0.5969 | 0.5458 | 0.3354 to 0.4934 |
| AG | 0.9812 | 0.9518 | 0.7057 | 0.7584 | 0.9850 | 0.5792 | 0.0561 to 0.1084 |
| IDMT | 0.2046 | 0.2170 | 0.4925 | 0.1129 | 0.2136 | 0.4116 | -0.0058 to 0.0514 |

Paired percentile intervals use 2,000 bootstrap draws (seed 39166) by
seed family, paired mix schedule, MDB track, GMD performance, AG player
or IDMT recording. The score-only ≥.95 columns apply to normal markers.
Shared samples, performers and small cluster counts limit generalization.
In GMD validation, re-matching gives 2,416 of 2,927 eligible markers,
versus 2,410 correct flagged markers in the full assignment.

시드 39166으로 2,000회 대응 부트스트랩 백분위 구간을 계산했다.
묶음 단위는 합성 시드, 같은 배치의 두 믹스, MDB 곡, GMD 연주, AG 연주자,
IDMT 녹음이다. ≥.95 열은 일반 마커에 점수만 적용했다. 표본 공유와 적은
묶음 수 때문에 일반화에는 한계가 있다. GMD 검증에서 편집 가능 2,927개 중
재대응은 2,416개, 전체 마커의 기존 대응 유지는 2,410개가 일치했다.

| GMD validation / 검증 | Normal P | Edit P | Edit C | Edit + ≥.95 P | Edit + ≥.95 C | Edit P − normal P, 95% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| kick | 0.2558 | 0.8841 | 0.1885 | 0.9293 | 0.1753 | 0.5656 to 0.6779 |
| snare | 0.5380 | 0.8992 | 0.3254 | 0.9038 | 0.3217 | 0.2427 to 0.4765 |
| hat | 0.7531 | 0.5244 | 0.2320 | 0.4813 | 0.1928 | -0.3596 to -0.0636 |
| tom | 0.2250 | 0.8271 | 0.2240 | 0.8011 | 0.1725 | 0.4262 to 0.7428 |

Normal accuracy rose across occupied score bins for Virtuosity and MDB.
GMD validation reversed slightly from the .6 to .7 bins (7.3% to 6.7%).
AG fell from 67.1% in the .6 bin to 64.2% in the .8 bin. IDMT fell
from 25.0% in the .8 bin to 21.5% above .9. Its normal precision spans
19.4% at ±5 ms to 90.0% at ±50 ms, consistent with [annotation
sensitivity](bass_transfer.md). Synthetic precision at ceiling provides
no negative class to rank. The largest practical warning is the hi-hat.
Its selected subset has lower precision, and tightening the cutoff loses
both precision and coverage. Check source attribution and protected
articulations separately before testing any new eligibility policy.

Virtuosity와 MDB는 점수 구간별 정답률이 증가했다. GMD 검증은 .6 구간
7.3%에서 .7 구간 6.7%로, AG는 .6 구간 67.1%에서 .8 구간 64.2%로
낮아졌다. IDMT는 .8 구간 25.0%에서 .9 이상 21.5%로 낮아졌다. IDMT의
일반 정밀도는 ±5ms 19.4%, ±50ms 90.0%로 주석과 허용 범위에 민감하다.
합성 대조군은 오검출이 없어 순위 판단이 불가능하다. 특히 하이햇은
편집 가능 마커의 정밀도가 더 낮고 임계값을 높이면 정밀도와 유지율이
모두 떨어졌다. 편집 조건 변경을 시험하기 전에 악기 귀속과 보호된
주법을 따로 확인해야 한다.

## Fusion 5fd72c91

Same probe, same GMD inputs, same ±5 ms matching, only the fusion module
changed from the archived local 40509cb3 to 5fd72c91. All other suites
retained their primary normal and edit match totals. Test and validation
were already inspected. This is a paired diagnostic on those schedules.

같은 GMD 입력과 ±5ms 대응 기준으로 로컬 보관본 40509cb3에서 5fd72c91로
통합 모듈만 바꿨다. 다른 자료의 주 기준 일반·편집 대응 수는 유지됐다.
두 분할 모두 이미 살펴본 시간표로 대응 비교했다.

| Split / 분할 | Normal P | Normal R | Edit P | Edit matches / eligible · 편집 대응 / 후보 | Edit R | Normal ECE | Normal Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Test | .4535→.5295 | .9141→.9139 | .9352→.9575 | 1803/1928→1803/1883 | .3824 | .4825→.4109 | .4522→.3877 |
| Validation | .4037→.4754 | .8964→.8955 | .8254→.9282 | 2416/2927→2416/2603 | .4352 | .5131→.4431 | .4718→.4074 |

| Validation / 검증 | Normal P | Normal matches / 일반 대응 | Edit P | Edit C | Eligible / 후보 | Unmatched eligible / 미대응 후보 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| kick | .2558→.3013 | 1300→1295 | .8841→.9147 | .1885→.2154 | 958→926 | 111→79 |
| snare | .5380→.6516 | 1756→1756 | .8992→.9735 | .3254→.3640 | 1062→981 | 107→26 |
| hat | .7531→.8584 | 1461→1461 | .5244→.8166 | .2320→.1698 | 450→289 | 214→53 |
| tom | .2250→.2605 | 459→459 | .8271→.9287 | .2240→.2310 | 457→407 | 79→29 |

Normal matches fell by one in test and five in validation, all five
validation losses on kick. Re-matched edit totals stayed level per validation
role. Keeping the original assignment instead gives 1,798 test and 2,410
validation matches for both versions. Unchanged totals do not prove marker
identity. Coverage can increase as the normal denominator shrinks.

일반 대응 수는 테스트에서 1개, 검증에서 5개 줄었다. 검증 감소분은 모두
킥이다. 편집 후보 재대응 수는 검증 악기별로 유지됐다. 최초 대응을 유지하면
두 버전 모두 테스트 1,798개, 검증 2,410개다. 합계가 같아도 같은 마커인지
확인할 수 없다. 일반 검출이 더 많이 줄면 후보 유지율은 오를 수 있다.

For validation hats, paired 95% intervals for the precision change across
versions are +4.87 to +16.86 percentage points for normal and +13.44 to
+41.71 for edit. Within 5fd72c91, edit minus normal spans −18.12 to +5.85
points. The earlier negative gap is now uncertain. Edit recall remains
236/1,638. Adding the .95 cutoff yields .8036 precision and .1316 coverage.
The high remaining pooled ECE and inconsistent role effects still argue
against interpreting the score as a probability.

검증 하이햇의 버전 간 정밀도 변화에 대한 대응 95% 구간은 일반 +4.87~+16.86%p,
편집 +13.44~+41.71%p다. 새 버전 안에서 편집과 일반의 차이는
−18.12~+5.85%p로 이전의 음수 격차가 불확실해졌다. 편집 재현율은
236/1,638로 같다. .95를 추가 적용하면 정밀도 .8036, 유지율 .1316이다.
전체 ECE가 여전히 크고 악기별 차이가 있어 점수를 확률로 쓰기 어렵다.

Use the two source roots with the hashes above. Keep the schedule order
fixed. The comparison resamples the same 42 validation performances in
pairs with the earlier seed and draw count. 위 해시의 두 소스 루트와 동일한
시간표 순서를 사용한다. 같은 시드와 횟수로 검증 연주 42개를 짝지어 재표집한다.

```sh
d=$(mktemp -d)
PYTHONPATH="$PREVIOUS/scripts" python research/confidence_probe.py --drs "$DRS" --midi "$GMD" > "$d/previous.json"
PYTHONPATH=scripts python research/confidence_probe.py --drs "$DRS" --midi "$GMD" > "$d/candidate.json"
PYTHONPATH=scripts python research/confidence_probe.py --compare-hats "$d/previous.json" "$d/candidate.json"
```

## Transfer across kits and players · 마이크와 연주자 변화

2026-12-20 · Frozen N, SHA-256 prefixes flux `17fee9a4`, fusion
`7b7b552b`, spill `26b8888a`, quantize `69900ec7`, analyze `e1da3f36`,
performance_analysis `608744a2`. This precedes further leakage guards.

[Transfer probe](confidence_probe_transfer.py) uses actual synthetic
`hits.csv` rows including rounding and nonzero proposals, the equivalent
normal and edit fields for [ENST](kit_enst.md) without planning, and
[AG-PT-set](precise_guitar.md) measurement rows. Unlike the earlier sweep,
assign each label once before filtering. At ties, average the boundary
group proportionally. The top half measures precision at 50% coverage
within each row. Keep ±20 ms drums separate from ±5 ms guitar.

이후 블리드 판정 변경 전 N을 고정했다. 합성 연주는 실제 CSV 반올림과
제안까지, ENST는 제안 없이 같은 일반·편집 가능 필드까지, 기타는 측정
행까지 사용했다. 이전 실험과 달리 필터 적용 전에 대응을 고정했다.
상위 절반 정밀도는 각 행의 점수 동점을 비례 배분한다. 드럼 ±20ms와
기타 ±5ms는 따로 해석한다.

Only CC BY [DRS and Mul dev](kit_articulations.md) or AG dev provide
the source rate and ten equal-width score bins, separately by role and
eligibility. Each rate is (matches + 1)/(count + 2). For bins under 30
observations substitute the overall source rate within that row.
ENST is independent evaluation only. Columns show mean heuristic,
precision, top-half precision, raw ECE, then Brier for raw score /
source rate / transferred bins. Lower Brier is better.

CC BY DRS·Mul 개발분 또는 AG 개발분에서만 악기와 편집 가능 여부별로
기저율과 동일 폭 10구간을 구했다. 대응 수에 1, 표본 수에 2를 더해
나눴다. 30개 미만인 구간은 해당 행의 개발 기저율로 대체했다. ENST는
독립 검증만 했다. Brier는 원점수/개발 기저율/구간 이전 순이며 낮을수록 좋다.

| Target / 대상 | n | Mean / 점수 | P / 정밀도 | P@50 | ECE | Brier |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| DRS reserve, normal hat | 3062 | .918 | .720 | .815 | .198 | .228 / .203 / .195 |
| Mul reserve, normal hat | 3156 | .960 | .742 | .920 | .218 | .227 / .194 / .187 |
| Cro reserve, normal hat | 3224 | .881 | .583 | .663 | .297 | .323 / .254 / .250 |
| Cro reserve, editable hat | 1091 | .926 | .713 | .792 | .213 | .244 / .249 / .255 |
| ENST normal kick | 5796 | .915 | .711 | .921 | .205 | .212 / .222 / .163 |
| ENST normal snare | 9100 | .925 | .485 | .583 | .440 | .438 / .312 / .319 |
| ENST normal hat | 8074 | .911 | .538 | .572 | .373 | .384 / .271 / .270 |
| ENST editable hat | 2676 | .947 | .734 | .711 | .212 | .245 / .231 / .231 |
| AG test-rest, normal | 14810 | .869 | .883 | .984 | .020 | .086 / .105 / .088 |
| AG test-rest, editable | 10479 | .946 | .965 | .984 | .025 | .032 / .035 / .034 |

**No probability or edit gate.** On ENST editable hats a .95 cutoff
discards 833 matches and 256 false positives, reducing precision to 1132/1587.
Across all three roles on 198 CC BY test and reserve renders, that
cutoff would withhold five of 23 matched proposals and reject no false
proposals at ±20 ms. Requiring a populated development bin with rate
≥.90 would retain all 23 but remove 240 matched and six unmatched
editable markers. These are filters on fixed output. Rerunning a planner
can change neighboring proposals. With so few actual moves and no
unmatched moves here, no false-proposal reduction can be inferred.
Keep scores as listening cues only.

**확률 변환이나 편집 제한은 채택하지 않았다.** ENST 편집 가능 하이햇에
.95를 요구하면 정답 833개와 오검출 256개가 빠져 정밀도는 1132/1587로
하락한다. CC BY 시험·추가 검증 198개 렌더의 세 악기를 합치면 ±20ms에서
.95 기준은 대응 제안 23개 중 5개를 잃는다. 개발 구간 30개 이상·대응률
.90 이상은 제안 수를 유지해도 편집 가능 정답 240개와 오검출 6개를
제외한다. 고정 출력의 가상 필터이며 재계획하면 이웃 제안이 달라질 수
있다. 제안 표본이 작고 미대응 제안이 없어 오제안 감소를 주장할 수 없다.
점수는 청취 참고로만 사용한다.

```sh
# Use frozen N via PYTHONPATH and the input paths from the linked probes.
python research/confidence_probe_transfer.py --drs "$DRS" --mul "$MUL" \
  --more "$MORE" --midi "$GMD" --split dev > "$TMP/drums.json"
python research/confidence_probe_transfer.py --cro "$CRO" --midi "$GMD" \
  --split reserve --source "$TMP/drums.json"
# Repeat for test and for --drs / --mul with --more.
python research/confidence_probe_transfer.py --enst "$ENST" --source "$TMP/drums.json"
python research/confidence_probe_transfer.py --ag "$AG" --split dev > "$TMP/ag.json"
python research/confidence_probe_transfer.py --ag "$AG" --split test-rest --source "$TMP/ag.json"
```
