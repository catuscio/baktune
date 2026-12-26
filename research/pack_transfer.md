# Third-source bass pack check / 베이스 팩 외부 검증

Source `d9c814b`, 2026-12-26. Run the frozen [optional pitch
experiment](bass_pack_round.md) unchanged on [Fashionbass](bass_attack.md)
RR2+3. These are 600 scheduled phrases from recorded samples. This test
was held back for this specific rule. Earlier DSP research used the same
samples. It is neither fresh field audio nor a blind listening test.
No fitting, pack installation, changes to product defaults or audio edits.

기존 선택 팩 실험을 변경 없이 Fashionbass RR2+3에서 평가했다. 녹음 샘플을
배치한 600구절이다. 이번 규칙 검증을 위해 남겨 둔 자료지만 앞선 DSP 연구에
사용한 적이 있다. 새 현장 녹음이나 블라인드 청취 시험은 아니다. 추가 학습,
팩 설치, 제품 기본값 변경 및 오디오 편집은 없었다.

## Markers / 시작 위치

The gate required increased ±5 ms F1 and no decrease at ±20 ms. At 100 BPM
with the finger preset, 1,112 of 7,184 markers shifted against 7,200
scheduled notes. There were 48 improved, 12 worse and 540 tied phrases
at ±5 ms. At ±20 ms, both matched 6,462 notes. Aggregate gain mostly
came from ringing overlaps. Clatter lost two matches.

100 BPM 핑거 설정에서 예약한 음 7,200개에 대해 마커 7,184개 중 1,112개를
옮겼다. ±5 ms F1 상승 및 ±20 ms F1 유지 기준을 통과했다. ±5 ms에서 48구절
개선, 12구절 하락, 540구절 동률이었다. ±20 ms에서는 모두 6,462개를 맞췄다.
주로 음이 겹치는 조건에서 개선됐고 잡음 조건에서는 정검출 두 개를 잃었다.

| Group / 구분 | DSP ±5 ms | Candidate / 실험 ±5 ms |
|---|---:|---:|
| RR2 | 73.124% | 73.703% |
| RR3 | 73.851% | 74.467% |
| Ring / 겹침 | 52.945% | 55.232% |
| Stop / 뮤트 | 77.559% | 77.836% |
| Rest / 쉼 | 91.381% | 91.381% |
| Clatter / 잡음 | 71.401% | 71.292% |
| Total / 전체 | 73.484% | 74.082% |

## Proposal risk / 이동 제안 위험

Recompute measurements and the planner with the original envelope, strength
and source clock. Keep only playable, nonzero proposals. Test both an exact
guide and one offset by +20, −20 and +20 ms at notes 1, 6 and 11 in each
12-note phrase. A helpful change must reduce the scheduled distance to the
offset guide and correspond to the same original marker (one-to-one ±50 ms).
A move to an unchanged guide is unnecessary by construction.
원래 엔벨로프, 강도, 원본 시각으로 측정값과 이동 계획을 다시 계산했다.
재생 가능한 0 이외 제안만 집계했다. 원래 시각과 동일한 가이드 및 각 구절
1·6·11번째 음을 +20·−20·+20 ms 옮긴 가이드로 비교했다. 기존 마커와 일대일
대응한 같은 음(±50 ms)의 실제 예정 시각이 목표와 가까워져야 유효하다.
그대로인 가이드에 대한 이동은 불필요한 것으로 집계했다.

| Control / 대조 | DSP | Candidate / 실험 |
|---|---:|---:|
| Exact, unnecessary / 원본 불필요 | 437 | 419 |
| Offset, unnecessary / 변형 불필요 | 329 | 314 |
| Offset, helpful / 변형 유효 | 1,061 | 1,061 |
| Offset, failed / 변형 실패 | 30 | 30 |

**Do not promote.** Four previously helpful proposals were lost despite the
unchanged total. Eight markers changed grid assignment, 12 became protected,
and 11 became newly eligible. One newly eligible marker drew a move in the
offset stop condition. No previously untouched or helpful marker gained an
unhelpful proposal. The model remains review-only.
**제품 적용 보류.** 유효 제안 총수는 같지만 기존 유효 제안 4개가 사라졌다.
그리드 배정이 8개 바뀌었고 보호 대상이 된 마커가 12개, 새로 이동 가능해진
마커가 11개였다. 그중 하나가 변형 가이드 뮤트 조건에서 이동 제안을 받았다.
기존에 제안이 없거나 유효했던 마커에 새로 잘못된 제안이 생기지는 않았다.
모델은 검토 전용으로 유지한다.

Use the local files and ONNX Runtime 1.32.0 from the two linked experiments.
앞선 실험의 로컬 파일과 ONNX Runtime 1.32.0을 사용한다.

```sh
PYTHONPATH=scripts:"$CACHE_ROOT/ad-study/deps" .venv/bin/python -B research/pack_transfer.py "$CACHE_ROOT"
```
