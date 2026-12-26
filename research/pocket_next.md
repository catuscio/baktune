# Beat-aware timing proposals / 마디 안의 박과 이동 제안

Source comparison on 2026-12-20, Preview 12 `e955d16` → previous snapshot →
final candidate. Both snapshots use `core/quantize.py` 0dcec928. SHA-256 prefixes
for `core/groove.py` are a934020b → e92544a1. All use
`research/pocket_transfer.py` (998297bc). Only the grid column separates
the two snapshots. Partner results are identical.
그리드 열은 Preview 12 → 이전 개발본 → 최종 후보 순이다. 가상 기준을 쓴
두 개발본의 결과는 같아 한 번만 표시했다.
These scores evaluate proposed shifts. Only the musician can approve a take.
개발 소스 비교이며 위 순서대로 해시를 고정했다. 점수는 이동 제안을 평가한다.
테이크 승인은 연주자에게만 있다.

## Repeats / 반복 연주

Four 4/4 bars at 120 BPM, 16 quarter notes, with or without a grid-aligned
reference. For repeating offsets in ms (+12 throughout, 0/+20 alternating,
+15/−15 alternating), nonzero moves changed from **0/8/16 to 0/0/0**.
Adding +30 ms to hit nine now moves only that hit by −18 ms in every case.
Use the original `by_beat=False` and candidate `by_beat=True` lines of
[pocket_audit](pocket_audit.py). The original's True lines simulate a new key.
Withholding beat from the candidate still gives 0/8/8. One-to-one matching
alone cannot identify a repeating lag. Both versions of [timing_comparison](timing_comparison.py)
show 168 reference reuses for the DTW example and zero for ordered matching.
Both retain 0.967 ms MAE on the earlier 1,224-hit subdivision control.

120 BPM 4/4 네 마디의 정박 16개에서 기준 악기 유무와 무관하게 +12 고정,
0/+20 교대, +15/−15ms 교대의 이동 수는 **0/8/16 → 0/0/0**이었다.
아홉째 음만 30ms 늦추면 세 경우 모두 그 음만 18ms 앞당긴다. 원본은
`by_beat=False`, 후보는 True로 읽는다. 원본 True는 키를 바꾼 모의실험이다.
후보에서도 박 정보가 없으면 0/8/8이다. 양쪽 모두 DTW 예제의 기준 재사용
168건을 순서 보존 일대일 매칭으로 0건까지 줄였고 세부 박 대조군 1,224타의
MAE는 0.967ms였다. 일대일 매칭만으로 반복 지연을 구분할 수는 없다.

[beat_pocket](beat_pocket.py), test seed 957218. Each direction has 15,808
observations including both reference conditions and 640 injected slips.
Independent signs allow near-unisons. Outward signs reinforce the beat bias.
합성 시험은 2·3·4·7·10마디, 마디당 3·4·5·7박에서 기준 유무를 합쳤다.
방향별 15,808타 중 640타에 오류를 넣었다. 독립 방향은 기준과 겹칠 수 있고
바깥 방향은 기존 편차를 키운다.

| Direction / 방향 | Other moves / 부수 이동 | Missed / 누락 | Worse / 악화 | MAE ms |
|---|---:|---:|---:|---:|
| Independent / 독립 | 8,210 → 24 | 98 → 90 | 2 → 0 | 6.5486 → 0.5041 |
| Outward / 바깥 | 8,143 → 0 | 2 → 0 | 0 → 0 | 6.2876 → 0.3604 |

## Human MIDI with injected slips / 실연 MIDI 오류 주입

[pocket_transfer](pocket_transfer.py) checks the [GMD v1.0.0 MIDI-only archive](groove_transfer.md).
Use 4/4 beats, kick and snare, first 45 s or less (A), then a full 45 s
from the first bar starting at or after 45 s when available (B). B reuses performers
and songs. Inject signed 22–34 ms on roughly 10% of isolated, unique sixteenth
slots (both gaps ≥110 ms, velocity >45). Recompute slots after injection.
The synthetic partner adds ±3 ms jitter to MIDI, then the target follows it
with +15/−9/+12/−17 ms by beat and ±2 ms jitter before injection.

