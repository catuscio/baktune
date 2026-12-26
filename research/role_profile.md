# Per-role spectral evidence / 악기별 스펙트럼 근거

Local noncommercial ENST study, `d9c814b`. Same mono PCM and chronological
pairing as the [direct comparison](recorded_compare.md), 438 tracks from
146 takes, 14,398 labels. The baseline reproduces the original counts.
Fit independently for each role using two drummers, predict the third,
rotate and pool counts. Markers on each test recording use its own
unlabelled spectral percentiles. No test labels enter normalization or
fitting. This uses whole takes offline. The corpus was previously studied,
the thresholds are exploratory and no weights are saved or distributed.

로컬 비영리 실험이다. 동일 PCM 438트랙, 녹음 146개, 정답 14,398개로
기존 건수를 재현했다. 악기별로 두 명의 자료로 학습하고 남은 한 명을
평가하는 과정을 세 번 반복했다. 각 녹음 전체의 스펙트럼 분포를 사용하지만
평가 정답은 학습과 정규화에 쓰지 않는다. 이전부터 사용한 자료에 대한
탐색이며 가중치는 저장하거나 배포하지 않는다.

The [profile](role_profile.py) takes four successive 256-sample Hann
windows spanning −11.6 through +34.8 ms at 22.05 kHz. Eight log-power
bands per window are centered at their within-recording post-onset 90th
percentiles. Include marker strength and score. Binary ridge logistic
regression predicts a ±20 ms match. The [second experiment](role_recall.py)
adds local power renewals before fitting. That changes both percentiles
and training assignments. The union keeps all original cues plus extra
markers scoring at least 0.2. Compare each complete pipeline. These
scores are neither calibrated probabilities nor judgments of intent.

22.05kHz에서 시작 전 11.6ms부터 시작 후 34.8ms까지 네 구간을 쓴다.
각 8대역의 로그 파워에서 녹음별 어택 이후 90백분위수를 빼고 마커 강도와
점수를 추가한다. 로지스틱 회귀로 ±20ms 대응을 예측한다. 추가 실험에서는
국소 에너지 재상승을 후보로 더한 뒤 새로 학습한다. 분포와 학습용 대응도
변하므로 전체 절차를 비교한다. 합집합은 기존 마커 전부와 0.2 이상인
추가 후보를 쓴다. 점수는 보정 확률이나 연주 의도를 나타내지 않는다.

| Method / 방식 | F1 ±5 | F1 ±20 | TP / FP ±20 | Quiet recall / 약음 ±20 | Simultaneous / 동시 ±20 |
|---|---:|---:|---:|---:|---:|
| DSP | 42.83 | 64.69 | 12,946 / 12,683 | 77.70 | 94.47 |
| Profile 0.2 | 53.51 | 78.34 | 11,951 / 4,163 | 66.41 | 88.14 |
| Profile 0.4 | 55.95 | 78.91 | 11,015 / 2,504 | 58.15 | 82.15 |
| Renewals 0.1 | 46.21 | 69.42 | 12,896 / 9,862 | 76.79 | 93.05 |
| Renewals 0.3 | 53.30 | 75.42 | 11,360 / 4,365 | 61.84 | 84.34 |
| Union | 41.60 | 63.19 | 13,226 / 14,240 | 81.58 | 95.47 |

No candidate improved both F1 scores while retaining quiet and simultaneous
recall. At 0.4, 1,931 true matches disappear along with 10,179 false
positives. A high pooled score is insufficient for editing. The comparator
cores did not receive instrument labels or these training folds.

두 F1과 약음·동시 타격 재현율을 함께 개선한 후보는 없다. 0.4에서 오검출이
10,179개 줄지만 정검출도 1,931개 줄어 제품에 적용하지 않았다. 외부 검출부는
악기명과 학습용 자료를 제공받지 않았으므로 직접적인 우위로 해석할 수 없다.

```sh
PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1 python research/role_profile.py "$ENST"
PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1 python research/role_recall.py "$ENST"
```
