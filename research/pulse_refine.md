# Separated passages / 떨어진 구간의 박동

2026-12-20. Source audit only. Pulse SHA-256 prefix `f25060fb`, tempo
`9ed10ecb`. [Groove MIDI Dataset v1.0.0](https://magenta.withgoogle.com/datasets/groove)
by Google LLC, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
Gillick et al., ICML 2019. Human performances recorded from an electronic
kit. No acoustic generalization is implied. We read authorized ZIP ranges,
checked each member's CRC and scored the unmodified full WAV as a single
drum recording, without a model. The script checks both manifests. The 26th file in the first group failed the built-in WAV format check. It counts as no answer.

2026년 12월 20일 소스 실험이다. 위의 구글 CC BY 4.0 전자드럼 원본을
ZIP 범위로 읽고 CRC와 목록을 확인했다. 한 연주를 드럼 트랙 하나로
모델 없이 분석했다. 첫 묶음 26번째 WAV는 내장 형식 검사에서 거부되어 보류에 포함했다. 어쿠스틱 드럼 성능으로 해석할 수 없다.

Select 4/4 beat performances over 40 s through 100 s outside evaluation
sessions, in official CSV order per drummer. First 1–6, then 7–21.
No overlap with the earlier 14–40 s cohort. Compare the nominal BPM
within ±3%. First counts the first candidate, octave also accepts half
or double among all candidates. Pairs never choose a draft BPM.

공식 CSV 순서에서 연주자별로 평가 세션을 제외한 40초 초과 100초 이하의
4/4 리듬만 골랐다. 이전 14~40초 표본과 겹치지 않는다. 명목 BPM ±3%를
채점하고 첫 값과 전체 후보의 절반·두 배 허용 결과를 구분했다. 단일·쌍
열은 정답 포함 수 / 제시 수다. 두 후보는 초안 BPM을 정하지 않는다.

| Split / 분할 | Single / 단일 | Pair / 쌍 | First / 첫 값 | Octave / 배속 | No answer / 보류 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1–6 (39) | 0/1 | 16/17 | 11/18 | 18/18 | 21 |
| 7–21 (30) | 2/2 | 12/12 | 4/14 | 14/14 | 16 |

We discarded two approaches. A four-lag band recurrence prototype added
16/16 correct choices on the previously examined [BRID](beat_decode.md)
mixtures and 2/2 on shorter GMD, but none on the first 39. It also passed
some competing synthetic clocks at rational ratios. After examining those
39 we froze the separate global phase experiment below. It uses absolute
attack times, the first four harmonics, per-passage modulation and a
separate two-phase veto. It added three correct pairs (two first) and
withheld a wrong 107.5 single at 215 BPM, outside the search range.
On the next 30 the only added pair missed 118 BPM at 177/88.5.
No other single changed. A single veto on exposed data is insufficient
to adopt that rule. The groups share drummers. No product change.

대역별 네 지연을 누적하는 첫 시도는 기존 BRID 16쌍과 짧은 전자드럼 2쌍을
정확히 추가했지만 첫 39곡에서는 변화가 없었다. 정수비의 두 박을 겹친 합성
반례도 일부 통과했다. 첫 39곡을 본 뒤 절대 시각·네 배음·구간별 변조를
결합하고 위상이 둘로 갈리면 단일 추천을 보류하는 두 번째 안을 고정했다.
첫 39곡에서 정답 3쌍(첫 값 2개)을 더 찾고 탐색 범위 밖인 215 BPM의
잘못된 단일 추천 107.5를 막았다. 다음 30곡의 유일한 추가 쌍은
118을 177/88.5로 잘못 읽었다. 나머지 단일은 그대로였다. 연주자가
겹치고 보류 근거는 노출 자료 한 건뿐이라 두 안 모두 제품에는 반영하지 않았다.

```sh
PYTHONPATH=scripts python research/pulse_refine.py groove-v1.0.0.zip groove-v1.0.0-midionly.zip
```

## Harmonic folding / 배음별 합산

A later research-only fallback summed squared modulation at the first
eight harmonics of the slower candidate. It required three bands to
agree across at least two passages and offered only a pair. On the 30
next and 14 long GMD performances it added two correct pairs per group
at ±3%. A stricter per-band residual and half-window veto left just
one additional pair in the 30 and none in the 14. In standalone fallback
stress probes the two rules still offered pairs on 76/250 and 15/120
equal-gain competing synthetic rhythms respectively. These were different
random trials with independent bright, dark and kit-like attacks and
rational or unrelated tempo ratios. They measure the fallback by itself,
not the product. Both rules were rejected. No change to default DSP.

추가 연구에서는 느린 후보의 첫 여덟 배음에 해당하는 변조 에너지를 합산했다.
두 구간 이상에서 세 대역이 동의해야 쌍만 제시한다. GMD 후속 30곡과 긴
14곡에 각각 정답 2쌍을 추가했지만 대역별 잔여 성분과 반 구간 검사를
강화하자 각각 1쌍과 0쌍이었다. 두 합성 리듬의 게인을 같게 겹친 별도
무작위 시험에서 각 후보가 76/250건과 15/120건에 쌍을 제시했다. 밝거나
어두운 타격과 키트형 타격을 섞고 정수비 및 별개 템포를 사용했다. 이는
추가 추정기만의 결과다. 두 방식 모두 기각해 기본 DSP를 유지했다.
