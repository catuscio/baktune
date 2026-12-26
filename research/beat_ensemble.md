# Optional Beat This! ensemble / 선택형 박자 앙상블

2026-12-20 · Local source test. SHA-256 prefixes `419f83da` for
`scripts/models/beat_this.py`, `9a9fa1f2` for the worker. Installing
both weights never enables the pair. Choosing Ensemble requires separate
consent, both verified files and ONNX Runtime. It processes a single
log-mel representation with Small, then Full. The worker rechecks consent
before each session. Losing either model causes DSP fallback. Existing
tempo, disagreement and approval rules still apply.

2026년 12월 20일 로컬 소스 검증이다. 두 팩을 설치해도 앙상블은 꺼져 있다.
검증된 두 가중치와 ONNX Runtime을 갖추고 별도로 선택해야 한다. 같은
로그 멜 입력으로 Small과 Full을 차례로 실행하고 매번 활성화를 재확인한다.
하나라도 실패하면 기본 분석으로 돌아간다. 기존 템포·충돌·승인 규칙을 유지한다.

The decoder blends frame logits 60% Small and 40% Full. It fits trial
pulses by comparing aligned peak strength with expected beat count.
A weak fit keeps the merged peaks. Strong regular trains avoid pruning.
For a clear pulse, recurring accent evidence informs downbeat selection.
Newly admitted weak peaks require a positive local maximum from at least
one component within three frames. No event moves to a fitted grid.
These are raw model outputs. A score cannot confirm a tempo or approve audio.

프레임별 출력을 Small 60%, Full 40%로 합친다. 주기별로 정렬된 봉우리의
강도와 예상 박 수를 비교한다. 근거가 약하면 합친 결과를 유지하며 규칙적이고
강한 연속 박은 줄이지 않는다. 주기가 뚜렷하면 악센트 반복도 첫 박 판정에
쓴다. 추가로 채택할 약한 표시는 적어도 한 모델에 3프레임 이내의 양수
극댓값이 있어야 한다. 실제 시각을 그리드로 옮기지 않는다. 아래는 원시 모델
출력이며 점수로 BPM이나 편집을 확정할 수 없다.

## Measurements / 실측

See [sources and prior decoder](beat_decode.md), [loop credits](pulse_divisions.md)
and [GMD splits](pulse_refine.md). Center up to 16 seconds, highest-energy
channel. Strict tempo within ±3% and octave allowing half/double. Missing
counts as incorrect. Markers use chronological one-to-one matching at
±70 ms pooled within group. Each cell orders Small / Full / equal-logit
mean with standard peaks / Ensemble. GMD uses an electronic kit and
metronome grid from zero, not independent acoustic attack labels.

출처와 표본은 위 자료를 따른다. 가운데 최대 16초에서 에너지가 가장 큰 채널을
썼다. BPM은 ±3% 적중과 절반·두 배까지 허용한 적중을 구분하고 미상은 오답에
넣었다. 박과 첫 박은 ±70ms에서 시각 순으로 일대일 대응한 합산 F1이다.
셀 순서는 Small / Full / 로짓 단순 평균과 기존 검출 / 앙상블이다.
GMD 기준은 전자드럼 녹음의 시각 0에서 시작하는 메트로놈 격자다.

