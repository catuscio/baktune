# Linked drum joins / 드럼 마이크 동시 접합

2026-12-20 · Independent source check / 소스 독립 검증

On 240 paired moves the **median worst 12 ms band deviation fell from
2.881 to 1.971 dB**. The deepest dip worsened to 10.841 dB. The current
placement plus simple equal-power fades produced fewer cases beyond
3 dB, with more extreme boosts. These are signal checks. Audibility
and preference remain untested.

240개 이동에서 **12ms 최대 대역 편차의 중앙값은 2.881→1.971dB**였다.
최악의 손실은 10.841dB로 커졌다. 현 위치에서 등전력 페이드를 쓰면
3dB 초과 건수는 적었지만 최대 증폭은 더 컸다. 신호 기준의 비교이며
청취 가능성과 선호도는 검증하지 않았다.

## Setup / 조건

Use [DRSKit six mics](kit_external.md), [CrocellKit 1.1 and Google
Groove MIDI v1](kit_articulations.md), including the linked CC BY 4.0
credits and integrity checks. The [probe](joins_mics.py) recombines
simultaneous recordings of isolated strikes in memory. Take the first
24 GMD reserve schedules, favoring a snare near 10 s (23 snares and one
closed hat). Exclude neighbours 10–80 ms away. Keep near-unisons.
Use up to two seconds of each sample. DRS substitutes closed for other
hat articulations and omits cymbals. Crocell retains them. Each one-second
region peaks at .65. Move either way by 6, 11, 15 or 19 ms in rotation.
240 BPM defines the test region. This exercise uses known hits, including
when the target is faint on a solo mic. Schedules and sounds overlap
detection work. These are new splice tests, not 240 independent players.

실제 단타의 동시 녹음을 메모리에서 조합했다. 위 CC BY 4.0 입력과
검증 절차를 따른다. GMD 추가 검증 앞 24개에서 10초 근처 스네어를
우선해 스네어 23개와 닫힌 하이햇 1개를 골랐다. 10ms 이내 동시 타격은
남기고 10~80ms 이웃을 피했다. 표본당 최대 2초를 사용했다. DRS는
하이햇을 닫힌 소리로 대체하고 기타 심벌을 뺐다. Crocell은 유지했다.
1초 구간 피크는 .65, 양방향 이동은 6·11·15·19ms 순환이다. 240 BPM은
평가 구간을 정하는 값이다. 단일 채널에서 작게 들리는 타격도 알려진
위치를 썼다. 검출 실험과 일부 입력이 같으며 240개는 연주자 수가 아니다.

```sh
# Repeat with e955d16 and the candidate scripts directories.
PYTHONPATH="$BUILD/scripts:$RESEARCH_DEPS" python research/joins_mics.py "$DRS" "$CRO" "$GMD"
```

Both input SHA-256 values were
`0e7cf06cf6d04592606ec1ba984c79aff54f9cff3d6b69dbee8f58c1ffcd34d4`.
SHA-256 prefixes for adaptive_joins and phase_windows were
`2af9c112` / `f89c1ce5` then `10c7f013` / `54f59e27`. Both builds
passed the renderer's integrity check on every move. No overload in any arm.

입력 해시는 두 빌드가 같았다. 위 순서로 접합과 위상 검사 코드의
해시 앞자리를 기록했다. 두 빌드는 전 건 렌더 무결성 검사를 통과했고
외부 대조군을 포함해 과부하는 없었다.

## Controls / 대조군

