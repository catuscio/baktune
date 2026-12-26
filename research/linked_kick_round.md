# Linked kick spill / 근접 마이크의 킥 블리드

Development DSP after `d9c814b`, 2026-12-26. Reuse [ENST files and
scoring](kit_enst.md) in a local noncommercial experiment. No training
on the files. The same examples informed earlier research. This is
exploratory, without a new holdout or listening test.

기존 ENST 자료와 측정법을 이용한 로컬 비영리 개발 실험이다. 학습에
사용하지 않았지만 이전에 분석한 자료다. 새 독립 평가나 청취 시험은 없다.

## Rule / 판정

Only review unique mono kick, snare and hat captures at 44.1 or 48 kHz.
Reuse the existing power arrays, active coupling and independent-energy
protections. Work on weak uneditable kick markers remaining after all
existing screens. Keep pre-model context for the local estimates.
The first [profile](role_blind.md) variant uses the 40–125 Hz band
and the other six bands. Split only with ≥12 kicks, ≥3 markers on
each side and ≥10 dB separation. Protect a low-band rise of ≥10 dB
or colour within 6 dB or above the top-quartile reference median.
That variant alone lost a quiet hit. Reject it.

세 근접 마이크가 각각 하나인 44.1/48 kHz 모노 녹음에서 기존 에너지
배열을 재사용한다. 반복 누음 경로가 확인되고 독립 타격 근거가 없으며
기존 검사에서 남은 편집 불가 킥만 검토한다. 구간 통계는 모델 적용 전
값으로 고정한다. 40~125 Hz와 나머지 여섯 대역을 비교한다. 킥 12개
이상, 양쪽 군집 각 3개 이상, 군집 간격 10 dB 이상이어야 한다. 저역이
10 dB 이상 상승하거나 저역의 상대 강도가 상위 사분위 기준 중앙값보다
6 dB 넘게 낮지 않으면 보호한다. 이 기준만 사용하면 약음 1개를 놓쳐
채택하지 않았다.

**Witness** additionally requires the same snare or hat channel to
lead by >6 dB in low-band power relative to each channel's own 94th
percentile at the kick frame and have a marker within 8 ms with
≥6 dB broadband rise. Keep the event as protected bleed, including
neighbor protection. No motion is proposed by this rule.

**Witness**는 같은 스네어 또는 하이햇 마이크의 근거를 추가로 요구한다.
킥 위치에서 각 채널의 94백분위 대비 저역 레벨이 킥보다 6 dB 넘게 크고,
8 ms 내 해당 채널의 마커에서 전 대역 합산 레벨이 6 dB 이상 상승해야
한다. 해당 이벤트와 인접 타격을 보호하고 블리드로 표시한다.

## Paired replay / 동일 입력 비교

The harness runs frozen and current review on the same pre-review
events and open microphones. Verify every tag and event field against
the independent witness simulation. Reject unexpected changes,
including removals, duplicate identities, editable demotions and
differences in protection. The first arm is simulated only.

같은 원본 이벤트와 마이크를 기준 및 현재 코드에 넣어 마이크 이름과
이벤트 전체 필드를 독립 모의 결과와 비교했다. 삭제, 식별 중복,
편집 가능 타격 변경, 보호 상태 차이를 포함한 예상 밖 변경은 실패다.
첫 번째 후보는 모의 실행만 했다.

| ENST 146 | TP/FP 5 ms | F1 5 ms | TP/FP 20 ms | F1 20 ms | Quiet TP 20 | Simultaneous TP 20 |
|---|---:|---:|---:|---:|---:|---:|
| Kick baseline | 3430/1684 | 73.542 | 4118/996 | 88.293 | 1008 | 2573 |
| Kick profile | 3430/1620 | 74.050 | 4117/933 | 88.882 | 1007 | 2573 |
| Kick witness | 3430/1661 | 73.724 | 4118/973 | 88.512 | 1008 | 2573 |
| All baseline | 8544/11712 | 49.310 | 12756/7500 | 73.619 | 2778 | 6638 |
| All witness | 8544/11689 | 49.343 | 12756/7477 | 73.668 | 2778 | 6638 |

Of 28,773 rows, exactly 23 changed (7, 3, 13 by drummer). Kick
editable TP/FP at 20 ms remained 3374/55. No changes on 9,789
[synthetic](drum_round.md) rows (both seed blocks at both rates,
24 scenes) or the 6,647 rows for drummer 1 with the optional drum
pack (40 successful calls in 47 takes per arm). A missing label
cannot establish actual bleed. No conclusion about other kits.

28,773개 중 세 연주자별 7, 3, 13개만 변경됐다. 20 ms 편집 가능 킥
정검출과 오검출은 3374/55로 같았다. 두 표본율의 합성 24건에서
9,789개, 선택 팩을 켠 첫 연주자의 47개 녹음에서 6,647개 모두 변경
없었다. 선택 팩은 각 버전에서 40회 성공했다. 주석이 없다고 실제
블리드로 단정할 수 없고 다른 드럼 세트로 일반화할 근거는 부족하다.

## Reproduce / 재현

```sh
export PYTHONPATH=scripts
tmp=$(mktemp -d)
git show d9c814b:scripts/core/mic_balance.py > "$tmp/baseline.py"
python -B research/linked_kick_round.py "$ENST" "$tmp/baseline.py"
python -B research/linked_kick_round.py "$ENST" "$tmp/baseline.py" --stress
python -B research/linked_kick_round.py "$ENST" "$tmp/baseline.py" --drummer 1 --packs "$LOCAL_PACKS"
rm "$tmp/baseline.py"
rmdir "$tmp"
```