| Group / 표본 | Strict / 정확 | Octave / 배속 | Beat F1 % / 박 | Downbeat F1 % / 첫 박 |
| --- | --- | --- | --- | --- |
| GuitarSet 121–180 (60) | 44/40/42/50 | 52/53/54/55 | 76.43/80.82/81.60/85.01 | 51.45/54.17/56.57/60.59 |
| GuitarSet 61–120, 301–360 (120) | 86/65/78/92 | 99/93/101/107 | 75.58/77.48/79.60/81.10 | 56.63/55.56/62.33/64.80 |
| GuitarSet 1–60, 181–300 (180) | 123/106/121/136 | 141/147/153/154 | 78.08/76.84/80.48/83.72 | 58.14/57.65/63.12/66.54 |
| GuitarSet total / 합계 (360) | 253/211/241/278 | 292/293/308/316 | 76.97/77.70/80.37/83.07 | 56.49/56.36/61.74/64.95 |
| GMD short / 짧은 곡 (26) | 25/24/25/25 | 26/26/26/26 | 95.16/93.78/95.16/95.16 | 89.03/91.45/91.68/93.07 |
| GMD 40–100 s (68) | 64/67/68/67 | 64/68/68/68 | 96.28/96.68/98.02/97.68 | 90.96/93.58/94.99/95.21 |
| BRID (93) | 76/68/75/83 | 89/86/92/92 | 87.44/85.61/90.62/93.46 | 48.10/53.77/51.05/54.03 |
| Candombe (35) | 35/35/35/35 | 35/35/35/35 | 100/99.70/99.87/99.92 | 100/99.49/99.49/99.66 |
| Freesound (40) | 24/26/24/28 | 34/33/34/35 | — | — |

We developed on the first table row, the 26 GMD clips, BRID and early
Candombe. The first frozen candidate scored 135/180 on the third row.
After these checks we required positive local evidence for weak markers.
The table reflects the revised implementation. Only the 14 recordings below
were newly acquired after that guard. Performers recur and Candombe
appears in upstream training/validation. One of 69 GMD 40–100 s files
failed the built-in WAV layout check before inference. Freesound had
2/1/2/2 missing BPM estimates. Every other scored clip returned a BPM.

첫 행과 짧은 GMD 26곡, BRID, 초기 칸돔베로 개발했다. 세 번째 행에서 초안은
135/180이었다. 이후 약한 표시에는 양수 극댓값을 요구했다. 표는 이 보완을
반영한 수치다. 이 검사 이후 처음 받은 녹음은 아래 14곡뿐이다. 연주자가
겹치며 칸돔베는 원 모델 학습·검증에도 쓰였다. 40~100초 GMD 69곡 중 하나는
WAV 형식 검사에서 제외됐다. Freesound BPM 미상은 각각 2/1/2/2건이며
그 밖의 유효 입력에서는 모두 BPM이 나왔다.

Across 360 guitar clips, Ensemble gained 35 strict hits over Small
and lost 10. Against Full it gained 69 and lost 2. Beat precision/recall
was 79.68/86.76%. Downbeat precision rose from 47.03/44.43% to
61.63%, but recall fell from 70.71/77.06% to 68.65%. At ±20 ms the
ensemble's beat/downbeat F1 was 54.94/44.80%. BRID bar recall was only
50.28%. On the 68 GMD clips the simple mean beat Ensemble by one strict
hit. No approach dominated every take.

기타 360곡에서 Small 대비 35곡을 추가로 맞히고 10곡을 잃었으며 Full
대비 69곡을 더 맞히고 2곡을 잃었다. 박 정밀도/재현율은 79.68/86.76%다.
첫 박 정밀도는 47.03/44.43%에서 61.63%로 오르고 재현율은
70.71/77.06%에서 68.65%로 떨어졌다. ±20ms 박/첫 박 F1은
54.94/44.80%였다. BRID 첫 박 재현율은 50.28%에 머물렀다.
GMD 68곡에선 단순 평균이 정확한 BPM을 한 곡 더 맞혔다.

## New recordings and costs / 추가 녹음과 비용

