# Delayed spill / 지연 블리드

Local research, 2026-12-26. Freeze the DSP at `c8f7e17`. Reduce ±20 ms
false positives on [ENST](kit_enst.md) without losing true, quiet or
simultaneous matches, ±5 ms matches, editable markers or synthetic
controls. Reuse detections and apply only extra vetoes after mic review.
These 146 takes were previously used in development. All three input
digests matched. Proximity to a different drum cannot prove leakage.

기준 DSP를 고정하고 ENST 146개 녹음에서 ±20 ms 오검출 감소를 목표로
삼았다. 정검출, 약음, 동시 타격, ±5 ms 정검출, 편집 대상과 합성 대조
결과를 보호했다. 이전에 개발에 쓴 자료로 세 입력 해시를 확인했다.
다른 악기와 시간이 가깝다는 사실만으로 블리드를 확정할 수 없다.

A compares weak, uneditable snare and hat markers to a strong peer
within 8 ms. Require at least five solo examples with a stable level
ratio. Protect same-role pairs within 55 ms. After A failed, freeze B
on the same data with a 1–8 ms donor lead and no transfer band more
than 3 dB above its solo median. B is exploratory.

A는 약하고 편집할 수 없는 스네어와 하이햇 후보를 8 ms 이내의 강한
다른 악기와 비교한다. 단독 타격 5개 이상에서 안정적인 레벨 비율을
요구하고 동종 55 ms 이내 연타를 보호한다. A 실패 후 같은 자료로
탐색한 B는 다른 악기가 1~8 ms 먼저 나고 7개 대역 모두 전달 비율이
단독 중앙값보다 3 dB 넘게 높지 않아야 한다.

| ENST | TP 20 | FP 20 | Quiet TP 20 | Simultaneous TP 20 | TP 5 | FP 5 |
|---|---:|---:|---:|---:|---:|---:|
| DSP | 12756 | 7500 | 2778 | 6638 | 8544 | 11712 |
| DSP + A | 12743 | 7378 | 2772 | 6629 | 8539 | 11582 |
| DSP + B | 12754 | 7472 | 2778 | 6636 | 8542 | 11684 |
| DSP, drummer 1 only | 2753 | 2179 | 622 | 1165 | 1612 | 3320 |
| Pack, drummer 1 only | 2723 | 1822 | 606 | 1144 | 1596 | 2949 |
| Pack + A, drummer 1 | 2723 | 1819 | 606 | 1144 | 1596 | 2946 |
| Pack + B, drummer 1 | 2723 | 1822 | 606 | 1144 | 1596 | 2949 |

**Reject both.** B lost two simultaneous hits on drummer 3. The optional
pack ran on 40 of 47 drummer 1 takes with no fallback and traded 30
matches for 357 fewer false positives. Preserve existing settings.

**두 방법 모두 보류했다.** B에서 세 번째 연주자의 동시 타격 두 개가
누락됐다. 첫 번째 연주자 47개 녹음 중 40개에서 선택 팩이 실행됐고
실패는 없었다. 오검출 357개와 정검출 30개가 줄었다. 기본 설정은 유지한다.

Synthetic soft [kit](kit_transfer.py), three close channels at 44.1 kHz.
Each row uses six seeds, 912 labels. Cells are TP / FP at ±5 ms.
Each pack run made six successful calls. The second seed block was
reserved for B. Additional feature controls cover an isolated spill,
five rapid gaps and independent treble. No listening or user edits.

합성 약음 시험은 44.1 kHz 근접 마이크 세 개로 진행했다. 각 행은
시드 6개, 정답 912개이며 ±5 ms 정검출 / 오검출 순서다. 선택 팩 호출은
각 행에서 모두 6회 성공했다. 두 번째 시드 묶음은 B 평가에 추가했다.
별도 특징값 대조로 단독 블리드, 연타 간격 5종, 독립 고역을 확인했다.
실청과 사용자 편집은 하지 않았다.

| Seed / 시작 시드 | Base | + A | + B |
|---|---:|---:|---:|
| 903051 DSP | 836 / 318 | 833 / 318 | 836 / 318 |
| 913051 DSP | 837 / 444 | 835 / 435 | 837 / 442 |
| 903051 Pack | 804 / 300 | 804 / 300 | 804 / 300 |
| 913051 Pack | 780 / 390 | 779 / 383 | 780 / 388 |

## Reproduce / 재현

```sh
export PYTHONPATH=scripts
python research/drum_round.py "$ENST"
python research/drum_round.py "$ENST" --drummer 1 --packs "$LOCAL_PACKS"
for seed in 903051 913051; do
  python research/drum_round.py "$ENST" --stress --seed "$seed"
  python research/drum_round.py "$ENST" --stress --seed "$seed" --packs "$LOCAL_PACKS"
done
```