4/4 비트의 킥·스네어에서 첫 최대 45초(A)와 45초 이후 첫 마디 시작부터
온전한 45초를 확보한 구간(B)을 썼다. B는 같은 연주자·곡을 재사용한다.
양옆 간격 110ms 이상, 벨로시티 45 초과, 16분음표 칸의 단독 타격 중 약
10%를 22~34ms 앞당기거나 늦춘 뒤 박을 다시 산출했다. 가상 기준은 MIDI에
±3ms를 더하고, 대상은 기준에 박별 +15/−9/+12/−17ms와 ±2ms를 더한 뒤 오류를 넣었다.

Each result is **other moves / improved slips / worse slips / all-hit MAE (µs)**.
Count moves over 3 ms for collateral and improvement. Worsening and MAE include
every shift. The target is the pre-injection performance, which can itself
contain mistakes. No flagged or ineligible hit moved.
각 결과는 **부수 이동 / 주입 오류 개선 / 악화 / 전체 MAE(µs)** 순이다.
부수 이동과 개선은 3ms 초과 이동만, 악화와 MAE는 모든 이동을 센다.
복원 목표인 주입 전 연주에도 오류가 있을 수 있다. 보호·편집 불가 타격의 이동은 없었다.

| Split / 구간 | Takes / 연주 | Hits / 주입 포함 전체 | Slips / 주입 | Dry µs | Grid / 그리드 | Partner / 가상 기준 |
|---|---:|---:|---:|---:|---|---|
| Train A | 368 | 49,858 | 2,007 | 1127 | 11591/1276/157/4090 → 150/222/2/1090 → 114/234/2/1069 | 6150/1527/2/1963 → 469/1441/0/670 |
| Validation A | 46 | 7,469 | 294 | 1109 | 1767/164/37/4253 → 23/28/0/1099 → 14/33/0/1059 | 951/214/1/2029 → 47/213/0/627 |
| Test A | 77 | 10,174 | 446 | 1228 | 2486/304/33/4196 → 43/64/0/1180 → 33/70/0/1151 | 1012/365/0/1700 → 38/349/0/602 |
| Train B | 160 | 34,468 | 1,259 | 1016 | 7143/800/86/3498 → 103/156/0/982 → 80/159/0/967 | 3776/958/1/1760 → 87/923/0/528 |
| Validation B | 23 | 5,244 | 187 | 1002 | 1121/113/10/3576 → 13/24/0/951 → 8/28/0/910 | 599/139/0/1795 → 12/130/0/537 |
| Test B | 16 | 3,792 | 115 | 861 | 706/73/7/3189 → 6/13/0/822 → 7/12/0/839 | 338/84/0/1468 → 11/78/0/489 |

The paired runs matched all six input SHA-256 digests. In table order
the prefixes are `ffab80d312`, `3a787752a3`, `36f4efd4f9`, `e70d1dace9`,
`9400011890` and `d59cd39686`. These are regression checks. Earlier
development used these splits, and B is another passage of the same take.

The grid guard checks each voice separately within four and eight observations
on each side, then allows a mixed four-neighbour window to veto. Nearby
excursions in the same direction can indicate shared drift. A new exception
to the jitter threshold requires an isolated excursion both before and after
subtracting the learned offset, with neighbours on both sides and at least
four distinct other bars at the same source, section, beat and subdivision.
Repeated or missing local bar numbers block the exception. A synthetic
25-bar snare with a +24 ms excursion exposed a problem after initial
evaluation. Adding a steady offbeat hat changed a hold into a −14.4 ms
proposal in the previous snapshot. The safety fix holds in both cases.
We reran all splits after this fix without tuning on test scores.

Test A collateral moves fell **2,486 → 43 → 33**, worse slips 33 → 0 → 0,
and recoveries **304 → 64 → 70 of 446**. The final MAE advantage over dry
is only 77 µs per hit. **Test B regressed** against the previous snapshot
with one extra collateral move, one fewer recovery and MAE up 17 µs.
Across all six windows (111,005 hits, 4,308 slips), the two snapshots
gave 338 → 256 collateral moves, 507 → 536 recoveries and two worse slips
each. On Train A, two early injections still landed 49.9 and
13.2 ms behind the grid. Moving them earlier grew their signed errors
from −26 and −30 ms to **−61 and −59.75 ms**.

