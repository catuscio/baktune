# Protecting the next hit in a linked edit / 연결 마이크의 인접 타격 보호

December 20, 2026 · Synthetic development regression after Preview 12.
The change affects automatic comparisons. No take was approved, edited in
place or exported. The Mac download already published is unchanged.

2026년 12월 20일 · Preview 12 이후 합성 회귀 시험이다. 자동 비교에 적용한다.
연주 승인, 원본 덮어쓰기, 내보내기, 공개 버전 변경은 없다.

## A missed neighbour / 누락된 인접 타격

At 48 kHz the screen suggested +461 samples for a snare at 47,232 and
zero for a hat at 50,160. A quieter, high-frequency hit on another mic
was absent from the comparison window's generic detector. Both joins were
clear, but the intervening span moved both hits. A test render reproduced
576 hat samples exactly at the wrong offset. The automatic comparison
now returns `keep` without a listening URL. Tests cover the visible hit,
a protected arrival and a suppressed marker with a neighbour guard.

48kHz 전체 분석에서는 스네어 47,232에 +461샘플, 하이햇 50,160에 0을 제안했다.
구간 재검출에서 다른 마이크의 조용한 고역 타격을 놓쳐 두 접합 사이의 하이햇
576샘플까지 그대로 이동했다. 현재 자동 비교는 링크 없이 `keep`을 반환한다.
일반 목록, 보호 전용 타격, 목록에서 숨긴 타격을 따로 시험했다.

1. Read the verified whole-song screen on the same recording revisions. Include
   the preceding bar when needed. Keep absolute samples through section planning.
2. Combine visible positions and private protection markers with local detections.
   Use the actual window origin to test both fade arms and the translated region
   on every attempt, including the 60% and 35% retries. Leave displayed events
   and manual input unchanged.
3. Preserve every onset for the fade checks. For the local rhythm comparison
   alone, skip repeated observations up to 8 ms from each flank. Two picks of
   the same hit one sample apart could otherwise conceal a spacing warning.
   Keep the 60% spacing criterion. The most crowded passages get fewer previews.

전체 분석과 같은 원본인지 확인하고, 앞 마디를 빌리는 경우까지 절대 샘플로
추적한다. 실제 구간 시작점을 빼서 전체 마커·비공개 보호 위치·구간 검출을
합친다. 60%와 35% 재시도도 같은 보호 위치로 양쪽 페이드와 이동 구간을
확인한다. 화면에 마커를 추가하거나 수동 이동량을 바꾸지 않는다. 모든 타격을
접합 검사에 쓰고, 주변 리듬의 간격을 잴 때만 양쪽의 8ms 이내 중복 도달을
건너뛴다. 한 샘플 차이의 이중 관측으로 간격 경고가 사라지는 것을 막는다.
기존 간격 기준 60%를 유지하므로 밀집 구간의 자동 미리보기 수가 줄었다.

## Paired measurements / 동일 입력 비교

Each run produced 448 clips, 448 visible hat markers, 400 snare shifts and
48 cases with no proposed shift. Count a changed neighbour if **any** sample
in the hat's 10 ms injection differs at its original location after applying
the returned plan to the two linked tracks. Count a pass only when the
registered preview handler exposes a comparison and reports PASS.

각 버전은 합성 448구간에서 하이햇 448개를 검출했다. 스네어 이동 제안은
400개, 제안 없는 구간은 48개였다. 연결 두 채널에 실제 편집 계획을 렌더링하고
원래 하이햇 10ms 안에서 한 샘플이라도 달라지면 변경으로 셌다. 자동 비교가
제공되고 검사도 PASS인 경우만 통과로 셌다.

| Build / 빌드 | Passed / 통과 | Changed neighbour / 인접 변경 | Passed with neighbour intact / 이웃 보존 통과 | Held after proposal / 제안 후 보류 |
|---|---:|---:|---:|---:|
| Preview 12 e955d16 | 374 | 131 | 243 | 26 |
| Earlier development snapshot / 직전 개발본 | 374 | 131 | 243 | 26 |
| Both marker lists only / 두 목록 통합만 | 370 | 0 | 370 | 30 |
| Both lists and distinct arrivals / 중복 도달 구분 포함 | 256 | 0 | 256 | 144 |

All four versions passed the 128 comparisons at 110 or 140 ms separation
without altering the neighbour. In the 320 closer clips, 272 shifts were
proposed. The final guard held 144 of those shifts. More coverage with
the intermediate version depended on near-duplicates weakening the
spacing test. A sample match in the checked region does not rule out
other audible changes. These repeated signals are not independent players
or a listening test. They cannot establish safety on undetected attacks.

110·140ms 간격의 128건은 네 버전 모두 인접 변경 없이 통과했다. 더 가까운
320구간에서는 272건을 제안했고 최종 검사에서 144건을 보류했다. 중간 버전은
중복 관측 때문에 간격 검사가 느슨해져 더 많이 통과했다. 일부 구간의 샘플
일치로 다른 청감 변화를 배제할 수 없다. 반복 합성 신호 시험이므로 실제
연주자별 일반화나 검출하지 못한 타격의 보존은 판단할 수 없다.

## Reproduction / 재현

Use the same [driver](preview_neighbors.py) against each source. Baseline
is `git archive e955d16 scripts assets/player`. Each arm uses local tool
handlers, with transport and URL hosting replaced by a plan reader. No
models, private recordings or network. The comparison grid uses 44.1/48 kHz,
snare offsets ±16 ms, hats on either side at 56/58/65/78/90/110/140 ms and
gains 0.07/0.16 or 0.025/0.04. Seeds 233 and 77913. Matching float32 input
SHA-256 prefixes are `fd4c727b`, `f373c109` and, at the lower levels,
`ff3858c5`, `9048d456`. The two intermediate source snapshots used
`performance_bridge.py` prefixes `e2e2f2a4` and `8dfa5db3`, respectively,
and `core/join_review.py` prefix `fec60f54`. The final spacing check is
`9ea3ce86`. See also [the MCP regression](../scripts/test_performance_bridge.py)
and [the formal timing model](../formal/TimingPlan.tla).

같은 실행 도구에 각 소스의 scripts 폴더를 지정한다. 통신·링크 제공 부분만
로컬 계획 판독으로 대체했다. 모델·개인 음원·네트워크 없이 위 주파수·시차·
강도·시드 조합을 사용한다. 고정 입력 지문과 버전별 소스 지문은 위와 같다.

```sh
for seed in 233 77913; do
  PYTHONPATH="$SRC/scripts" python -B research/preview_neighbors.py --seed "$seed"
  PYTHONPATH="$SRC/scripts" python -B research/preview_neighbors.py --seed "$seed" --quiet
done
```
