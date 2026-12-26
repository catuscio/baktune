# Drum proposals on three kits / 세 키트의 드럼 이동 제안

2026-12-20 · Local source audit. A is Preview 12 `e955d16`. B is a frozen
working copy with SHA-256 prefixes flux `17fee9a4`, envelope `7f700a29`,
fusion `7b7b552b`, groove `aee63068` and quantize `69900ec7`. This compares
whole paths through `hits.csv`. No models, approvals, cut rendering or
listening test. The planner only sees the grid. BPM and 0.5 s origin are
supplied. B proposed fewer changes on the untouched performances and also
missed more injected slips. Its all-hit MAE of 1.121 ms on the altered
inputs is close to simply leaving them alone (1.139 ms).

A는 Preview 12, B는 위 해시로 고정한 개발 소스다. BPM과 첫 박 0.5초를
지정하고 외부 기준 악기 없이 검출부터 이동 제안까지 비교했다. 모델·승인·
편집 렌더·청취는 제외했다. B는 원래 연주에 손을 덜 대고 인위적 오차도
더 많이 놓쳤다. 오차 주입 후 전체 타격 MAE는 그대로 둘 때 1.139ms,
B의 제안을 가정하면 1.121ms였다.

## Follow-up on the current source / 개발 빌드 재검증

We replayed the same 30 schedules across three kits on the later source
with fusion `c297b1ff`, spill `8a5c3176`, groove `e92544a1`, quantize
`0dcec928` and analyze `0a1ae022`. All per-kit input hashes matched A.
The [optional model](drum_bleed.md) changed the marker list. The counts
and errors for timing proposals were identical with it on and off.

같은 일정 30개와 키트 세 개로 위 소스를 재검증했다. 키트별 입력 해시는
A와 일치했다. [선택 모델](drum_bleed.md)을 켜면 마커 목록이 달라졌고
이동 제안 개수와 오차는 기본 분석과 같았다.

| Measure / 지표 | e955d16 | Built-in / 기본 | + Drum Bleed |
|---|---:|---:|---:|
| Dry F1 ±20 ms / 원본 | 74.56% | 87.15% | 91.08% |
| Dry moves / 원본 14,808타 이동 | 540 | 7 | 7 |
| Other moves / 주입 외 14,202타 이동 | 476 | 8 | 8 |
| Improved / 주입 606타 개선 | 91 | 23 | 23 |
| Worse / 주입 606타 악화 | 14 | 0 | 0 |
| All-hit MAE on shifted input / 오류 주입 후 전체 MAE | 1.453 ms | 1.120 ms | 1.120 ms |

The unmodified shifted input scores 1.139 ms. The planner's margin over
leaving it alone is small. It misses most injected slips without a guide.
These are simulated proposals with performer timing and reassembled
sounds. See [guide and no-guide results](pocket_next.md) for a separate task.

주입 후 그대로 두면 1.139ms여서 개발 빌드와 차이가 작다. 기준 악기가
없는 조건에서 주입한 오류 대부분을 놓쳤다. 연주 시각에 맞춰 소리를
재조합한 모의 제안이며 [기준 악기 유무 비교](pocket_next.md)와 구분한다.

## Inputs / 입력

Use the same [samples, licenses, credits and TD-11 mapping](kit_articulations.md).
The [probe](kit_pocket.py) checks the previous reserve against the earlier
generator, then takes zero-based positions 22–29 in the same SHA-256 order
within each drummer, keeping 4/4. These 30 schedules from four drummers
are disjoint from that earlier kit study. Other GMD train experiments can
overlap. Each has 20 s of notes plus 0.5 s padding on either side. DRSKit,
MuldjordKit and CrocellKit share these schedules and slips. There are
30 independent schedule IDs, with repeated players and samples. No claim
of 90 independent performances. Real recorded multi-mic samples are mixed
synthetically. The target is the sample's defined onset. Toms and other
cymbals are audible distractors. Pedal, open and closed hats share a target
channel. Muldjord substitutes closed for pedal.

[기존 출처·라이선스·매핑](kit_articulations.md)과 같은 실제 멀티마이크
샘플을 합성했다. 직전 reserve 생성 결과와 대조한 뒤 같은 SHA-256 순서로
드러머별 0부터 센 22~29번째 중 4/4만 남겼다. 드러머 4명, 일정 30개로
앞선 키트 연구와 구분했다. 다른 GMD train 실험과는 겹칠 수 있다.
20초 앞뒤에 0.5초씩 두며 세 키트가 동일 일정과 오류를 공유한다. 탐과
다른 심벌도 들린다. 하이햇은 열림·닫힘·페달을 합치고 Muldjord의 페달은
닫힘 샘플로 대체했다. 정답은 샘플별로 정의한 어택이다.

