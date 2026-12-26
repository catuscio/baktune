# Linked-seam fallback / 연결 마이크의 한쪽 접합 복구

2026-12-26 · Development source only / 개발 소스 검증

Use [joins_mics](joins_mics.md) and its local CC BY inputs. Baseline
`adaptive_joins.py` SHA-256 prefix `063daae4`, candidate `e8d2928f`.
Run the first 24 reserve schedules (240 moves, input hash `0e7cf06cf6d0`),
then schedules 24–39 (160 moves, `010ca97eb100`, locally numbered from zero).
Screen all baseline results. Replay both versions on the only rows the new
branch could change, those with exactly tail and decay warnings (5 + 8).
Compare plan, integrity, movement and the independent metrics on changed
renders. There was one changed plan in the first set, none in the second.
These schedules overlap development. No listening or CPU benchmark.

첫 240건과 후속 160건의 기존 결과를 검사했다. 분기 진입에 필요한
tail·decay 두 경고만 있던 5건과 8건을 두 버전으로 재실행했다. 기존
세트 1건만 달라졌다. 개발에 사용한 표본이며 청취와 CPU는 평가하지 않았다.

When the joint alternative lacks evidence and the original still has a
severe measured null, retry the affected seam at the existing candidate
positions with its original gain law. Require fewer decay flags, no new
warnings or increase in weak or incomplete decay windows, and the full
existing review. The opposite seam and all microphone offsets stay fixed.

양쪽 대안의 근거가 부족하고 원래 위치의 상쇄가 심할 때만 기존 후보 중
문제 지점 한쪽의 위치와 길이를 재검토한다. 원래 곡선과 반대편을 유지한다.
잔향 경고 수가 줄고 약한 측정과 불완전한 측정이 늘지 않아야 하며 기존
검사도 통과해야 한다.

| drs-six/11/-19 | Before / 이전 | After / 이후 |
|---|---:|---:|
| Entry frame, length / 진입 프레임과 길이 | 17244, 1102 | 18089, 573 |
| Loss / 손실 dB | 10.841 | 6.000 |
| Gain / 증폭 dB | 0.000 | 0.000 |
| Balance / 합차 편차 dB | 2.993 | 2.993 |
| Tail / 잔향 편차 dB | 0.886 | 0.720 |
| Decay flags / 잔향 경고 | 7 | 4 |
| Status / 판정 | REVIEW | REVIEW |

First-set worst loss moves to 10.675 dB at cro-nine/23/-19. Maximum
gain stays 7.896 dB. Integrity passed and the changed render preserved
12 ms of each in-range annotated attack at its expected destination.
Forcing full displacement overlap instead raised balance deviation to
6.312 dB. Using the proposed power fade added 0.623 dB of gain and one
weak window. Neither variant was adopted.

기존 세트 최악 손실은 10.675 dB로 남고 최대 증폭은 7.896 dB로 같다.
변경 렌더는 무결성 검사를 통과했고 범위 내 주석 타격 첫 12 ms가
예상 위치에서 원본과 일치했다. 이동 길이만큼 겹치면 합차 편차가
6.312 dB로 커졌다. 등전력 후보는 증폭 0.623 dB와 약한 창 1개를
추가했다. 두 변형은 제외했다.
