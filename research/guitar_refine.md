# Which instant does a guitar label mark? / 기타 주석은 어느 시점을 가리키나

**Keep the microphone landmarks.** On clear isolated picked notes the
median difference between the detector and an independent RMS crossing
was +0.27 ms in both GuitarSet and the 319-file AG test. The crossings
themselves preceded GuitarSet labels by 6.98 ms at the median. A fixed
delay to chase these labels would move the landmark past the measured rise.

**마이크 기준 시각을 유지했다.** 주변 음이 없고 상승이 뚜렷한 독주에서
검출과 별도로 계산한 RMS 경계의 차이는 GuitarSet과 AG 319곡 모두
중앙값 +0.27ms였다. GuitarSet에서는 RMS 상승 자체가 주석보다 중앙값
6.98ms 빨랐다. 주석에 맞춰 일괄 지연시키면 이미 신호가 상승한 뒤로 밀린다.

## Signal audit / 신호 검증

Same [frozen source, microphone splits and credits](guitar_reference.md)
(d8ff03ba), with 24 synchronized six-channel recordings from Xi et al.,
[GuitarSet v1.1.0](https://zenodo.org/records/3371780), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Select both styles of BN1-129-Eb and SS3-98-C for all six players in
audio_hex-pickup_original.zip. Original string pickups include bleed.
Checked the selected ZIP members by CRC and pooled SHA-256
`5f8a2fdeb9845dc437e748043fb2b004850fa94821d976904037cd0a78965bc0`.
Only these members were fetched. No redistribution. The
[annotation paper §5.1.1](https://guitarset.weebly.com/uploads/1/2/1/6/121620128/xi_ismir_2018.pdf#page=3)
describes spectral refinement of manually added onsets. An annotation
need not mark the first microphone rise.

위 링크의 소스·마이크·분할을 유지하고 원본 픽업에서 6명 모두의 지정
두 연주곡·두 주법, 총 24개 동시 녹음을 추가했다. 선택한 파일만 내려받아
CRC와 통합 SHA-256을 대조했다. 현별 픽업에 누설이 있고 음원 재배포는
없다. 논문 5.1.1절은 수동 추가한 시작점을 스펙트럼으로 정밀화한다.
주석 시각이 마이크 신호의 첫 상승과 일치한다고 단정할 수 없다.

At native rate require no other raw label on any string within 60 ms and
40 ms at both edges. Use ~1 ms RMS blocks in ±20 ms. Require peak at
least −65 dBFS and −35 to −20 ms mean power over 30 dB below peak.
Take the start of the first block within 20 dB of peak, excluding a
crossing in the first block. Require the next 0–5 and 5–15 ms mean powers
to clear that threshold too. Repeat at 14 dB. Use the annotated string
for pickup. Only a unique DSP marker in ±30 ms contributes to paired
differences. Medians are separate. Count a missing or ambiguous marker
against the ±5 ms crossing tally. This selects clear attacks, uses
label-centered windows and has about 1 ms resolution. It cannot replace
all-note scores, establish physical contact time or measure perception.

원래 표본율에서 모든 현의 묶기 전 주석 중 ±60ms에 다른 음이 없고
양끝 40ms가 확보된 경우만 본다. ±20ms의 약 1ms 단위 RMS 피크는
−65dBFS 이상, −35~−20ms 평균 전력은 피크보다 30dB 넘게 낮아야 한다.
첫 블록을 제외하고 피크 대비 −20dB에 처음 도달한 블록 시작을 취한다.
그때부터 0~5ms, 5~15ms 평균 전력도 기준 이상이어야 한다. −14dB로
반복한다. 픽업은 주석 현을 사용한다. ±30ms에 검출이 정확히 하나일 때만
짝 차이를 계산하고 누락·모호한 경우도 ±5ms 분모에 넣었다. 중앙값은
각각 계산했다. 주석 중심 창과 뚜렷한 상승으로 한정한 약 1ms 측정이다.
전체 점수, 손가락 접촉 시각, 청취자가 인식한 시점은 별도 문제다.

| Source / 입력 | Clear / paired | Rise − label | DSP − label | DSP − rise | Within 5 ms of rise | DSP − rise at −14 dB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GS picked / 독주 | 1806 / 1805 | −6.98 | −6.14 | +0.27 | 1747 | −0.23 |
| GS strum / 반주 | 119 / 113 | −6.99 | −6.23 | +1.16 | 102 | −0.10 |
| AG 16 | 234 / 234 | −1.00 | +0.10 | +1.40 | 217 | +0.60 |
| AG 319 | 8095 / 8094 | 0.00 | +0.19 | +0.27 | 7990 | +0.02 |
| Pickup vs mic DSP, picked / 현별 독주 | 433 / 429 | −10.98 | −8.16 | +3.04 | 381 | +2.38 |
| Pickup vs mic DSP, strum / 현별 반주 | 64 / 60 | −13.47 | −5.43 | +6.94 | 7 | +6.10 |

All six players' median microphone DSP minus rise on picked notes ranged
from +0.05 to +1.09 ms. On 136 picked notes clear in both channels the
median microphone crossing followed the string crossing by 2.00 ms.
At −14 dB this was 2.00 ms on 147 notes. Pickup and mic sense different
signals. The pair difference is not a calibrated propagation delay.

독주 마이크에서 검출과 상승의 차이는 연주자별 중앙값 +0.05~+1.09ms였다.
두 신호가 모두 뚜렷한 독주 136타에서 마이크 상승이 현별 상승보다 중앙값
2.00ms 늦었다. −14dB에서도 147타에 2.00ms였다. 두 센서의 관측 대상이
달라 이 값을 보정된 전파 지연으로 해석할 수 없다.

## Paired F1 (%) / 동일 입력 비교

BakTune uses the [same style, tempo and chronological matches](guitar_reference.md).
Native mic rates are 44.1 kHz (GS) and 48 kHz (AG). For a common input,
apply [the same PCM24 conversion](precise_guitar.md) at 22,050 Hz.
Use the pinned [ReaBeatDetective balanced](reabeat.md) and
[MK Slicer level-adapted](mkslicer.md) offline Lua detectors. This bypasses
the host rate clamp and does not measure REAPER or audio edit quality.
Each GS recording retains both annotations and microphone timing unchanged.

박튠은 위 검사의 주법·템포와 시간순 일대일 대응을 유지했다. 마이크 원래
표본율은 GS 44.1kHz, AG 48kHz다. 공통 입력은 22,050Hz PCM24이며
링크한 Lua의 기본 균형 설정과 레벨 적응형 설정을 적용했다. 호스트의
표본율 제한을 우회한 검출 비교로 REAPER나 편집 음질 측정은 아니다.
마이크와 주석 모두 시각을 바꾸지 않았다.

| Native / 원래 표본율 | ±2 | ±5 | ±10 | ±30 | ±50 |
| --- | ---: | ---: | ---: | ---: | ---: |
| GS 360 e955d16 | 4.386 | 20.585 | 60.228 | 80.018 | 81.916 |
| GS 360 d8ff03ba | 4.307 | 20.497 | 60.288 | 80.423 | 82.275 |
| AG 16 e955d16 | 70.784 | 91.211 | 95.170 | 95.170 | 95.329 |
| AG 16 d8ff03ba | 87.192 | 93.556 | 95.465 | 95.625 | 95.784 |
| AG 319 e955d16 | 82.634 | 92.017 | 92.836 | 93.026 | 93.266 |
| AG 319 d8ff03ba | 89.530 | 93.303 | 93.859 | 94.038 | 94.266 |

| 22,050 Hz | ±2 | ±5 | ±10 | ±30 | ±50 |
| --- | ---: | ---: | ---: | ---: | ---: |
| GS 360 e955d16 | 6.359 | 25.657 | 64.888 | 81.158 | 82.787 |
| GS 360 d8ff03ba | 6.018 | 24.501 | 64.087 | 81.457 | 83.042 |
| GS 360 ReaBeatDetective | 4.587 | 18.190 | 44.354 | 54.662 | 55.727 |
| GS 360 MK Slicer | 5.795 | 21.575 | 55.055 | 75.114 | 77.657 |
| AG 16 e955d16 | 69.280 | 94.240 | 96.320 | 96.320 | 96.320 |
| AG 16 d8ff03ba | 89.512 | 95.116 | 96.237 | 96.397 | 96.397 |
| AG 16 ReaBeatDetective | 70.627 | 81.353 | 92.079 | 96.040 | 96.040 |
| AG 16 MK Slicer | 75.813 | 81.998 | 84.060 | 85.170 | 85.170 |
| AG 319 e955d16 | 84.483 | 94.630 | 95.215 | 95.367 | 95.570 |
| AG 319 d8ff03ba | 91.284 | 95.329 | 95.700 | 95.845 | 96.056 |
| AG 319 ReaBeatDetective | 75.638 | 83.066 | 89.279 | 95.322 | 95.544 |
| AG 319 MK Slicer | 83.322 | 87.179 | 88.590 | 90.316 | 90.379 |

GS ±5 ms regressed at both rates against e955d16. On the 24-take
microphone subset at 22,050 Hz the order also changes, d8ff03ba 11.204%,
ReaBeatDetective 11.969%, MK Slicer 13.096%. Player and song coverage
matter. Separate local trials looked for late attacks where level and
slope change points agreed, and for repeated attacks with dual energy
rises ≥10×. The first gave no new timing on development data. The second
added 15 false positives in AG development, with no extra matches.
Neither altered the detector.

GS ±5ms는 두 표본율 모두 e955d16보다 하락했다. 24곡 부분집합 마이크의
22,050Hz ±5ms는 d8ff03ba 11.204%, ReaBeatDetective 11.969%,
MK Slicer 13.096%로 순서도 달랐다. 연주자·곡 범위에 유의해야 한다.
추가 개발 실험에서 음량·기울기 변화점이 모두 늦게 나타난 경우를 찾았으나
새 위치가 없었다. 두 에너지가 10배 이상 상승하는 반복음 복구는 AG 개발
자료에서 정답 증가 없이 오검출 15개를 더했다. 두 방법 모두 채택하지 않았다.

## Reproduce / 재현

Use the source and data layout of guitar_reference.md. Set LUA to the
directory holding the pinned reabeat.lua and mkslicer.lua. Use a fresh
output file for each revision. Keep local results private.
위 비교와 같은 경로 구성에서 LUA는 검증 대상 Lua 두 파일의 폴더다.
버전마다 새 파일로 저장하고 개별 결과는 로컬에만 둔다.

```sh
export PYTHONPATH="$SOURCE/scripts:$RESEARCH_DEPS"
python research/guitar_refine.py compare "$GS" "$ANN" "$AG" "$OUT" --lua "$LUA"
python research/guitar_refine.py summarize "$OUT"
python research/guitar_refine.py edges "$GS" "$ANN" "$AG" --hex "$HEX_ZIP"
```