For each dry take, create a paired copy using the same gain draws and
rendering, including per-render peak normalization and open-hat choking.
Seed Python Random with the schedule ID. For kick, snare or hat at velocity
≥80, at least 95 ms from **any** other hit and 400 ms since the last
selected hit, skip with probability 0.5. Otherwise move the complete hit
on all mics by a random sign and a uniform integer 22–34 ms. No grid
proximity filter. Of 4,936 targets per kit, 202 shifted (18/89/95).
Original timing can itself be imperfect. The operation can accidentally
move a hit closer to the grid. Returning to the recorded timing tests
preservation, not a judgment of musical intent.

원본과 오차 주입본에 같은 채널 게인을 쓰고 각 렌더의 최고점 정규화와
열린 하이햇 잔향 차단을 유지했다. 일정 ID를 시드로 하여 세 대상 악기
중 세기 80 이상, 다른 모든 타격과 95ms 이상, 직전 선택과 400ms 이상
떨어진 타격을 절반 확률로 선택했다. 모든 마이크에서 해당 타격을
±22~34ms 정수만큼 이동했다. 키트당 4,936타 중 킥 18·스네어 89·하이햇
95타다. 그리드와 무관하게 골라 오히려 박에 가까워질 수도 있다.
원 연주 자체에 실수가 있을 수 있어 복원율만으로 음악적 의도를 단정할 수 없다.

## Detection and decisions / 검출과 판정

Pool counts after chronological one-to-one matching within take and role,
independently at each tolerance. F1 in %. Pairs in the last three columns
are TP/FP at ±20 ms for all markers, editable markers and nonzero proposals
respectively. Keep the original assignment when filtering. K/S/H are kick,
snare and hat. Each dry or shifted condition has 14,808 targets.

녹음·악기·허용 오차별로 시간순 일대일 대응 후 합산했다. F1은 백분율이다.
마지막 세 열은 ±20ms의 전체 마커, 편집 가능, 이동 제안의 정탐/오탐이다.
필터링 후 다시 대응하지 않는다. K/S/H는 킥·스네어·하이햇이다.
원본과 주입본 각각 14,808타다.

| Input / 입력 | Path | F1 ±5/20 | All / 전체 | Editable / 가능 | Proposed / 제안 |
|---|---|---|---|---|---|
| Dry | A | 70.97/74.56 | 12975/7020 | 7198/327 | 540/0 |
| Dry | B | 77.43/81.26 | 13218/4508 | 7172/100 | 14/0 |
| Shifted | A | 71.03/74.59 | 12960/6983 | 7217/320 | 581/0 |
| Shifted | B | 77.43/81.23 | 13196/4488 | 7191/92 | 34/0 |
| Shifted K | A | 66.73/68.90 | 3151/2753 | 2624/30 | 165/0 |
| Shifted K | B | 74.55/76.97 | 3151/1794 | 2624/2 | 6/0 |
| Shifted S | A | 67.29/68.10 | 3862/2725 | 2166/196 | 141/0 |
| Shifted S | B | 80.02/80.91 | 4104/1286 | 2147/25 | 10/0 |
| Shifted H | A | 76.75/83.40 | 5947/1505 | 2427/94 | 275/0 |
| Shifted H | B | 77.25/83.92 | 5941/1408 | 2420/65 | 18/0 |

On shifted inputs, 425/431 matches (A/B) have multiple possible markers
or targets within 20 ms. Tightening to 5 ms gives 577/4 and 34/0 proposed
TP/FP. Of the ±20 ms false markers, 4,940/2,997 were classified as ghost,
1,132/883 flam and 560/471 roll. Class counts describe the engine's
decisions. GMD does not supply matching ground truth for these classes.

주입본 ±20ms에서 425/431쌍(A/B)은 후보나 정답이 둘 이상 가능하다.
±5ms로 좁히면 제안 정탐/오탐은 577/4와 34/0이다. ±20ms 오탐 중
고스트 4,940/2,997개, 플램 1,132/883개, 롤 560/471개로 분류했다.
이는 엔진의 판정 횟수이며 해당 주법의 정답 주석은 없다.

## Preservation / 보존

For each ±20 ms matched target add its proposed delay to its known
injection, counting missing proposals and misses as zero delay. Average
absolute residual over the stated labels, without adding the detector's
timestamp error. This estimates a local shift. A linked edit could affect
other hits. The audit does not simulate joint cut feasibility. Unmatched
proposals are counted separately above. The three kits repeat 202 shifts
each. Found/editable/moved counts refer only to these shifts. MAE is ms.

