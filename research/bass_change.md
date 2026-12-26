# Finger bass contact timing · 핑거 베이스 어택 시각

The source screen now checks for a recurring early change in the old note's
prediction error. This adjusts **when** a detected note starts. No notes
are added, no new edit permission is granted, and the original audio stays
local. No model was used. The virtual-reference tests exercise proposals
only. They do not establish perceived timing or approve edits.

소스의 핑거 베이스 분석은 직전 음의 예측 오차가 반복해서 일찍 커지는지
살핀다. 이미 검출한 음의 시작 시각만 조정한다. 음이나 편집 권한을 추가하지
않는다. 음원은 로컬에 두고 모델 없이 실행했다. 가상 기준 실험은 제안
단계까지다. 실제 지각 시점과 편집 승인을 판단하지 않는다.

## Sources and first diagnosis · 입력과 원인 분해

Use the [label audit](bass_reference.md), [controls](bass_next.md) and
[34-stem splits](bass_release.md). We added the last 14 separated double-bass
recordings from [Riley & Dixon, FiloBass](https://zenodo.org/records/10069709),
with the supplied fully aligned MIDI. These share the annotation process and
recording collection. They were unseen for the first three candidates below.
The final midpoint and protection changes followed that check, so the 14
are now a replication set, not a blind confirmation. IDMT has 17 electric
finger takes with very regular timing labels. Neither corpus provides a
sample-accurate physical contact reference. Do not generalize to all basses.

[주석 특성](bass_reference.md), [대조군](bass_next.md), [기존 34곡](bass_release.md)
에 FiloBass의 나머지 더블베이스 분리 음원 14곡과 정렬 MIDI를 더했다.
같은 컬렉션과 주석 방식이다. 처음 세 후보에는 미노출이었고 이후 중간점과
보호 조건을 정할 때 결과를 확인했으므로 최종 방식에는 재검증 자료다.
IDMT 일렉트릭 핑거 17곡은 주석 시각의 규칙성이 강하다. 어느 쪽도 실제
손가락 접촉을 샘플 단위로 확정하지 못하며 베이스 전반으로 일반화할 수 없다.

Original ZIP byte ranges (inclusive), verified member CRC, local FFmpeg WAV
decode. No redistribution. 원본 ZIP의 양끝 포함 범위다. 멤버 CRC를 확인하고
FFmpeg로 WAV를 만들었다. 음원은 배포하지 않는다.

| Bytes | SHA-256 |
|---|---|
| 23162697–66372017 | c8e6ec2644836094cb8979f57bdd6e7c564fb0468b3df4beaa9c2bc319851a0b |
| 83628664–89570112 | 7f408abe849e71c4b4522376f679ff252a562284d92f6b4b9e6ecf6e04d68130 |
| 271317888–285977068 | d11eae19d90deb72220748d33466bf64aa7e6244e11dbf42a034325d25519068 |
| 366389510–433780950 | 851e043a15eb9c2822209e4bc1b661ef41660b2cd03560393e8f392129bce97c |

On the pre-contact path, count each unmatched ±50 ms label once by
the first applicable nearby observation, in table order. Peaks must reach
3% of the block maximum prominence reference. Overlapping windows can
supply several reasons. A nearby observation alone does not identify a
missed pluck. Positive times mean late.

보정 전 ±50ms 미대응 라벨별로 표의 왼쪽부터 가까운 관측을 하나씩 센다.
피크의 돌출도는 블록 최대 플럭스의 3% 이상이어야 한다. 중첩 창에서 여러
원인이 가능하다. 가까운 피크가 있다고 반드시 놓친 연주인 것은 아니다.
양수는 검출이 늦다는 뜻이다.

| Data | Miss | Claimed / 선점 | Accepted center / 통과 중심 | Attack rejected / 어택 거부 | Distance / 간격 | Weak peak / 돌출도 미달 | None / 없음 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Filo 34 | 3,035 | 214 | 10 | 439 | 120 | 1,722 | 530 |
| IDMT | 47 | 0 | 2 | 13 | 3 | 16 | 13 |

Tightening from ±50 to ±5 ms reduces matches by 19,023 on Filo 34 and
707 on IDMT, rematching at each tolerance. The ±50 ms median signed
errors are +1.30 and +3.54 ms. Song medians span −5.88…+11.23 and
−15.69…+20.14 ms. No label-derived shift was applied.

±50ms에서 ±5ms로 좁혀 다시 대응하면 Filo 34곡 19,023건, IDMT 707건이
줄어든다. ±50ms 부호 오차 중앙값은 +1.30, +3.54ms다. 곡별 중앙값은
각각 −5.88…+11.23, −15.69…+20.14ms다. 주석에서 얻은 시차를 적용하지 않았다.

## Candidate selection · 후보 선정

* **Innovation.** On passages where the body markers equal spectral centers,
  move to a sustained residual-power change 2–16 ms earlier. Filo 34/14
  matches at ±5 ms rose by 1,190/332 but eligible ±50 ms matches fell
  545/274. On the 34, keeping the same eligibility mask instead gives +14.
  Of 872 eligibility losses, 611 were slow, 261 grid or strength related.
  There were 302 gains. The 30 ms protection was working as designed.
  스펙트럼 중심과 기존 마커가 같은 구간에서 예측 잔차 전력 변화점으로
  2~16ms 앞당겼다. 34/14곡 ±5ms 대응은 1,190/332개 증가했지만 편집 가능
  ±50ms 대응은 545/274개 감소했다. 34곡에서 기존 편집 가능 집합을 유지하면
  14개 증가한다. 제외 872건 중 느린 어택 611건, 나머지는 박 위치 또는
  강도 때문이었다. 302건이 새로 포함됐다. 30ms 보호는 의도대로 작동했다.
* **Quick.** Requiring the strongest of eight 5 ms blocks in the first
  half still cost 24 eligible ±50 ms matches on the 34. On the 14,
  five more eligible markers went unmatched. 첫 40ms 중 앞 절반에 정점이
  있는 경우로 제한해도 기존 34곡 편집 가능 대응이 24건 감소했고
  14곡은 편집 가능 미대응이 5건 늘었다.
* **Recover.** Lowering peak prominence by half, then requiring innovation,
  sustained body and new harmonic evidence added 67/38 markers. They
  gained 49/23 matches at ±50 ms, only 16/7 at ±5 ms. Eligible ±5 ms
  unmatched rose by 8/3. Kept out. 돌출도 문턱을 절반으로 낮추고 잔차
  상승과 지속음 및 새 배음을 요구하면 67/38개가 추가됐다. ±50ms 대응은
  49/23, ±5ms는 16/7개 늘었다. 편집 가능 ±5ms 미대응도 8/3개 늘어 제외했다.

## Selected source path · 소스 반영

Fit a 14-tap regularized linear predictor to the preceding note at roughly
4 kHz. Find a variance split minimizing the sum of sample-count-weighted
log powers. Require a sustained fourfold rise and twice the prior power
in the first 6 ms. Demand at least three supporting attacks covering at
least one third of the read. Use the midpoint of the old marker and the
change, with the original 40 ms body level. Keep the original when the
grid slot, edge, pickup boundary or slow-attack decision would change,
the neighborhood is shorter than 120 ms, or context is incomplete.
These heuristics are not a confidence calibration.

약 4kHz로 줄인 직전 음으로 정규화된 14탭 선형 예측기를 구한다. 잔차 로그
전력을 구간 길이로 가중한 합이 가장 작은 분산 변화점을 찾는다. 전력이
4배 이상 지속 상승하고 첫 6ms도 2배 이상이어야 한다. 한 번에 읽은 구간에서
세 음 이상이자 전체의 1/3 이상일 때 기존 마커와 변화점의 중간을 택한다.
강도는 기존 40ms 몸통으로 잰다. 박 위치·경계·첫 음 포함 여부·느린 어택
판정이 달라지거나 이웃 간격이 120ms 미만이거나 맥락이 부족하면 원래
시점을 쓴다. 이 조건은 신뢰도를 확률로 보정하는 절차가 아니다.

Chronological one-to-one pooled counts at ±5/10/30/50 ms. No fitted offset.
The 100 BPM finger screen uses 16 subdivisions, no tempo map and no
reference during detection. Editable markers are matched again independently.
편집 가능한 마커도 별도로 일대일 재대응했다. 표의 수치는 ±5/10/30/50ms
순서다. 100 BPM, 16분할 핑거, 템포 맵과 기준 악기 없는 검출 단계다.

| Set | Labels / found / eligible | F1 % | Eligible matches | Eligible unmatched |
|---|---|---|---|---|
| Filo 34 body | 37186 / 39445 / 17688 | 39.483/64.285/86.030/89.131 | 6901/11210/14909/15453 | 10787/6478/2779/2235 |
| Filo 34 contact | same | 40.822/65.637/86.070/89.152 | 7209/11537/14919/15457 | 10479/6151/2769/2231 |
| Filo 14 body | 15372 / 16104 / 7648 | 35.379/59.150/83.518/87.228 | 2631/4418/6320/6602 | 5017/3230/1328/1046 |
| Filo 14 contact | same | 36.479/60.008/83.556/87.266 | 2749/4506/6326/6606 | 4899/3142/1322/1042 |
| IDMT both | 948 / 1001 / 493 | 19.908/39.610/79.015/92.458 | 107/209/410/471 | 386/284/83/22 |

Across all 48 FiloBass stems (52,558 labels, 55,549 markers, 25,336 eligible),
±5 ms F1 rose from 38.288% to 39.557%. Editable ±5 ms matches rose from
9,532 to 9,958. FiloBass 48곡 합계 라벨 52,558개, 마커 55,549개, 편집
가능 25,336개에서 ±5ms F1은 38.288%에서 39.557%로, 편집 가능한 대응은
9,532개에서 9,958개로 증가했다.

4,969/1,758/0 timestamps changed. The same markers remained eligible.
Paired song bootstrap 95% intervals for F1 gain in percentage points
(4,000 draws, seed 59183) at ±5 ms were +0.77…+1.98 and +0.37…+1.99.
Two and one takes respectively lost ±5 ms matches. The 3,601 controls
(including sampled notes and hard releases) at float WAV precision have
18,361 labels and 15,973 markers. At ±5 ms, 12,164→12,216 matches,
7,591→7,621 editable matches. No tested group lost pooled matches.
A four-stem ABBA measurement of the streaming stage on the first four
FINAL files took 23.42→23.95 CPU seconds, 23.45→23.96 wall seconds
(two passes each, draft with the same predictor, local machine).

시각 4,969/1,758/0개가 바뀌고 편집 가능 집합은 동일했다. 곡별 쌍대
부트스트랩 95% 구간(4,000회, 시드 59183)의 ±5ms F1 변화는 각각
+0.77…+1.98, +0.37…+1.99%p다. 개별 곡으로는 2곡과 1곡이 하락했다.
실제 단음 샘플과 급격한 릴리스를 포함한 대조군 3,601건을 부동소수점 WAV로
평가했다. 라벨 18,361개, 마커 15,973개에서 ±5ms 대응 12,164→12,216건,
편집 가능 대응 7,591→7,621건이다. 시험한 그룹별 합산 대응 감소는 없었다.
FINAL 첫 네 곡 스트리밍을 ABBA 순서로 두 번씩 실행한 로컬 비용은
CPU 23.42→23.95초, 경과 시간 23.45→23.96초다. 같은 예측기의 초안을 썼다.

## Do the proposals help? · 제안 효과

Use the labels as a virtual reference with required matching, before
and after adding alternating ±20 ms displacements to every fifth label.
Score the same baseline ±50 ms pairs including dry decisions. The plan
uses the matched target and bar/fade feasibility. Changed timestamps must
pass the 7 ms guard and reduce absolute distance on **both** clocks before
dynamic programming. Only the private, changed sample map enters this
check. No CSV, approval or file format change. A negative error means early.

라벨 자체를 대응 필수 가상 기준 악기로 두고, 추가로 다섯 음마다 번갈아
±20ms를 준 조건도 평가했다. 무이동을 포함해 기존 ±50ms 대응을 고정했다.
실제 제안에는 대응된 기준과 마디·페이드 가능 조건을 쓴다. 바뀐 시각은
기존·신규 두 시점 모두에서 7ms 보호를 지키고 거리를 줄이는 경우에만
동적 계획법에 진입한다. 바뀐 샘플의 내부 매핑만 전달한다. CSV, 승인,
저장 형식의 변화는 없다. 음수는 빠른 연주다.

| Reference / 기준 | Body MAE ms before→after | Contact MAE ms before→after | Contact signed mean ms before→after | Moves body→contact | New moves improving selected target |
|---|---|---|---|---|---|
| 34 unison | 8.379→7.804 | 8.150→7.554 | +2.222→+1.903 | 2200→2249 | 190/190 |
| 14 unison | 9.222→8.628 | 9.058→8.447 | +2.782→+2.497 | 937→952 | 75/76 |
| 34 displaced | 10.884→10.025 | 10.701→9.813 | +2.221→+1.988 | 2750→2848 | 230/230 |
| 14 displaced | 11.619→10.736 | 11.478→10.575 | +2.795→+2.613 | 1117→1151 | 101/101 |

No movement within 7 ms on either clock against the selected target.
Among new unison suggestions, 152/190 and 58/76 began beyond 12 ms.
The remaining worsening case had an unchanged marker with a changed
groove estimate. Overall raw distance worsened in 8→3 and 7→8 unison
moves. The plan can align up to 85 ms away. 500 and 197 contact moves
were outside the fixed evaluation pairs. Each reduced its distance to
the selected target, but note identity is uncertain there. The labels
cannot show whether a musician actually wanted those moves.

선택한 기준에서 양쪽 모두 7ms 이내 이동이 없었다. 동시 연주 신규 이동의
152/190건과 58/76건은 처음 12ms 바깥이었다. 악화 1건은 변화 없는 마커의
그루브 추정이 달라진 경우다. 모든 동시 연주 이동 중 기준과 거리가 늘어난
건수는 8→3, 7→8건이었다. 최대 85ms 대응이 가능해 500건과 197건은 고정
평가쌍 바깥이었다. 이들 모두 선택한 기준과 거리를 줄였지만 같은 음인지
불확실하다. 실제로 연주자가 원한 이동인지는 주석에서 판단할 수 없다.

Extending the veto to **all** matches reduced errors on 11 movements for
unison in the two Filo groups. But with a deliberate ±18 ms pocket,
321 of 362 changed decisions moved farther from the intended timing
and 41 closer. With the additional every-fifth displacement the counts
were 233/22. Keep the restriction on changed timestamps. These are
counterfactual labels with a known intended offset, not listening tests.

두 Filo 그룹에서 모든 쌍에 거부 조건을 적용하면 동시 연주는 11건 개선됐다.
그러나 의도적으로 ±18ms를 두면 달라진 362건 중 321건이 목표에서 더
멀어지고 41건만 가까워졌다. 다섯 음마다 시차까지 더하면 233/22건이다.
따라서 시각이 바뀐 경우에만 제한한다. 의도한 시차를 알고 만든 가상
기준이며 청취 실험은 아니다.

## Reproduction · 재현

Source SHA-256 prefixes for bass_overlap, events, performance_analysis,
bass_contact, quantize and groove were 1f00c3ed, 42d9f237, 8f8a981c,
f3f91370, 69900ec7 and aee63068. Pre-contact performance_analysis was
608744a2. See [release inputs](bass_release.md) for earlier groups.
FINAL in bass_change.py lists the last 14 WAV stems. Each group needs
its local ZIP suffix file named `tail`. No downloads from these scripts.
Use an ignored directory for reports, which include note timings.

앞의 해시는 검증 소스다. [입력 목록](bass_release.md)을 참고하고 마지막
14곡은 bass_change.py의 FINAL에 해당하는 WAV와 ZIP 끝부분 파일 `tail`을
둔다. 자동 다운로드는 없다. 시점이 들어가는 보고서는 Git 외부에 보관한다.

```sh
export PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1
set -- --idmt "$IDMT_ROOT" --first "$FIRST" --fresh "$FRESH" --confirm "$CONFIRM" \
    --holdout "$HOLDOUT" --retest "$RETEST"
python research/bass_change.py "$@" > "$OUT/stages"
python research/bass_change.py --summarize "$OUT/stages"
python research/bass_change.py --reasons "$@"
set -- "$@" --final "$FINAL"
for v in current innovation quick recover
do
  python research/bass_change.py --variant "$v" "$@" > "$OUT/$v"
done
python research/bass_change.py --compare "$OUT/current" "$OUT/innovation"
python research/bass_change_plans.py --engine "$@" > "$OUT/plans"
python research/bass_change_plans.py --engine --synthetic --yr "$YR" --stops --damped > "$OUT/controls"
python research/bass_change_plans.py --summarize "$OUT/plans" "$OUT/controls"
python research/bass_change_pocket.py "$@" > "$OUT/pocket"
python research/bass_change_pocket.py --summarize "$OUT/pocket"
```

## Independent transcription and pitch changes / 독립 전사·음정 전환 대조

Same recordings, pooled one-to-one onset F1 (%) at ±20/30/50 ms. Count every note start, ignoring pitch.
Compare [Spotify Basic Pitch 0.4.0](https://github.com/spotify/basic-pitch/tree/v0.4.0)
(Apache-2.0, default `predict`), the guitar support adapter alone using the same verified ONNX weights,
and current finger DSP. These solve different tasks. FiloBass CPU seconds were 357/305/163 in one run.
No training, product model installation or default change.

동일 녹음에서 음높이를 제외하고 모든 음 시작을 일대일 대응해 ±20/30/50ms F1(%)을 합산했다.
공식 기본 전사, 같은 ONNX 가중치를 이용한 기타용 보조 검출 단독 실행, 현행 핑거 DSP 순이다.
각 방식의 목적이 다르며 FiloBass CPU 시간은 1회 실측 357/305/163초다. 학습·제품 설치·기본값 변경은 없다.

| Recordings / 녹음 | Notes / 음 | Basic Pitch | Support / 보조 | Bass DSP |
|---|---:|---|---|---|
| FiloBass ×48 | 52,558 | 53.54/60.58/68.51 | 60.33/67.13/70.76 | 80.24/85.34/88.60 |
| IDMT ×17 | 948 | 41.48/50.12/59.40 | 51.14/66.61/77.36 | 64.65/79.02/92.46 |
| URMP double bass / 더블베이스 ×2 | 284 | 45.27/56.80/70.12 | 51.29/63.32/73.93 | 23.14/26.74/33.93 |
| URMP cello / 첼로 ×8 | 1,796 | 45.64/57.02/68.87 | 51.10/63.38/74.93 | 30.10/37.54/44.75 |

[Bochen Li et al., URMP](https://doi.org/10.5061/dryad.ng3r749)
([CC0](https://zenodo.org/api/records/5034983)). Checked size and Git blob or LFS hashes of 11 isolated
WAV/Notes pairs against the [mirror](https://huggingface.co/datasets/Eredis02/URMP/tree/main).
Excluded double bass 39 because all 122 starts match 38 and waveforms differ by at most one 24-bit step.
Bowed strings expose missed transitions. They cannot establish electric bass contact accuracy.

URMP 분리 음원과 주석 11쌍의 크기와 해시를 미러와 대조했다. 더블베이스 39는 38과 122개 시작점이
같고 파형 차이가 24비트 한 단계 이내여서 제외했다. 활로 켠 현악기는 전환 누락을 보여 주지만
전자베이스 접촉 시각의 독립 검증에는 쓸 수 없다.

**Report only / 연구 보고서 전용.** Test a stable pitch change away from existing markers with cycle
residuals, an upper-band attack and sustained energy. Extra samples and net new matches after rematching
at ±5/10/20/30/50 ms are below. These cohorts were already examined. No marker or proposal IDs are issued.

기존 마커와 떨어진 안정적 음정 변화에 주기 잔차·고역 어택·에너지 지속 조건을 적용했다.
이미 분석한 자료에서 후보를 더하고 ±5/10/20/30/50ms로 다시 짝지은 순증이다. 제품 마커·제안 ID는 생성하지 않는다.

| Group / 그룹 | Extra / 추가 | Net matches / 정답 순증 |
|---|---:|---|
| FiloBass 34 | 142 | 67/105/128/131/136 |
| FiloBass 14 | 75 | 34/54/69/69/73 |
| IDMT | 2 | 1/2/2/2/2 |
| Double bass / 더블베이스 | 48 | 14/23/36/45/48 |
| Cello / 첼로 | 98 | 10/31/62/81/94 |

Rejected local pilots. Inserting transitions before contact refinement added 43 edit-eligible FiloBass
markers and 24 unmatched at ±5 ms. A phase-continuity veto removed 32 FiloBass markers with no ±50 ms
loss but lost seven matches among ten removals on 960 additional weak overlapping repeat cases
(seeds 715091–716050, 150–320 ms spacing). Even noneditable rows can affect neighboring proposals.

채택을 보류한 로컬 실험에서 정밀화 전 전환 삽입은 FiloBass 편집 가능 마커를 43개 늘렸지만
±5ms 미대응도 24개 늘렸다. 위상 연속성 필터는 FiloBass에서 ±50ms 정답 손실 없이 32개를 지웠으나
추가 약음 중첩 반복 960건(시드 715091–716050, 간격 150–320ms)에서는 삭제 10개 중 정답 7개를 잃었다.
편집 불가 행도 이웃 제안에 영향을 줄 수 있다.

Reuse the arguments above and a flat URMP directory. Only the first command needs the isolated model
environment (ONNX Runtime 1.32.0 CPU, librosa 0.11.0). Keep outputs local.
위 인자와 URMP 파일을 한 폴더에 모아 사용한다. 첫 명령만 격리된 모델 환경이 필요하며 출력은 로컬에 둔다.

```sh
"$BP_PYTHON" research/bass_change_nn.py "$@" --urmp "$U" --cello "$U" > "$OUT/nn.jsonl"
python research/bass_change_nn.py --report "$OUT/nn.jsonl"
python research/bass_change_transitions.py "$@" --urmp "$U" --cello "$U" > "$OUT/review.jsonl"
```
