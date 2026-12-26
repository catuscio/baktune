# Octave ranking on drums / 드럼에서 두 배속 후보 평가

2026-12-26 · Local research at `d9c814b`. The [GuitarSet trial](tempo_pair_round.md)
left 201 octave pairs. Refit its logistic regression on all 198 containing
the correct reading. Freeze that training set and all rules before scoring
drums. No drum labels enter normalization or fitting. No network inference,
new weights, production changes or artist-facing recommendations.

기타 실험에서 나온 두 배속 후보 201쌍 중 정답이 포함된 198쌍으로 기존
로지스틱 회귀를 다시 학습했다. 드럼 채점 전에 학습 집합과 판단 기준을
고정했다. 드럼 정답은 표준화와 학습에 사용하지 않았다. 신경망 추론이나
가중치 배포, 제품 변경은 없다.

[Input sources, subsets and licensing](beat_ensemble.md). Use the original
GMD short, mid and long splits (26 + 69 + 14) including one WAV previously
rejected by the neural input reader. Decode via soundfile, choose the most
energetic channel over the central 16 seconds or the shorter recording.
For BRID use the matching center crop. For Candombe use seconds 8–24.
BRID and Candombe were read from locally cached archive ranges and their
PCM manifests verified by the existing loader. Convert cuts to 44.1 kHz
PCM16 for the original 441-sample features and DSP drum analysis. Score
strict ±3% against the nominal GMD tempo or annotated median beat interval.

기존 GMD 26 + 69 + 14곡을 사용했다. 이전 신경망 입력 검사에서 제외했던
WAV 한 곡도 soundfile로 읽고 PCM으로 변환해 포함했다. GMD와 BRID는 중앙
최대 16초, 칸돔베는 8~24초에서 에너지가 가장 큰 채널을 사용했다. BRID와
칸돔베는 로컬에 보관된 구간을 읽고 기존 로더로 PCM 목록을 검증했다.
모든 자료를 44.1kHz PCM16으로 변환해 드럼 DSP 및 441샘플 특징 계산에
입력했다. GMD의 지정 템포 또는 주석의 박 간격 중앙값과 ±3% 이내이면 적중이다.

| Set / 자료 | Clips / 구간 | Unknown / 보류 | Correct singles / 전체 단일 중 적중 | Pairs with truth / 전체 쌍 중 정답 포함 |
|---|---:|---:|---:|---:|
| GMD | 109 | 55 | 10/12 | 38/42 |
| BRID | 93 | 41 | 20/20 | 31/32 |
| Candombe | 35 | 11 | 1/1 | 23/23 |
| Total / 전체 | 237 | 107 | 31/33 | 92/97 |

Only evaluate two-candidate rows where |fast / slow − 2| < 0.05. Report
correct/offered. The app leaves all 97 unresolved. Guard uses the signal
score only outside [0.15, 0.85]. Agreement also requires the same choice
as nearest to 120 BPM on a log scale. Neither creates a new tempo.

빠른 후보와 느린 후보의 비가 2에서 0.05 미만 차이인 경우만 평가했다.
각 칸은 적중 수/제안 수다. 앱은 97쌍 모두 선택을 보류한다. 보수적 선택은
신호 점수가 0.15 미만 또는 0.85 초과일 때만 제안한다. 일치 조건은 로그
축에서 120 BPM에 가까운 후보와도 같아야 한다. 새 템포를 만들지 않는다.

| Rule / 규칙 | GMD | BRID | Candombe | All / 전체 | Precision / 정밀도 | Held / 보류 |
|---|---:|---:|---:|---:|---:|---:|
| First / 첫 후보 | 13/42 | 21/32 | 22/23 | 56/97 | 57.7% | 0 |
| Nearest 120 / 120 근접 | 37/42 | 29/32 | 23/23 | 89/97 | 91.8% | 0 |
| Signal / 신호 | 28/42 | 24/32 | 23/23 | 75/97 | 77.3% | 0 |
| Guard / 보수적 선택 | 25/33 | 24/31 | 23/23 | 72/87 | 82.8% | 10 |
| Agreement / 일치 | 25/29 | 24/26 | 23/23 | 72/78 | 92.3% | 19 |

Agreement still made six mistakes. Five input pairs lacked the answer,
so ranking alone cannot resolve all errors. Prior accuracy depends on
the tempo mix. These recordings informed earlier DSP work. This is
cross-instrument transfer for the ranker only, with limited styles and
repeated musicians. Keep octave decisions with the musician.

일치 조건에서도 6건이 틀렸다. 입력 후보 자체에 정답이 없는 경우가 5건이라
순위만 바꿔서는 해결할 수 없다. 120 근접 규칙은 자료의 템포 분포에 영향을
받는다. 기존 DSP 연구에 사용한 녹음이며 장르가 한정되고 연주자가 겹친다.
순위 결정기의 악기 간 전이만 평가했다. 배속은 연주자가 결정한다.

## Replay / 재현

Use verified local archives and the same six GuitarSet batches in order.
공식 로컬 압축 파일과 순서대로 정렬한 기타 6개 묶음을 사용한다.

```sh
PYTHONPATH=scripts .venv/bin/python -B research/tempo_octave_transfer.py \
  "$jams" "$zip0" "$zip1" "$zip2" "$zip3" "$zip4" "$zip5" \
  --gmd "$gmd_short" "$gmd_mid" "$gmd_long" "$gmd_midi" \
  --brid "$brid" "$brid_annotations" --candombe "$candombe" "$candombe_annotations"
```
