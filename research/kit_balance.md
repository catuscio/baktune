# Close-mic bleed across five kits / 다섯 키트의 근접 마이크 블리드

2026-12-20 · Development experiment against Preview 12 `e955d16`.
The frozen J run used SHA-256 prefixes `a7c33897` (mic_balance), `2d2d219e`
(flux), `2eb00176` (fusion), `c6251ecd` (quantize), `a934020b` (groove) and
`eaed3029` (drum_bleed). Later work on planning and speed is separate.
This page counts visible markers before editing. No approvals or listening tests.

Replaying all 50 kit and mode combinations on the [later source](kit_pocket.md)
with fusion `c297b1ff` and spill `8a5c3176` preserved input hashes and every
reported detection count. The ENST ±5, ±20 and ±50 ms scores also matched.
The later timing planner changes proposal counts separately.

개발 중인 J 시점의 검사다. 표의 기준은 Preview 12이며 대조군과 후보의 입력
해시를 확인했다. 이후 계획·속도 변경은 별도 검증했다. 편집 전 마커를 셌다.
연주자의 승인이나 청취 결과는 포함하지 않았다.
후속 소스에서 50개 조건을 재실행해 입력과 검출 집계가 같음을 확인했다.
ENST 세 허용 오차의 결과도 같았다. [이동 제안](kit_pocket.md) 수는 달라졌다.

## Inputs and replay / 입력과 재현

Use [GMD v1 MIDI](groove_transfer.md), the [DRS and Muldjord selections](kit_external.md),
[extra cymbals](kit_three.md) and [CrocellKit](kit_articulations.md).
Two additional banks are listed below. Keep the original archives and recordings out
of Git. The member selection used archive directories and CRC32-checked range
reads. The WAV subsets are hashed in [kit_balance.py](kit_balance.py).
Whole archive checksums were not tested.

GMD 및 기존 세 키트는 링크의 구성과 같다. 추가 두 키트의 WAV는 전체 압축
파일에서 아래 조건으로 고른다. 이번에는 원격에서 필요한 멤버만 읽어 CRC32와
부분집합 해시를 확인했다. 전체 ZIP의 해시는 확인하지 않았다. 자료는 로컬에만 둔다.