±20ms 대응 타격의 주입 오차에 제안 이동량을 더한다. 미검출·무제안은
이동 0이며 마커 시각 오차를 더하지 않는다. 잔여 절대오차를 해당 전체
타격 수로 나눈다. 실제 링크 편집의 다른 타격 영향이나 동시 접합
가능성은 모사하지 않았다. 미대응 제안은 위에 별도 집계했다. 발견·가능·
이동은 키트당 202개 주입 타격에 한한다. MAE 단위는 ms다.

| Kit | Path | Found/editable/moved | Better/worse | Other moves / 미주입 이동 | Shift MAE | All MAE |
|---|---|---|---|---|---|---|
| DRS | A | 202/136/3 | 3/0 | 4 | 27.534 | 1.143 |
| DRS | B | 202/136/7 | 7/0 | 1 | 27.100 | 1.113 |
| Mul | A | 201/201/78 | 69/9 | 349 | 22.971 | 1.828 |
| Mul | B | 201/200/12 | 12/0 | 7 | 26.603 | 1.118 |
| Cro | A | 202/183/24 | 19/5 | 123 | 26.921 | 1.387 |
| Cro | B | 202/183/5 | 5/0 | 2 | 27.344 | 1.132 |
| All | A | 605/520/105 | 91/14 | 476 | 25.809 | 1.453 |
| All | B | 605/519/24 | 24/0 | 10 | 27.016 | 1.121 |

Among 606 injections, move coverage drops from 17.33% to 3.96% and
improvement coverage from 15.02% to 3.96%. Starting MAE there is 27.826 ms.
Among the other 14,202 hits, MAE falls from 0.414 to 0.016 ms. Dry MAE
falls from 0.466 to 0.022 ms, though DRS dry moves rise from 1 to 3.

606개 주입 타격의 제안율은 17.33→3.96%, 개선율은 15.02→3.96%다.
주입 직후 MAE는 27.826ms다. 나머지 14,202타의 MAE는 0.414→0.016ms,
별도 원본 조건은 0.466→0.022ms다. DRS 원본의 이동 제안은 1→3개로 늘었다.

## Rejected grid trial / 그리드 실험 기각

An isolated copy tightened short-phrase checks and relaxed the jitter
veto for large deviations opposite to local drift at frequently repeated
positions. It recovered 26/606 injections instead of 24/606. On the
[synthetic test](beat_pocket.py), independent-error unwanted moves fell
from 24 to 17 but misses rose from 90 to 96 of 640. Outward-error misses
rose from 0 to 6 of 640, all in two-bar phrases. We kept B unchanged.

별도 사본에서 짧은 구절의 보류 조건을 강화하고, 자주 반복된 위치에서
주변 흐름과 반대로 크게 벗어난 타격의 보류 조건은 완화했다. 주입 타격
606개 중 개선은 24→26개였다. 합성 독립 오차 시험에서 불필요한 이동은
24→17개였지만 누락은 640개 중 90→96개로 늘었다. 바깥 방향의 오차
640개에서도 누락 0→6개로 모두 두 마디 구절에서 발생해 채택하지 않았다.

## Replay / 재실행

Use Python 3.12 with mido, NumPy, SciPy and soundfile. Set `A` and `B` to
the roots containing each snapshot's scripts and assets/player, `MIDI`
to the Groove MIDI ZIP, `DRS`, `MUL`, `CRO` and `MORE` to the sample
directories described above, and `OUT` to a fresh absolute directory.
Use the same research folder for both runs. The paired SHA-256 prefixes
(DRS, Mul, Cro) are `c585f7e1`, `4516e8fc`, `1c1bbdfa`.

Python 3.12에서 위 모듈을 준비한다. A·B는 각 scripts와 assets/player가
있는 루트, MIDI는 GMD 압축 파일, DRS·MUL·CRO·MORE는 표본 폴더,
OUT은 새 절대 경로다. 양쪽 모두 같은 research 폴더를 사용한다.

```sh
set -eu
mkdir -p "$OUT/home"
export HOME="$OUT/home"
for version in A B; do
    root=$A
    if [ "$version" = B ]; then root=$B; fi
    export PYTHONPATH="$root/scripts:$PWD/research"
    for kit in drs mul cro; do
        case "$kit" in drs) dir=$DRS;; mul) dir=$MUL;; cro) dir=$CRO;; esac
        python research/kit_pocket.py --kit "$kit" --samples "$dir" --more "$MORE" \
          --midi "$MIDI" > "$OUT/$version-$kit.json"
    done
    set --
    if [ "$version" = B ]; then set -- --against "$OUT/A.json"; fi
    python research/kit_pocket.py --pool "$OUT/$version-drs.json" \
      "$OUT/$version-mul.json" "$OUT/$version-cro.json" "$@" > "$OUT/$version.json"
done
```