Power uses cosine and sine gains across a quarter cycle. Matched divides
both by √(1 + 2ρuv), with u and v the power gains before normalization,
following the tangent ratio in [Fink, Holters & Zölzer, DAFx 2016](https://www.dafx.de/paper-archive/2016/dafxpapers/16-DAFx-16_paper_07-PN.pdf).
Our adaptation uses one uncentered normalized inner product ρ for the
whole linked overlap, floored at −.95. Fixed uses the requested 25 ms
windows. Same uses the candidate's exact start and length for each fade.
External controls bypass product-specific curve checks and placement search.

등전력은 4분의 1주기 코사인·사인 계수를 쓴다. 상관 정규화는 위 논문의
탄젠트 비율을 응용해 두 계수 u,v를 √(1 + 2ρuv)로 나눈다. 전체 연결
채널의 겹침 구간에서 정규화 내적 ρ 하나를 구하고 최솟값은 −.95로
제한한다. 고정은 기본 25ms, 동일은 현 후보의 접합 시작과 길이를
그대로 사용한다. 대조군에는 제품 곡선 검사나 자체 위치 탐색이 없다.

Measure 38–215, 290–3300 and 4200–15500 Hz after zero-phase filtering.
The primary statistic takes the worst absolute 12 ms departure across
both centers, every mic and the equal mono fold. Compare power against
the dry arms interpolated with a raised cosine, ignoring references
below −65 dBFS. This common reference can penalize different envelopes.
3 dB is descriptive. It is not an approval or audibility threshold.

세 대역을 영위상 필터로 측정하고 양쪽 접합 중심 12ms에서 모든 마이크와
모노 평균의 최대 절대 편차를 구했다. 원본 두 구간의 전력을 코사인
가중 보간한 값을 기준으로 삼아 −65dBFS 미만은 제외했다. 페이드 모양이
다르면 이 기준에 불리할 수 있다. 3dB는 집계 기준일 뿐이다.

| Method / 방법 | Median | P90 | Max loss | Max gain | >3 dB |
| --- | ---: | ---: | ---: | ---: | ---: |
| e955d16 | 2.881 | 6.323 | 9.123 | 8.310 | 112 |
| Candidate / 현 후보 | 1.971 | 5.412 | 10.841 | 7.896 | 82 |
| Fixed power / 고정 등전력 | 2.881 | 8.198 | 11.808 | 8.421 | 115 |
| Fixed matched / 고정 상관 | 3.326 | 7.652 | 12.404 | 11.115 | 130 |
| Same power / 동일 등전력 | 2.221 | 5.530 | 10.820 | 8.421 | 63 |
| Same matched / 동일 상관 | 2.100 | 5.807 | 9.748 | 10.898 | 80 |

| Layout / 구성 (48 each) | Prior median | Candidate median | Candidate >3 dB |
| --- | ---: | ---: | ---: |
| DRS snare top | 1.994 | .825 | 10 |
| Crocell snare top | 1.209 | .730 | 2 |
| Crocell overhead L/R | 2.903 | 1.789 | 19 |
| DRS six | 3.807 | 2.803 | 22 |
| Crocell nine | 5.526 | 3.619 | 29 |

148 cases improved, 60 tied, 32 worsened. The paired difference in medians
was −.910 dB (95% percentile interval −1.147 to −.414, resampling
24 schedule IDs with all ten conditions, 5,000 draws, NumPy seed 741).
P90 high-minus-low deviation changed 3.861→3.562 dB. First-pair mid/side
balance changes above 3 dB rose from 38/142 to 42/143 measurable cases.
These pairs are DRS kick front/back, Crocell room or overhead L/R.
60 ms broadband context P90 rose .735→.769 dB. Neither diagnostic
isolates perceived phase or decay. PASS cases exceeding 3 dB fell from
30/141 to 13/148. Both worst loss and gain triggered REVIEW.

148건 개선·60건 동일·32건 악화였다. 24개 연주별 10조건을 묶어 5천 번
재표집한 중앙값 차이의 95% 구간은 −1.147~−.414dB였다. 고저역 상대
편차 P90은 3.861→3.562dB, 첫 마이크 쌍(킥 앞뒤·룸·오버헤드)의
합차 신호 균형 변화 3dB 초과는 38/142→42/143건이다. 60ms 광대역
맥락 편차 P90은 .735→.769dB였다. 위상과 잔향의 지각을 직접 측정하지
않는다. PASS 중 3dB 초과는 30/141→13/148건으로 줄었다. 최대 손실과
증폭은 모두 REVIEW였다.

**Replay targets / 재검증 지점** · `drs-six/11/-19` lost 10.841 dB at the
first kick-front low-band seam (−46.18 dBFS source, arm cosine −.813).
The first alternative reduced the departure to 3.72 dB but lacked
decay evidence. `cro-nine/13/11` gained 7.896 dB on the kick-inside
return. Its alternative increased decay flags from two to three.
Both kept 25 ms linear-sum fades. `cro-snare/2/-15` passed despite
4.388 dB low-band loss. Test additional placements with measurable tails
and compare blind at matched monitor levels before changing defaults.

첫 사례는 킥 전면 저역이 크게 상쇄됐다. 다른 위치에서는 3.72dB로
줄었으나 잔향 근거가 부족했다. 두 번째 킥 내부 복귀부는 대안에서
잔향 경고가 2→3개로 늘었다. 둘 다 25ms 합 일정 페이드를 유지했다.
세 번째 단일 스네어는 저역 4.388dB 손실에도 PASS였다. 기본값 변경
전에 잔향을 비교할 수 있는 추가 위치와 동일 음량 블라인드 청취를
검증할 필요가 있다.

## Follow-up J22 / 후속 적용

Above, candidate means frozen J19. **J22** (`adaptive_joins.py`
`61e5e48d`) also checks the existing near-ties if the first alternative
is UNKNOWN while the original passes. It keeps the same attack guards,
integrity and review checks. Only a complete PASS can replace the
original on this path. We rejected a separate trial favoring entries
closer to attacks. Attack energy could contaminate a weak tail window
and PASS cases above 3 dB increased from 13 to 15.

위 후보는 고정 J19다. 적용한 J22는 원래 위치가 PASS여도 첫 대안이
UNKNOWN이면 기존 근접 후보를 검사한다. 타격 보호와 무결성·검토 기준을
유지하고 PASS만 채택한다. 진입부를 타격 가까이 옮기는 별도 실험안은
잔향 창에 공격음이 섞일 수 있고 PASS 중 3dB 초과가 13→15건으로 늘어
제외했다.

| J19 → J22 | Median / 중앙 dB | Max loss / gain | >3 dB | PASS / other | Changed / 변경 |
| --- | ---: | ---: | ---: | ---: | ---: |
| First 240 / 기존 | 1.971→1.889 | 10.841 / 7.896 | 82→80 | 148 / 92 | 4 |
| Next 160 / 추가 | 1.975 | 10.560 / 6.833 | 52 | 99 / 61 | 0 |
| [Synthetic](joins_transfer.py) 936 | 1.362 | 6.849 / 2.967 | 79 | 918 / 18 | 0 |
| [Recordings](joins_recordings.py) 350 | .774 | 6.862 / 1.878 | 34 | 284 / 66 | 0 |

Use reserve schedules 24–39 for the extra 160 (replace the slice with
`islice(art.schedules(args.midi, "reserve"), 24, 40)`). Pool all four
synthetic splits. The last two rows use the transfer probe's own
12 ms bands without the active floor. All four changes improved peak
deviation on Crocell, with PASS cases above 3 dB down from 13 to 11.
Median loss fell 1.950→1.883 dB while median gain rose .323→.356 dB.
One overhead mid/side departure increased .956→1.352 dB. No phase or
decay status worsened. The first 12 ms of each annotated attack in the
four scenes matched the expected source samples exactly. A separate
122-test regression run included saved approvals and verified delivery.

추가 160건은 같은 조건으로 24~39번 스케줄을 사용했다. 합성은 네 분할을
합쳤고 아래 두 행은 기존 전이 검사의 활성 하한 없는 12ms 지표다.
Crocell 4건만 변해 모두 최대 편차가 줄었고 PASS 중 3dB 초과는
13→11건이었다. 중앙 손실은 1.950→1.883dB, 중앙 증폭은 .323→.356dB였다.
오버헤드 한 사례의 합차 편차는 .956→1.352dB로 늘었다. 위상·잔향 판정
악화는 없었고 변경 구간 각 타격 첫 12ms가 기대 위치의 원본과 일치했다.
저장 승인과 내보내기 검증을 포함한 별도 회귀 122개가 통과했다.

Alternating both builds twice on every fifth case of the first set,
synthetic test and recordings (176 cases) averaged 33.64→33.66 ms per
refine call. On the four changed cases alone, eight repeats per build
averaged 35.67→54.92 ms. The two extreme REVIEW cases remain unresolved.
There is no evidence of wider improvement or listener preference.

기존 세트·합성 test·녹음에서 5건마다 한 건씩 176건을 교차 실행한
평균은 호출당 33.64→33.66ms다. 변경 4건만 버전별 8회 측정하면
35.67→54.92ms였다. 최대 손실·증폭 REVIEW 사례는 여전히 남았고
다른 자료로의 일반화와 청취 선호는 확인되지 않았다.
