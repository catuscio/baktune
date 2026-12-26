# Three-mic hat controls / 세 마이크 하이햇 대조군

2026-12-20 · Source experiment, no new runtime policy /
소스 실험, 제품 정책 변경 없음

[Build D and original sample inputs](kit_external.md) provide a kick,
snare and hat channel without dedicated ride, crash or tom microphones.
The new acoustic samples come from the same
[DRSKit](https://github.com/sfzinstruments/DrumGizmo.DRSKit/tree/b01448990a31f722542f1812e56159a97a6a2a82)
and [MuldjordKit](https://github.com/sfzinstruments/DrumGizmo.MuldjordKit/tree/fc165714974aa843125ce88597f341b31376e1d5)
revisions by Lars Muldjord, Bent Bisballe Nyeng and the DrumGizmo team,
SFZ adaptations by kinwie, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
All audio stays outside Git. No ENST audio or labels are used here.

[기존 D 빌드와 입력](kit_external.md)에서 킥·스네어·하이햇 채널만 사용했다.
라이드·크래시·탐에는 전용 마이크가 없다. 추가 실제 타격은 위와 같은
드럼 세트 버전에서 가져왔다. 음원은 저장소에서 제외했다. 이 실험에는
ENST 음원이나 주석을 사용하지 않았다.

## Replay / 재현

In each kit's Samples directory take the rows below. For each articulation,
sort strikes by numeric file prefix, select unique zero-based indices
`round(i*(n-1)/7)` for i = 0…7 using Python rounding, then take all three
mics listed. Keep the 225 files in one separate directory without renaming.
The script verifies name and content hashes. One Muldjord HihatOpen
strike in all three channels was only six frames long and fails the
minimum 24 ms duration check. This leaves 74 new recorded strikes.

두 세트의 Samples 아래에서 아래 행의 주법별로 파일명 숫자 순서를
정렬하고 위 인덱스의 중복을 제거한 뒤 해당 마이크 세 개씩을 선택한다.
파일 225개를 이름 변경 없이 별도 폴더에 모으면 이름과 내용 해시를
검사한다. Muldjord HihatOpen 한 타격은 세 채널 모두 6프레임이라
최소 길이 24ms 검사에서 빠져 추가 타격은 74개다.

| Kit / 세트 | Articulations / 주법 | Mics / 마이크 |
| --- | --- | --- |
| DRS | Hihat_foot, Hihat_open, Hihat_closed_whisker, Ride_tip, Crash_right_tip, Ride_tip_bell | Kdrum_front, Snare_top, Hihat |
| Muldjord | HihatOpen, RideL, CrashR, RideLBell | KdrumR, Snare_top, Hihat |

```sh
for split in dev test; do
  PYTHONPATH="$D" python research/kit_three.py --drs "$DRS" --mul "$MUL" --more "$EXTRA" --split "$split"
done
```

Sort each instrument by peak and alternate samples between development
and test. Each trial has a kick, snare, tom, ride, bell or crash. Repeat
with and without a hat, lag −4/0/+4 ms, scale 1 or 0.125. Shuffle
trials 580 ms apart, keeping tails, after 12 isolated hat cues. The
counterpart has the same leading strike but potentially different preceding
tails. Vary gains ±4 dB. Compare original recordings, a low-isolation
stress adding 20% of the other channels delayed by 1 ms, and a stress
equalizing peaks at the hat mic before applying trial scales. Added
crossfeed approximates poor isolation, without simulating a particular
physical microphone layout.

악기별 피크를 정렬해 개발·시험 타격을 번갈아 배정했다. 킥·스네어·탐·
라이드·벨·크래시 각각에 하이햇을 −4/0/+4ms, 배율 1 또는 0.125로
넣거나 뺀다. 단독 하이햇 12개 후 580ms 간격으로 순서를 섞어 잔향을
남겼다. 대응되는 두 조건의 주 타격은 같지만 앞선 잔향은 다를 수 있다.
마이크 게인은 ±4dB로 변화시켰다. 원래 녹음, 타 채널을 1ms 늦게
20%씩 섞는 낮은 분리도, 하이햇 마이크에서 피크를 맞춘 뒤 배율을
적용하는 강한 유입 조건을 썼다. 특정 물리적 배치를 재현하지는 않았다.

## Decision / 판정

The spatial guard learns the upper end of the observed high-frequency
hat-to-peer ratios and flags a recurrent weaker path. The bands guard
also checks for a short independent contact in high-frequency bands.
Arrival further requires another mic to lead by approximately 2 ms at
multiple attack levels. Each guard only withdraws edit eligibility.
These offline variants use fixed 44.1 kHz frames.

공간 판정은 마이크 간 하이햇 고역 비율의 상단을 추정해 약한 경로가
반복되는지 본다. 대역 판정은 짧고 독립적인 고역 어택이 있으면 보류한다.
도달 시각 판정은 여러 상승 단계에서 다른 마이크가 약 2ms 앞서는
경우만 남긴다. 모두 44.1kHz 실험으로 편집 가능 여부만 바꾼다.

| Editable marker ±5 ms, present / absent · 연주 / 미연주 각 648회 | Dev / 개발 | Test / 시험 |
| --- | ---: | ---: |
| D | 164 / 43 | 170 / 33 |
| Spatial / 공간 | 137 / 10 | 148 / 12 |
| Bands / 대역 | 156 / 28 | 160 / 25 |
| Arrival / 도달 시각 | 159 / 31 | 164 / 28 |

Input SHA-256 prefixes dev `81fb2cbb562316c1`, test `c6c7cb5d991513a7`.
Normal markers were 486/253 in development and 477/255 on test. All
33 test false editable markers were in the equal-peak stress. D gave
33/0 editable for original, 32/0 for low isolation and 105/33 for
equal peaks. Arrival lost four full-strength and two weak eligible
matches while removing five false ones. It retained all 19 brush and
seven pedal eligible matches. A coincident foreign strike can receive
credit in a present trial. None of the guards passed the requirement to
preserve eligible matches, so they remain research-only.

위는 입력 해시 접두사다. 일반 마커는 개발 486/253건, 시험 477/255건이다.
시험 편집 가능 오검출 33건이 모두 피크를 맞춘 조건에서 발생했다.
원래 녹음 33/0건, 낮은 분리도 32/0건, 피크 일치 105/33건이다. 도달 시각
판정은 브러시 19건과 페달 7건을 유지했으나 오검출 5건을 줄이면서
기본 강도 4건과 약음 2건의 편집 가능 정답도 놓쳤다. 동시 타격의
유입음이 연주 조건에서 정답으로 집계될 수도 있다. 세 후보 모두 편집
가능 정답 보존 조건을 통과하지 못해 연구용으로만 남겼다.