With a stable guide, a second pass can increase a previously selected
move only in its original direction, subject to reference fit and the
estimated join-risk ceiling. On Test A the candidate improves 349 of
446 slips, down from 365, while collateral moves fall from 1,012 to 38.
MAE falls from 1,700 to 602 µs. On Test B it improves 78 of 115 slips,
down from 84, with 11 collateral moves. The synthetic reference follows
the original performance closely. These results do not establish accuracy
for a separately recorded band. MIDI evaluation bypasses acoustic onset
detection, bass contact refinement, rendering and listening.

입력 해시는 여섯 구간 모두 기준과 후보가 같았다. 개발 중 이미 사용한
자료에 대한 회귀 검사다. 각 악기 앞뒤 4개와 8개를 따로 확인한 뒤
다른 악기가 섞인 구간에서도 거부할 수 있다. 같은 방향으로 함께 움직이면
보류한다. 변동 폭 기준을 완화하려면 양옆과 비교해 그루브 차감 전후 모두
튀고 같은 악기·구간·박·세부 박에서 다른 네 마디 이상의 근거가 필요하다.
근처 마디 번호가 중복되거나 없으면 완화하지 않는다. 초기 평가 뒤 발견한
25마디 반례에서 하이햇 추가로 +24ms 스네어가 보류에서 −14.4ms 이동으로
바뀌던 문제를 고쳤다. 시험 점수에 맞춰 조정하지 않고 전 구간을 재검사했다.

그리드 시험 A의 부수 이동은 2,486→43→33건, 악화는 33→0→0건,
개선은 446건 중 304→64→70건이다. 무보정 대비 MAE 이득은 77µs다.
**시험 B는 이전 개발본 대비 부수 이동 1건 증가, 개선 1건 감소, MAE 17µs 증가**다.
여섯 구간 전체 111,005타, 주입 4,308건에서 두 개발본의 부수 이동은
338→256건, 개선은 507→536건, 악화는 각각 2건이었다. 훈련 A에서는
앞당긴 두 음이 여전히 그리드보다 늦어 −26/−30ms가 −61/−59.75ms로
악화됐다. 안정적인 가상 기준에서는 기존 이동만 같은 방향으로 더 조정할
수 있다. 시험 A의 개선은 365→349건, 부수 이동은 1,012→38건,
MAE는 1,700→602µs였다. 시험 B 개선도 84→78건으로 줄었다.
별도 녹음한 밴드나 음향 검출, 베이스 접촉 정밀화, 렌더링·청취를
검증한 결과로 해석할 수 없다.

## Reproduction / 재현

Use the project's Python dependencies plus mido 1.3.3 and set MIDI_ZIP to the
official archive. Compare matching input hashes for both versions.
프로젝트 의존성과 mido 1.3.3을 준비하고 MIDI_ZIP에 공식 압축 파일을 지정한다.
두 버전의 입력 해시가 같은지 확인한다. 중간 열은 이전 소스 사본이 필요하다.
The commands compare the endpoints. Include the archived previous scripts
directory in the source loop to reproduce the middle column if available.

```sh
d=$(mktemp -d)
git archive e955d16 scripts assets/player | tar -x -C "$d"
export HOME="$d" PYTHONDONTWRITEBYTECODE=1
for source in "$d/scripts" "$PWD/scripts"; do
  export PYTHONPATH="$source:$PWD/research"
  python research/pocket_audit.py --midi "$MIDI_ZIP"
  python research/timing_comparison.py
  for split in dev test; do
    for direction in independent outward; do
      python research/beat_pocket.py --split "$split" --direction "$direction"
    done
  done
  for split in train validation test; do
    python research/pocket_transfer.py "$MIDI_ZIP" --split "$split"
    python research/pocket_transfer.py "$MIDI_ZIP" --split "$split" --later
  done
done
python -m unittest scripts.test_groove_neighbors scripts.test_beat_pocket scripts.test_timing_plan scripts.test_bass_contact scripts.test_performance_analysis scripts.test_plan_safety
python research/plan_audit.py
```
