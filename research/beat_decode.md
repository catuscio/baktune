# Beat This! decoding audit / 선택 팩 디코딩 검증

2026-12-20 · Source experiment with the two [pinned local ONNX exports](beat_candidates.md).
Only the tempo summary changed. No marker was inserted, deleted or moved.
The packs stay opt-in. A failed worker falls back to DSP. A model cannot
select a grid, settle competing DSP alternatives or override a supplied BPM.
See [paired public responses](pack_comparison.md).

검증된 로컬 ONNX 두 팩을 각각 새 임시 HOME에서 선택한 소스 실험이다.
템포 요약만 변경했다. 박과 첫 박 마커의 위치와 개수는 유지했다. 설치와 활성화는
계속 연주자가 선택하며 실패 시 기본 분석으로 돌아간다. 모델은 연주자의 BPM이나
두 후보 사이의 선택을 대신할 수 없다. 실제 반환 상태는 [별도 비교](pack_comparison.md)를 참고한다.

## What changed / 변경점

The [paper](https://arxiv.org/abs/2407.21658) and pinned upstream
[postprocessor](https://github.com/CPJKU/beat_this/blob/b95c8ab0c58c2d9fcfd40508ae8dffbc05ac4f5c/beat_this/model/postprocessor.py)
support minimal decoding. The adapter keeps positive seven-frame local maxima,
merges adjacent ties, and uses frame index / 50 s. It limits downbeat
snapping to 120 ms. At 144 BPM a regular beat is 20⅚ frames. A median
of 21 frames gives 142.86 BPM even for a perfect clock. We now average
only gaps within 15% of the median when at least eight gaps and at least
half of all gaps support it. Short or inconsistent trains retain the
median. Fewer than four markers or an out-of-range median give no BPM.

공식 최소 디코더와 같이 7프레임 안의 양수 극댓값을 고르고 인접한 동률을
합친다. 시각은 프레임 번호를 50으로 나눈 초다. 첫 박은 120ms 이내의 박에만
맞춘다. 144 BPM의 한 박은 20과 5/6프레임이라 중앙값 21프레임만 사용하면
142.86 BPM이 된다. 중앙값과 15% 미만 차이인 간격이 8개 이상이고 전체의
절반 이상일 때만 그 평균을 사용한다. 짧거나 불안정하면 중앙값을 유지한다.
마커 4개 미만이거나 중앙값이 허용 범위 밖이면 BPM을 반환하지 않는다.

## Raw model BPM / 모델 BPM

All cells show hits before → after, at ±3%. Octave permits half or
double as well. Missing estimates are misses. The mixed-genre loops have
tempo labels only. Estimates are available on every guitar and drum clip
and on 38/40 Small and 39/40 Full loops, unchanged. No prior strict hit
was lost. One Small octave hit was lost on GuitarSet 301–360, where a
108 BPM target gave 214.29 then 207.98. The 180-take aggregate uses
three specified groups, distinct from the first 180 used in the external
DSP comparison.

각 셀은 전체 표본에서 ±3% 이내 적중 수의 변경 전→후다. 배속 허용 열은
절반과 두 배도 포함한다. 미상도 분모에 넣었다. 기타와 드럼은 전곡, 루프는
Small 38/40·Full 39/40에서 BPM을 반환했으며 보류 수는 동일하다. 엄격 기준의
기존 적중 손실은 없었다. 301~360번 중 108 BPM 한 곡에서 Small이
214.29→207.98로 바뀌어 배속 허용 적중 한 건을 잃었다. 합계 180곡은 아래
세 묶음이며 외부 DSP 비교의 처음 180곡과 구성이 다르다.

| Cohort / 표본 | n | Small | Full | Small octave / 배속 | Full octave / 배속 |
| --- | ---: | ---: | ---: | ---: | ---: |
| GuitarSet 121–180 development / 개발 | 60 | 40→44 | 38→40 | 45→52 | 44→53 |
| GuitarSet 301–360 check / 검증 | 60 | 39→41 | 32→33 | 47→50 | 39→46 |
| GuitarSet 61–120 final check / 추가 검증 | 60 | 42→45 | 31→32 | 45→49 | 43→47 |
| GuitarSet combined / 합계 | 180 | 121→130 | 101→105 | 137→151 | 126→146 |
| Groove MIDI Dataset audio / 전자드럼 | 26 | 25→25 | 24→24 | 26→26 | 26→26 |
| Freesound loops / 루프 | 40 | 20→24 | 24→26 | 29→34 | 29→33 |

The first check froze the median neighborhood and majority rule. Testing
only the first four predicted beats showed that unconstrained averaging
lost three strict hits across the two models on 301–360. The eight-gap
floor was fixed before rechecking 61–120 and Freesound. It also protects
all four-beat prefixes. All guitar and loop material had prior DSP exposure.
Model training overlap is unknown. GuitarSet players and arrangements recur.

첫 검증 전 중앙값 주변 범위와 지지 비율을 고정했다. 예측한 첫 네 박만
사용하면 최소 간격 수 제한이 없을 때 301~360번 두 모델 합산 세 건이
후퇴했다. 8개 하한을 고정한 뒤 61~120번과 Freesound를 추가 검증했다.
기타와 루프는 앞서 DSP 검증에 사용했다. 모델 훈련 자료 중복은 알 수 없으며
기타 연주자와 편곡이 반복된다.

## Markers / 마커

One-to-one chronological matching within 70 ms, pooled over centered
16-second windows. P, R and F1 are percentages. Bias is mean matched
prediction minus annotation. GMD is a metronome-grid diagnostic with
quarter notes from time zero and every fourth beat as bar one. Its labels
do not independently locate perceived attacks. The opposite bias signs
on drums and guitars argue against adding a fixed time correction.

가운데 최대 16초에서 ±70ms 일대일 시간순 매칭으로 합산했다. 정밀도·재현율·
F1은 백분율이다. 편향은 대응한 예측 시각에서 주석 시각을 뺀 평균이다.
GMD는 시각 0부터 명목 BPM과 4박 주기로 세운 메트로놈 기준이며 실제 지각한
타격 위치를 독립 주석한 자료는 아니다. 드럼과 기타의 편향 부호가 달라
일괄 시간 보정은 적용하지 않았다.

| Reference / 기준 | Pack | Match / extra / missed · 일치 / 추가 / 누락 | P | R | F1 | Bias ms / 편향 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| GuitarSet beats 5,868 | Small | 4725 / 1863 / 1143 | 71.72 | 80.52 | 75.87 | +7.20 |
| GuitarSet beats 5,868 | Full | 5300 / 2322 / 568 | 69.54 | 90.32 | 78.58 | +4.93 |
| GuitarSet downbeats 1,442 | Small | 985 / 1165 / 457 | 45.81 | 68.31 | 54.84 | +7.03 |
| GuitarSet downbeats 1,442 | Full | 1093 / 1432 / 349 | 43.29 | 75.80 | 55.10 | +5.56 |
| GMD beats 901 | Small | 846 / 31 / 55 | 96.47 | 93.90 | 95.16 | −5.67 |
| GMD beats 901 | Full | 822 / 30 / 79 | 96.48 | 91.23 | 93.78 | −6.37 |
| GMD downbeats 231 | Small | 215 / 37 / 16 | 85.32 | 93.07 | 89.03 | −4.31 |
| GMD downbeats 231 | Full | 214 / 23 / 17 | 90.30 | 92.64 | 91.45 | −5.36 |

## Rejected changes / 채택하지 않은 실험

- On 121–180 unrestricted nearest-beat snapping as in upstream minimal
  decoding gave downbeat F1 51.20/54.03 versus 51.45/54.17 for Small/Full.
  Raising both logit thresholds to 1 gave 55.63/58.82 but missed an additional
  30/19 downbeats. Parabolic subframe interpolation reduced median absolute
  beat error from 17.91/15.63 to 16.41/13.82 ms, while ±20 ms F1 fell from
  49.01/54.29 to 46.85/53.43.
- [Upstream inference](https://github.com/CPJKU/beat_this/blob/b95c8ab0c58c2d9fcfd40508ae8dffbc05ac4f5c/beat_this/inference.py)
  allows short inputs. Fixed ONNX needs 1,500 frames. Replacing zero fill
  with centered reflected context on 12 eight-second inputs (121–132)
  dropped beat F1 from 67.77/71.15 to 50.00/57.14.
- [Upstream frontend](https://github.com/CPJKU/beat_this/blob/b95c8ab0c58c2d9fcfd40508ae8dffbc05ac4f5c/beat_this/preprocessing.py)
  uses a 1,024-sample transform and 441-sample hop. On GMD, averaging
  channels with SciPy resampling gave beat F1 95.16/94.98 and downbeat F1
  90.53/92.08. Using the upstream mean plus soxr 1.2.0 in the isolated
  reference environment gave 95.17/94.74 and 90.38/92.27. This is a
  frontend sensitivity comparison with the same exported network. Averaging
  can cancel opposite-polarity stereo. No channel or dependency change was made.

- 121~180번에서 공식 방식처럼 첫 박을 거리 제한 없이 옮기면 Small/Full의
  첫 박 F1은 51.20/54.03이었다. 기존은 51.45/54.17이었다. 두 임계값을
  1로 높이면 55.63/58.82까지 올랐지만 첫 박 30/19개를 더 놓쳤다.
  포물선 보간은 중앙 절대오차를 줄였지만 ±20ms 박 F1이 49.01/54.29에서
  46.85/53.43으로 떨어졌다.
- 공식 가변 길이 입력과 달리 고정 ONNX는 1,500프레임을 받는다.
  121~132번 12곡의 8초 입력을 반사 패딩하면 기존 0 패딩 대비 박 F1이
  67.77/71.15에서 50.00/57.14로 떨어졌다.
- GMD에서 두 채널을 평균하면 박 F1 95.16/94.98, 첫 박 F1 90.53/92.08이었다.
  별도 환경에서 평균과 soxr를 함께 쓰면 각각 95.17/94.74와 90.38/92.27이었다.
  반대 위상에서 채널 평균이 소리를 상쇄할 수 있어 기존 방식을 유지했다.

## Reproduction / 재현

Use [GuitarSet](real_model_validation.md), [credited Freesound IDs](pulse_divisions.md)
and [Groove MIDI Dataset v1.0.0](https://magenta.withgoogle.com/datasets/groove)
by Google LLC under CC BY 4.0, Gillick et al., ICML 2019. GMD uses fresh
human-played electronic drum audio. Pick up to five 4/4 beat takes per
drummer in CSV order, duration 14–40 seconds, validation and test first,
excluding evaluation sessions. Eight drummers contributed. ZIP manifest
checks cover filenames and CRC. No audio or model is redistributed.

위 자료의 출처와 이용 조건을 따른다. 새 전자드럼 음원은 연주자 8명이
직접 연주했다. 평가 세션을 빼고 14~40초의 4박 리듬을 검증 및 시험 분할
우선으로 CSV 순서에 따라 연주자당 최대 5개 골랐다. ZIP 이름과 CRC를
검증한다. 원본과 모델은 재배포하지 않는다.

The research command imports and activates a verified local pack inside
a temporary HOME only with the explicit flag. It reuses one production
inference session to capture frame scores for paired trials. Inputs are
centered and reduced to mono as in the runtime. [The 60-take check](pack_comparison.md)
also calls the actual subprocess per take. Keep outputs in a private,
ignored research cache. Each output filename must be new.

명시적 옵션으로만 임시 HOME에 검증된 로컬 팩을 활성화한다. 실제 추론
세션 하나를 재사용해 디코더 비교에 필요한 프레임 점수를 저장한다.
가운데 구간과 모노 변환은 실제 경로와 동일하다. 별도 60곡 검증은 매번
실제 하위 프로세스도 호출한다. 출력은 Git에서 제외된 로컬 연구 캐시의
새 파일에 저장한다.

```sh
export PYTHONPATH=scripts
for pack in small full; do
  for batch in 2 5 1; do
    python research/beat_decode.py "$packs" "$jams" "$mono" "$cache/$pack-$batch.json" --batch "$batch" --enable-local-pack "$pack"
  done
  python research/beat_decode.py "$packs" "$midi_zip" "$groove_zip" "$cache/$pack-drums.json" --drums --enable-local-pack "$pack"
  python research/beat_decode.py "$packs" "$loop_labels" "$loops" "$cache/$pack-loops.json" --loops --enable-local-pack "$pack"
done
python research/beat_decode_score.py "$cache"/*.json
```

Add `--seconds 8 --limit 12` with and without `--reflect` on batch 2.
On drums use `--average-channels` alone and then with `--soxr`.
For each model pool matching counts over batches 2, 5 and 1.

2번 묶음에 `--seconds 8 --limit 12`를 주고 `--reflect`를 비교한다.
드럼은 `--average-channels`에 `--soxr`를 추가해 비교한다.
박과 첫 박 지표는 각 모델의 2·5·1번 묶음 매칭 수를 합산한다.

## External percussion / 외부 타악 합주

Local source test. SHA-256 prefixes pulse `15cba656→f25060fb` and
tempo_estimate `71ae15ae→9ed10ecb`. The pack weights and decoder stayed
fixed. Both sets are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Only measurements are distributed.

소스 실험이며 모델 가중치와 디코더를 유지했다. 두 자료는 CC BY 4.0으로
측정값만 공유한다.

- [Candombe](https://zenodo.org/records/6533068), Jure and Rocamora,
  with Nunes et al., ISMIR 2015. Take [8,24) seconds of each FLAC.
  Early means 1992/1995 (21, development), late means 2014 (14).
  Expert labels give 734/182 and 446/111 beats/downbeats. Beat This!
  [§4.1](https://arxiv.org/pdf/2407.21658) includes this dataset in
  training and validation. High scores here cannot establish neural
  generalization.
- [BRID](https://zenodo.org/records/14051323), Maia, de Tomaz Júnior,
  Fuentes, Rocamora, Biscainho, da Costa and Cohen. Center up to 16 s of
  each of 93 acoustic mixtures with annotations, 2,529 beats, 1,261
  first beats. The annotation positions are 1 and 2. Treat 1 as bar one.
  Training overlap is unknown. The splits were fixed before scoring.
  After first measuring the spectral autocorrelation prototype, we
  inspected all splits while tightening rejection of competing clocks.
  These are development comparisons for the final DSP.

칸돔베는 각 녹음의 8~24초를 썼다. 1992/95년 21곡으로 탐색하고
2014년 14곡을 따로 측정했다. Beat This! 훈련·검증 자료에 들어가 있어
이 결과로 모델 일반화를 판단할 수 없다. BRID는 박 위치가 1·2로 표시된
실제 합주 93개에서 가운데 최대 16초를 쓰고 1을 마디 첫 박으로 삼았다.
모델 학습과의 중복은 확인되지 않았다. 집단은 측정 전에 정했다. 첫 후보를
시험한 뒤 겹치는 박을 걸러내는 과정에서 모든 집단을 확인해 최종 DSP
비교는 개발 결과다.

Use the highest-energy channel, 24-bit mono PCM at native rate, with
drums.wav for DSP. Target BPM is 60 divided by the median annotated
beat gap inside each clip. One-value columns count strict ±3% hits and
hits allowing half/double, out of n. Other cells show pooled precision,
recall and F1 at ±70 ms. Small/Full are raw opt-in evidence. Only the
packs produce both dense streams here. The [external DSP trackers](tempo_reference.md)
produce beats. BakTune DSP did not emit any bar accent cue.

원본 표본율에서 에너지가 가장 큰 채널을 모노 24비트로 썼다. 기준 BPM은
구간 내 주석 박 간격 중앙값으로 구했다. 한 값의 적중은 전체 n개 중
±3%와 배속 허용 수다. 박·첫 박은 ±70ms 합산 정밀도/재현율/F1이다.
Small·Full은 선택 팩의 원시 근거다. 외부 DSP는 박만 출력하며 박튠 기본
DSP의 별도 첫 박 검토 제안은 0건이었다.

| Group / 집단 | Method | Strict/octave | Beat P/R/F1 | Downbeat P/R/F1 |
| --- | --- | --- | --- | --- |
| Early 21 | aubio | 20/20 | 30.58/28.20/29.34 | — |
| | librosa | 21/21 | 22.92/22.48/22.70 | — |
| | Small | 21/21 | 100/100/100 | 100/100/100 |
| | Full | 21/21 | 100/99.86/99.93 | 100/99.45/99.72 |
| Late 14 | aubio | 8/8 | 29.42/29.82/29.62 | — |
| | librosa | 13/13 | 59.33/59.19/59.26 | — |
| | Small | 14/14 | 100/100/100 | 100/100/100 |
| | Full | 14/14 | 99.77/98.88/99.32 | 99.10/99.10/99.10 |
| BRID 93 | aubio | 76/83 | 56.11/56.27/56.19 | — |
| | librosa | 89/90 | 76.59/75.80/76.19 | — |
| | Small | 76/89 | 80.70/95.41/87.44 | 53.61/43.62/48.10 |
| | Full | 68/86 | 77.33/95.89/85.61 | 54.09/53.45/53.77 |

### DSP choices / 기본 후보

Correct/offered for single answers and pairs, strict ±3%. First counts
the first entry of any nonempty list. All 60 existing responses stayed
identical. The other 68 requests cost an additional median 7.18 ms,
p95 7.51 ms in the fallback on this Mac. Each new pair still requires
the listener to choose. A model conflict still withholds any suggestion.

단일·쌍은 ±3% 정답 포함 수/제시 수, 첫 값은 모든 응답의 첫 후보 적중
수다. 기존 60개 응답은 모두 같았다. 나머지 68개의 추가 처리 시간은
이 Mac에서 중앙값 7.18ms, p95 7.51ms였다. 새 후보도 연주자가
선택해야 하며 모델 충돌 시 추천을 보류한다.

| Group / 집단 | Single / 단일 | Pair / 두 후보 | First / 첫 값 | Unknown / 보류 |
| --- | --- | --- | --- | --- |
| Early 21 | 1/1 | 10/10→17/17 | 10→17 | 10→3 |
| Late 14 | 0/0 | 2/2→6/6 | 2→6 | 12→8 |
| BRID 93 | 20/20 | 26/27→31/32 | 36→41 | 46→41 |

A single unclassified drum performance with no prior pulse can now
reuse the string detector's bounded spectral analysis. It needs at
least 12 s. Three distinct frequency bands must share a dominant
subdivision. The adjacent third and fifth harmonics must support grouping
by four. Unstable phase, rival peaks, contrary anchors or inconsistent
windows veto a pair. A previous prototype admitted two simultaneous
click trains. The revised check declined all 1,848 superposition or switch
cases from 616 random pairs of sixteenth-note noise trains at least
8% apart (equal level, second at half amplitude, or switching halfway).
This samples a finite set of conflicts. Subsequent tests on [24,40) in
27 Candombe takes with enough cached audio added 8 pairs, all first
choices correct. These reuse the same performances. The 76 GMD drum
clips in the 14–40 s non-evaluation pool gave no new responses.

단독 드럼 트랙에서 기본 후보가 없을 때만 기존 현악기용 스펙트럼 분석을
재사용한다. 최소 12초에서 세 대역의 지배적인 세부박이 같고 3·5차 배음이
4분할 해석을 지지해야 한다. 위상·다른 주기·기존 어택·구간 간 충돌은
보류한다. 초기안이 통과시킨 중첩 박을 점검해 8% 이상 차이 나는 16분음표
잡음열 616쌍의 같은 세기·절반 세기 중첩 및 중간 전환 1,848건은 모두
보류했다. 모든 충돌 사례를 보장하지 않는다. 캐시에 40초 이상 확보된
칸돔베 27곡의 겹치지 않는 24~40초에서 8쌍을 추가하고 첫 값이 모두 맞았다.
같은 연주를 재사용했다. GMD의 14~40초 비평가 세션 76개는 변화가 없었다.

Use [beat_ensembles.py](beat_ensembles.py) with the official annotation
and audio ZIPs and the [reference environment](tempo_reference.md) for
external trackers. The local run read ZIP ranges. We verified the label
ZIP digests, all 93 BRID WAV CRCs and decoded PCM fingerprints for all
three groups. Candombe used 3 MB prefixes without a whole-file checksum.
각 자료의 공식 주석·음원 ZIP으로 실행한다. 외부 비교기는 위 격리 환경을
쓴다. 이번에는 범위 요청으로 주석 ZIP 해시와 BRID 93개 WAV CRC, 세
집단의 입력 PCM을 확인했다. 칸돔베는 파일마다 앞 3MB만 받아 전체 파일
체크섬은 검증하지 않았다.

```sh
export PYTHONPATH=scripts
# early / late / brid
.venv/bin/python research/beat_ensembles.py "$split" "$labels" "$audio"
for method in aubio librosa; do
  "$py" research/beat_ensembles.py "$split" "$labels" "$audio" --reference "$method"
done
for pack in small full; do
  .venv/bin/python research/beat_ensembles.py "$split" "$labels" "$audio" --packs "$packs" --enable-local-pack "$pack"
done
```
