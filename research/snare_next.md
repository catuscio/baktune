# Snare transfer / 스네어 전이 검증

Unreleased source vs `e955d16`. Frozen SHA-256 prefixes for flux, envelope,
fusion and spill were `17fee9a4`, `7f700a29`, `7b7b552b` and `26b8888a`.
Micro F1 at ±5 ms, normal markers. FP and FN count extra and missed markers.
The acoustic banks place recorded hits on constructed schedules. Matching
input hashes identify the paired runs. No human performance annotations,
listening scores or product audio are implied.

| Set / 입력 SHA-256 | Clips / 구간 | F1 % | FP / 오탐 | FN / 누락 |
|---|---:|---:|---:|---:|
| Synthetic test / 합성 |972|91.19→92.66|140→79|2,086→1,793|
| Virtuosity 8e1b95d5 |992|73.64→88.37|606→73|351→294|
| DRS + Muldjord d9936fa9 |1,100|84.01→87.52|126→127|1,227→962|
| Naked 0 linked 1176c013 |250|44.69→92.20|1,680→47|236→106|
| Naked 1 linked 68f260a0 |250|69.74→85.40|333→89|291→191|

Virtuosity late false detections fell from 557 to 16, while spill false
detections rose from 28 to 30. DRS + Muldjord recovered 714/1,440 soft
hits, up from 579. For Naked the linked count uses both top mics and
bottom evidence, excluding bottom-only outputs and overhead. Soft matches
rose from 116→238 and 79→170 out of 340 each. **Edit-only F1 fell** from
53.52→50.59% and 51.69→49.70%. That subset deliberately omits protected
ornaments. The synthetic audit also counted 254 removed edit markers and
zero additions. Do not infer more available edits from higher normal F1.
These banks have been inspected repeatedly. They do not establish general
accuracy in live, continuously bleeding tracks.

미출시 소스와 `e955d16`의 일반 마커를 ±5ms에서 비교했다. 표의 녹음 자료는
같은 타격음 배치로 재합성한 쌍이며 입력 해시가 일치했다. 자연 연주 주석이나
청취 점수가 아니다. Virtuosity의 뒤늦은 오탐은 557→16개로 줄었으나 누설
오탐은 28→30개로 늘었다. DRS와 Muldjord의 약음 1,440개 중 579→714개를 찾았다.

Naked는 위쪽 두 마이크와 아래쪽 근거를 통합하고 아래쪽 단독 출력과 오버헤드를
집계에서 제외했다. 각 340개 약음 중 일치 수는 116→238개, 79→170개다.
보호 대상 장식을 제외하는 **편집 가능 마커만의 F1은 53.52→50.59%,
51.69→49.70%로 하락했다.** 합성 시험에서도 편집 마커 254개가 빠지고
추가된 것은 없었다. 일반 검출의 개선이 편집 기회의 증가를 의미하지 않는다.
반복 검토한 자료이므로 연속적인 누설이 있는 실연주로 일반화할 수 없다.

## Original decay sweep / 기존 감쇠 반복 시험

In the [560-hit replay](snare_decay.py), the adaptive detector scored
100%, 99.82% and 99.64% at decay 42, 20 and 14. Each set had zero
unmatched outputs at ±5 ms. At 14 it missed one roll hit and three
flam hits. The previous [Preview 12 comparison](snare_decay.md) missed
29. These synthetic cases were used during development.

개발 중 반복한 합성 스네어 560타에서 감쇠 42·20·14 순으로 ±5ms F1은
100%, 99.82%, 99.64%였다. 모두 오탐은 없었다. 가장 긴 감쇠에서
롤 한 타와 플램 세 타가 빠졌다. Preview 12의 누락은 29타였다.

## Local replay / 로컬 재현

See [Virtuosity](real_snare_next.md) and [DRS + Muldjord](snare_confirm.md)
for credits and input layout. For [Wilkinson Audio Naked Drums, SFZ by
kinwie](https://github.com/sfzinstruments/WilkinsonAudio.NakedDrums)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), place the eight
`CODES` text maps and the 400 FLACs named by [the loader](snare_bank.py)
together. The loader checks the aggregate sample digest. Only the local
test changes timing and levels. 위 자료별 출처와 배치법을 따른다. Naked는
맵 8개와 해당 FLAC 400개를 한 폴더에 모은다. 로더가 표본 해시를 확인하며
시간·강도 변경은 로컬 시험에서만 수행한다.

```sh
d=$(mktemp -d)
git archive e955d16 scripts assets/player | tar -x -C "$d"
PYTHONPATH=scripts python -B research/snare_transfer.py --split test --baseline "$d/scripts"
for src in "$d/scripts" "$PWD/scripts"; do
  PYTHONPATH="$src" python -B research/real_snare_next.py "$VIRTUOSITY"
  PYTHONPATH="$src" python -B research/snare_confirm.py "$KITS"
  for drum in 0 1; do
    PYTHONPATH="$src" python -B research/snare_bank.py "$NAKED" --drum "$drum"
  done
done
```