[Google LLC, Groove MIDI Dataset v1.0.0](https://magenta.withgoogle.com/datasets/groove),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), Gillick et al.,
ICML 2019. First two non-evaluation 4/4 beat takes per drummer in CSV
order over 100 and up to 180 seconds. Seven drummers, 14 recordings.
All four methods hit all 14 strict tempos at both lengths. These are
the same recordings with different amounts of context.

구글의 위 자료에서 평가 세션을 뺀 100초 초과 180초 이하 4/4 리듬 중
연주자별 CSV 순서 첫 두 개씩 7명 14곡을 골랐다. 같은 녹음에서 중앙
구간 길이만 달리했다. 네 방식 모두 두 길이에서 BPM 14개를 모두 맞혔다.

| Center / 중앙 | Beat F1 % / 박 | Downbeat F1 % / 첫 박 |
| --- | --- | --- |
| 16 s | 98.61/98.10/98.74/98.74 | 95.24/98.51/99.50/99.50 |
| 60 s | 99.47/99.80/99.70/99.67 | 97.13/99.60/98.82/99.34 |

The isolated worker reproduced saved-logit decoding for every mode
on GuitarSet 121–125 and for Ensemble on all 14 new 16 s clips. Median seconds per fresh worker on this Mac were
1.554/1.783/2.125 and peak child RSS 440/704/726 MB (Small/Full/Ensemble).
A separate repeated 60 s clip took 4.113 s and 755 MB with Ensemble.
Corrupting each temporary copy in turn (Small, Full, Runtime) returned
DSP fallback. Selecting Small then rejected ensemble dispatch.

별도 프로세스는 GuitarSet 121~125번에서 세 모드 모두 저장한 로짓의
재계산 결과와 일치했다. 신규 14곡 중앙 16초에서도 앙상블이 전부 일치했다. 이 Mac에서 매번 새로 실행한 처리 시간 중앙값은
Small/Full/앙상블 순으로 1.554/1.783/2.125초, 자식 프로세스 최대
RSS는 440/704/726 MB였다. 반복한 60초 한 건의 앙상블은 4.113초,
755 MB였다. 임시 복사본 세 개를 각각 손상시키면 모두 기본 분석으로
돌아갔다. Small로 전환하면 앙상블 실행은 거부됐다.

On the 60 development clips, additionally averaging a 10 ms delay
reduced strict hits from 50 to 48. Combining original and time-scaled
audio (110%, 90% length, pitch also changes) cost six passes and raised
downbeat F1 from 60.59 to 63.49 but lowered beat F1 from 85.01 to 83.60
and strict hits to 47. Neither change shipped. On the [silent bar
probe](beat_candidates.py) the ensemble read 72 as 143.93 BPM. Mixing
120 with 92 or switching halfway also returned raw estimates. For all
three drum examples the end-to-end API withheld a tempo. A silent
16 s input and white noise (seed 1008, SD 0.1, 22,050 Hz) gave no
ensemble BPM, beats or downbeats.

개발 60곡에서 10ms 지연을 합치면 BPM 적중이 50에서 48로 줄었다.
원본과 길이 110%·90% 음원(음높이도 변경)을 합치면 추론 6회에 첫 박
F1이 60.59에서 63.49로 올랐으나 박 F1은 85.01에서 83.60으로,
BPM 적중은 47로 떨어져 두 안 모두 제외했다. 무음 마디 합성 실험에서
72를 143.93으로 읽었고 120과 92를 겹치거나 중간에 바꿔도 원시 추정값이
나왔다. 세 드럼 예제 모두 실제 API의 템포 추천은 보류됐다. 16초 무음과
백색잡음에서는 앙상블 BPM·박·첫 박이 모두 없었다.

## Reproduction / 재현

Use a fresh process per collection with already verified official local
weights. Each opt-in uses a disposable HOME. No downloader is invoked.
Repeat `--pair` to pool groups. GuitarSet batches 0–5 each contain 60 clips.
For `--split 2`, optionally collect with `--augment` and score with
`--views 0 1` or `--views 0 2 3`. Other split names are `drums`, `first`,
`next`, `early`, `late`, `brid` and `loops`, using the cited ZIPs.
No audio, logits or models are included here.

검증된 로컬 파일로 매번 새 프로세스에서 실행한다. 임시 HOME에서만 명시적으로
켜며 내려받지 않는다. 여러 표본은 `--pair`를 반복한다. GuitarSet은 60곡씩
0~5번이다. 배치 번호 2의 증강 비교는 위 옵션으로 실행한다.
원본·가중치·프레임별 모델 출력은 배포하지 않는다.

```sh
export PYTHONPATH=scripts
for key in small full; do
  python research/beat_ensemble_score.py --split long --audio "$gmd" --annotations "$midi" \
    --packs "$packs" --enable-local-pack "$key" --output "$key.json"
done
python research/beat_ensemble_score.py --pair small.json full.json
python research/beat_ensemble_score.py --split long --audio "$gmd" --annotations "$midi" \
  --packs "$packs" --enable-local-pack ensemble --pair small.json full.json
```

## Steady ensemble BPM / 일정한 연주의 앙상블 BPM

Source update, 2026-12-20. SHA-256 prefixes `b971ad4b` (beat adapter) and
`fa20c661` (runtime). Only the optional Ensemble evidence returned by
`runtime.beats` can change. Neither model is enabled by installation.
The raw output, beat and bar times, DSP candidates, musician's BPM and
approval path stay unchanged. Bar selection by recurring model votes
reduced downbeat F1 from 60.59 to 57.67 on the 60 development guitar
clips and from 93.07 to 89.96 on short GMD despite a BRID gain from
54.03 to 55.11. That decoder was rejected.

소스 변경은 선택형 앙상블의 참고 BPM에만 적용한다. 설치만으로 활성화되지
않는다. 모델 원시 출력, 박과 첫 박 시각, DSP 후보, 사용자가 지정한 BPM,
승인 절차는 유지했다. 마디별 반복 투표로 첫 박을 고르는 실험은 BRID에서
54.03→55.11로 올랐으나 개발용 기타 60곡과 짧은 GMD에서 각각
60.59→57.67, 93.07→89.96으로 떨어져 반영하지 않았다.

For 12–400 beats over at least five seconds, unwrap the existing pulse
phase. Take the median seconds per beat across at least 20 aligned pairs
spanning four or more intervals. Keep the old rate unless ≥90% of all
markers fit within 40 ms, the correction is ≤1% and the ±3% test stays
unchanged for **every** direct, half and double user or DSP tempo.
No rate is created from missing evidence. On synthetic 16 s linear
interval ramps spanning ±3%, ±4%, ±5%, ±8%, ±10% or ±20% at integer
60–179 BPM and rounded to 20 ms, all 720 rates stayed unchanged.
Milder fluctuations can pass. This is not a variable-tempo map.

5초 이상에 12~400박이 있으면 기존 위상을 기준으로 박 번호를 매긴다.
네 간격 이상 떨어진 정렬 쌍 20개 이상에서 한 박 길이의 중앙값을 구한다.
전체의 90% 이상이 40ms 안에 들어오고 수정 폭이 1% 이내이며 사용자·DSP
각 BPM의 원속·절반·두 배에 대한 ±3% 판정이 모두 그대로일 때만 적용한다.
누락된 BPM을 새로 만들지 않는다. 16초 동안 박 간격이 위 범위로 선형
변화하는 합성 720건에서는 기존 값을 유지했다. 더 완만한 변화는 통과할 수
있으며 템포 변화 지도를 만드는 기능은 아니다.

Each cell counts hits in **Small / Full / raw Ensemble / refined Ensemble**
order without a competing reference. Grid MAE uses only original Ensemble
hits at ±3%. For each clip, subtract a constant-period grid from the
annotated beat times, center by the median offset, and average absolute
residuals. Then average equally over clips. This measures accumulated
period error assuming a known beat order and fitted origin. It does not
score marker detection, downbeat choice or editing. On acoustic music a
single nominal BPM can differ from the best constant grid.

적중 수는 별도 기준 BPM 없이 **Small / Full / 기존 앙상블 / 보완 앙상블**
순서다. 그리드 오차는 기존 앙상블 ±3% 적중곡에 한정했다. 주석의 박
시각에서 일정한 박 간격의 격자를 빼고 중앙값만큼 시작점을 맞춘 뒤
절대 오차의 평균을 곡별로 구해 동등하게 평균했다. 박 순서를 알고 시작점을
맞춘 상태의 주기 누적 오차를 평가한다. 타격 검출·첫 박·편집의 정확도와
구별해야 한다. 실제 연주는 명목 BPM과 최적의 고정 격자가 다를 수 있다.

| Group / 표본 | ±0.2% | ±0.5% | ±3% | Grid MAE ms / 그리드 오차 |
|---|---:|---:|---:|---:|
| GuitarSet 121–180 (60) | 22/23/25/36 | 37/34/44/46 | 44/40/50/50 | 11.45 → 7.52 |
| GuitarSet 61–120, 301–360 (120) | 33/37/48/75 | 65/59/79/84 | 86/65/92/92 | 10.39 → 6.80 |
| GuitarSet 1–60, 181–300 (180) | 71/59/75/107 | 102/97/123/126 | 123/106/136/136 | 11.30 → 8.43 |
| GuitarSet (360) | 126/119/148/218 | 204/190/246/256 | 253/211/278/278 | 11.03 → 7.72 |
| GMD short (26) | 12/15/15/22 | 25/23/24/24 | 25/24/25/25 | 7.39 → 4.47 |
| GMD mid (68) | 40/51/45/50 | 63/67/66/66 | 64/67/67/67 | 5.90 → 5.15 |
| GMD long, 16 s (14) | 7/10/9/8 | 14/12/14/14 | 14/14/14/14 | 7.74 → 6.22 |
| GMD long, 60 s (14) | 14/14/14/14 | 14/14/14/14 | 14/14/14/14 | 5.70 → 2.77 |
| BRID (93) | 32/31/38/38 | 60/60/71/71 | 76/68/83/83 | 12.73 → 11.08 |
| Candombe (35) | 12/20/19/18 | 31/32/32/31 | 35/35/35/35 | 14.04 → 12.79 |
| Freesound (40) | 18/20/23/25 | 20/23/26/27 | 24/26/28/28 | — |
| BRID intro (24) | 4/3/3/3 | 10/4/12/10 | 10/6/15/15 | 15.36 → 15.26 |
| Candombe intro (34) | 4/3/6/8 | 12/13/20/18 | 25/28/30/30 | 14.64 → 13.41 |
| GMD, last 12 s (30) | 15/18/17/17 | 23/26/28/27 | 27/28/29/29 | 6.41 → 5.53 |

The last three rows use **88 disjoint excerpts of previously studied
recordings**, after freezing the criterion. Run the commands above with
`--edge` for `brid`, `early`, `late` and `next`. The first eight seconds
must precede the normal acoustic excerpt and have at least four annotated
beats. GMD uses the final twelve seconds. Pool early and late for Candombe.
The scorer prints hit counts at ±0.2%, ±0.5%, ±1% and ±3%. All ±3%
decisions held, but ±0.5% fell from 60 to 55 hits on these 88 excerpts.
Individual errors can rise even with lower mean drift. The earlier
collections informed development or prior inspections. A 12-excerpt
spot check through the isolated active Ensemble worker matched predicted
BPMs and sample positions, including eight rate refinements.

마지막 세 행은 기준 고정 후 기존 녹음에서 앞선 구간과 겹치지 않게 뽑은
88개 구간이다. 연주자가 독립적인 외부 검증은 아니다. 위 명령에
`--edge`를 추가하고 `brid`, `early`, `late`, `next`를 사용한다. 어쿠스틱은
기존 구간 앞의 첫 8초에 주석이 4박 이상인 경우, GMD는 마지막 12초다.
칸돔베는 early와 late를 합쳤다. 출력은 ±0.2%, ±0.5%, ±1%, ±3% 순이다.
±3% 판정은 모두 유지됐지만 이 88구간의 ±0.5% 적중은 60→55건으로
줄었다. 평균 누적 오차가 줄어도 개별 구간은 악화될 수 있다. 이전 자료는
개발 또는 앞선 검토에 쓰였다. 별도 임시 환경에서 앙상블을 직접 켜 검사한
12개 구간은 BPM이 정밀해진 8개를 포함해 예상 BPM·샘플 위치와 일치했다.