| Kit / 키트 | Selected material / 선택한 표본 | Recording channels / 녹음 채널 |
|---|---|---|
| [The Aasimonster 2.1](https://www.drumgizmo.org/wiki/doku.php?id=kits:the_aasimonster) · DrumGizmo, DIE, Chaot4 · [archive](https://drumgizmo.org/kits/Aasimonster/aasimonster2_1.zip) | 45 WAV, 44.1 kHz | 16 channels, K/S/H 6/11/4 |
| [ShittyKit 1.2](https://www.drumgizmo.org/wiki/doku.php?id=kits:shittykit) · Great Masta Doktor Sardonicus · [archive](https://drumgizmo.org/kits/ShittyKit/ShittyKit1_2.zip) | 42 WAV, 44.1 kHz | 8 channels, K/S 1/2, no hat mic |

For each stem in `BANKS`, sort Aasimonster's `N-stem.wav` by integer N and
ShittyKit's `stem-N.wav` in archive path order (lexicographic). Take
`m = min(n, 5)` entries from the sorted list of length n at zero-based
`round(i * (n-1) / max(1, m-1))`, i = 0…m−1, Python rounding. Flatten
the selected files by basename into one directory per kit. The table uses
one-based WAV file channels. For ShittyKit, an overhead anchors cymbals in the
generator. Only the two close mics reach the engine. This kit is evaluation only.

키트별로 코드의 각 주법에서 위 인덱스에 해당하는 파일을 골라 이름을
바꾸지 않고 한 폴더에 모은다. 첫 키트는 숫자순, 둘째는 경로 문자열순이다.
표는 WAV 첫 채널을 1로 센다. ShittyKit은 합성 시 심벌 위치를 정할 때만
오버헤드를 쓰고 분석에는 킥·스네어만 전달한다. 학습에 쓰지 않았다.

```sh
# Python 3.12 with project dependencies, mido and soundfile in an isolated environment.
# K = drs, mul, cro, aasi, shkit. EXTRA is needed for drs and mul only.
HOME="$EMPTY_HOME" PYTHONPATH="$BASE/scripts" python research/kit_balance.py \
  --samples "$BANK" --kit "$K" --more "$EXTRA" --midi "$GMD" --split challenge > base.json
HOME="$EMPTY_HOME" PYTHONPATH=scripts python research/kit_balance.py \
  --samples "$BANK" --kit "$K" --more "$EXTRA" --midi "$GMD" --split challenge \
  --against base.json > built-in.json
```

Repeat with the [isolated drum-pack home](drum_bleed.md), and separately
with `--split later`, `--split fills`, or `--isolated` on both sides.
Each condition uses the same official GMD test partition in 4/4.
The first 20 seconds of 70 beats and the next 20 seconds of 43 longer beats
overlap in song identity. The 52 fills are short and often padded with tail
and silence inside a fixed 21 s render. Each schedule is rendered with five
kits. Four acoustic banks also occur in training. These are transfer checks
across MIDI schedules, with repeated evaluations during development.
Use chronological one-to-one matching per voice. Pool TP/FP/FN before F1.

선택 팩은 분리된 홈에서만 켠다. GMD 공식 시험 분할의 4/4 리듬 첫 20초 70개,
그중 긴 곡의 다음 20초 43개, 필인 52개를 각각 다섯 키트로 합성했다.
짧은 필인은 21초 고정 길이의 나머지에 잔향과 무음이 많다. 첫 두 행은
곡이 겹친다. 네 키트의 음색은 학습에 쓰였으며 개발 과정에서 여러 시점을
측정했다. 악기별 시간순 일대일 대응 후 개수를 합쳐 F1을 구했다.

## Marker F1 / 마커 F1

Each cell is **±5 / ±20 / ±50 ms** in percent. The isolated controls retain
direct signals, timings and note velocities and remove other-mic contributions.
각 칸은 **±5 / ±20 / ±50ms** 백분율이다. 분리 대조군은 다른 마이크로
새는 소리만 빼고 본래 타격과 시각·세기를 유지한다.

| Input / 입력 | Labels / 정답 | e955d16 | Built-in / 기본 | + Drum Bleed 1 |
|---|---:|---:|---:|---:|
| First / 처음 | 44,706 | 71.42 / 74.35 / 74.61 | 84.54 / 87.95 / 88.18 | 87.51 / 91.10 / 91.30 |
| Later / 후속 | 27,749 | 69.83 / 72.85 / 73.14 | 83.28 / 86.85 / 87.09 | 86.44 / 90.21 / 90.44 |
| Fills / 필인 | 3,580 | 40.34 / 41.88 / 41.97 | 52.18 / 54.12 / 54.22 | 54.05 / 56.06 / 56.15 |
| Isolated first / 처음 분리 | 44,706 | 93.83 / 95.56 / 95.60 | 94.44 / 96.16 / 96.19 | 94.44 / 96.16 / 96.19 |
| Isolated later / 후속 분리 | 27,749 | 93.88 / 95.61 / 95.62 | 94.45 / 96.20 / 96.21 | 94.45 / 96.20 / 96.21 |

At ±20 ms in the first window, TP/FP were 41,495/25,413 → 41,910/8,686
→ 41,886/5,369. With the optional model, 3,317 fewer unmatched markers
cost 24 matches. Editable TP/FP stayed at 26,185/479 between the two J modes.
On the two-mic kit, the neural pass is skipped and the two J scores agree.
The fills remain difficult, especially in the presence of untracked voices.

첫 구간 ±20ms에서 정검출/오검출은 41,495/25,413 → 41,910/8,686 →
41,886/5,369였다. 팩을 켜면 일치한 타격 24개와 오검출 3,317개가 함께
줄었다. 편집 가능 정검출/오검출은 두 J 모드 모두 26,185/479였다.
두 마이크 키트에서는 모델을 호출하지 않았다. 특히 분석 대상 밖의 악기가
함께 나는 짧은 필인의 오검출이 많다.

## Recorded performances / 실연

The [ENST protocol and terms](kit_enst.md) cover 146 close-mic triplets,
14,398 labels. Independent noncommercial evaluation only, no fitting,
threshold choice or redistribution. Earlier variants used this audit too.
A quiet tap may be missing from the published annotation. Scores use exactly
the same `kit_enst.py` matching for all three systems.

[ENST 평가 절차와 이용 조건](kit_enst.md)에 따른 실제 연주 146구간,
정답 14,398건이다. 비영리 검증에만 썼고 학습·임계값 선택·재배포에서
제외했다. 이전 버전에서도 확인한 자료다. 작은 소리가 주석에 빠질 수 있다.

| Build / 빌드 | F1 ±5 / ±20 / ±50 ms (%) | TP / FP / FN ±20 ms | Editable TP / FP |
|---|---:|---:|---:|
| e955d16 | 44.59 / 66.48 / 67.80 | 12,756 / 11,223 / 1,642 | 7,546 / 920 |
| J built-in / 기본 | 49.31 / 73.62 / 75.12 | 12,756 / 7,500 / 1,642 | 7,530 / 869 |
| J + Drum Bleed 1 | 52.86 / 78.43 / 80.01 | 12,463 / 4,919 / 1,935 | 7,530 / 869 |

Enabling the model cost 293 matched markers, including 94 in the quiet
subset and 157 in the simultaneous subset. These subsets can overlap.
The resulting 2,581 fewer unmatched markers do not establish editing or
listening quality. See [proposal checks](kit_pocket.md) for the separate task.

팩을 켜면 오검출 2,581개와 정검출 293개가 줄었다. 약한 타격의 정검출이
94개, 동시 타격의 정검출이 157개 감소했다. 두 범주는 겹칠 수 있다.
[이동 제안](kit_pocket.md)과 실제 청취는 별도 문제로 남는다.
