# Optional bass evidence / 선택형 베이스 검토

Source experiment, [Basic Pitch 0.4.0](https://github.com/spotify/basic-pitch/tree/v0.4.0)
(Apache 2.0, ONNX 2c3c1d14), basic_pitch cf4d788a, bass_pitch f2270158,
[DSP baseline fee28511](bass_attack.md). Bass needs its own explicit activation even
when sharing guitar weights. No training or downloads in this experiment.
선택형 소스 실험이다. 기타 가중치를 공유해도 베이스를 따로 활성화해야 한다.
기존 파일로만 평가했으며 학습·다운로드는 없었다.

Multiply onset by the change in same-pitch activation across two seven-frame
windows. Reject smooth periodic continuations and require a local multiband
rise. Only model coordinates can shift (≤15 ms). One-to-one agreement uses
35 ms. List up to 128 other points more than 90 ms from DSP and prior listed
points. No change to DSP times, edit eligibility or approval.
같은 음높이의 앞뒤 7프레임 활성도 차이에 시작 강도를 곱한다. 주기적으로
이어지는 음을 제외하고 여러 대역의 상승을 확인한다. 모델 쪽만 최대 15ms
조정하고 35ms 안에서 일대일 대응한다. DSP 및 직전 검토 후보와 90ms 넘게
떨어진 위치를 최대 128개 보여준다. DSP 시점·편집 가능 여부·승인은 그대로다.

## Results / 결과

[Existing data and limitations](bass_change.md), 100 BPM finger. FiloBass
uses aligned MIDI, IDMT includes coarse labels. The last 14 FiloBass stems
are a replication subset within 48. Previous experiments used this material.
URMP bowed strings test transfer outside the target style. Controls sample
every eighth case from each [synthetic group](bass_refine.md), starting at one.
기존 자료의 100 BPM 핑거 분석이다. FiloBass는 정렬한 MIDI이고 IDMT에는
성긴 주석이 있다. 48곡 중 마지막 14곡은 재검증용이며 이전 실험에 노출됐다.
URMP는 대상 주법 밖의 활 연주다. 합성 대조군은 그룹별 첫 사례부터 8개 간격이다.

The table counts one-to-one label matches for review points only. F1 (%)
recomputes all matches if a researcher pools DSP and review points. This
hypothetical gain is absent from the actual edit path.
표는 검토 위치만 주석에 일대일 대응한 정답 수다. F1(%)은 연구용으로
DSP와 검토 위치를 합쳐 다시 대응했을 때의 가상 변화다. 편집 경로는 동일하다.

| Set / 자료 | Review / 검토 | TP 5/10/20/30/50 ms | F1 ±5 ms | F1 ±50 ms | CPU s DSP + pack / 초 |
|---|---:|---:|---:|---:|---:|
| FiloBass 48 | 470 | 181/303/399/428/451 | 40.35→40.51 | 88.60→89.05 | 174.88 + 347.52 |
| Last 14 / 마지막 14 | 150 | 53/95/124/134/141 | 37.13→37.29 | 87.27→87.74 | 50.66 + 100.17 |
| IDMT 17 | 5 | 2/3/3/3/4 | 20.22→20.37 | 92.46→92.63 | 1.03 + 6.68 |
| URMP double bass / 더블베이스 2 | 112 | 15/37/65/89/103 | 14.40→17.17 | 33.93→67.47 | 0.60 + 4.77 |
| URMP cello / 첼로 8 | 344 | 37/73/163/222/292 | 9.91→11.20 | 44.75→58.68 | 2.47 + 19.05 |
| Controls / 대조군 619 | 36 | 26/30/33/35/36 | 70.14→70.51 | 87.36→87.93 | 3.56 + 34.92 |
| Fashionbass RR2+3 | 9 | 4/4/4/5/5 | 73.48→73.49 | 96.36→96.37 | 7.93 + 66.61 |

FiloBass review precision at 50 ms was 95.96% (95% percentile interval
93.51–98.05%, NumPy seed 7912, resample 48 stems with replacement 10,000 times).
At 5 ms just 38.51% matched. Pooling would hurt seven stems at 5 ms.
Of 25,248 model points, 673 were neither confirmations nor review points.
The listing cap dropped none across all tests.
FiloBass 검토 정밀도는 50ms에서 95.96%(48곡 복원추출 1만 회, 시드 7912,
95% 구간 93.51–98.05%)지만 5ms에서는 38.51%였다. 합산 시 7곡의 5ms F1이
하락한다. 모델 위치 25,248개 중 673개는 대응·검토에서 제외했다. 전체 시험에서
목록 상한으로 잘린 건 없었다.

At 50 ms, 23,940 of 24,105 corroborated DSP markers matched (99.32%),
including 11,756 of 11,826 edit-eligible ones. Requiring corroboration
would discard 31,444 DSP markers and lose 23,953 matches. IDMT had
600/613 matches among corroborated markers. These are descriptive rates.
50ms에서 모델과 일치한 DSP 마커는 24,105개 중 23,940개(99.32%), 그중
편집 가능 마커는 11,826개 중 11,756개가 주석과 맞았다. 모델 일치를 강제하면
마커 31,444개를 잃고 정답도 23,953개 줄어든다. IDMT 일치 마커의 정답은
600/613이다. 개별 마커의 확률로 해석할 수 없다.

On [Fashionbass RR2+3](bass_attack.md), all 1,620 corroborated markers
matched at 50 ms, but only five of nine additional points matched. All
five hits came from pp and all four misses from mf. This is a small,
repeated sample and reinforces keeping these points out of editing.
Fashionbass RR2+3에서 모델과 일치한 마커 1,620개는 50ms 안에 모두 맞았지만
추가 검토 위치는 9곳 중 5곳만 맞았다. 정답 5개는 pp, 미대응 4개는 mf였다.
반복 샘플의 작은 표본이며 이 위치를 편집에서 제외하는 근거다.

## Reproduce / 재현

Use [local inputs](bass_change.md) and a verified local ONNX file.
CPU includes rereading audio in 56 s cores with up to 1 s context per side.
ONNX Runtime 1.32.0, one thread, session reused. Excludes process launch,
session creation and IPC. App latency may be higher.
기존 자료와 검증한 로컬 ONNX 파일을 사용한다. CPU 합계는 56초 구간
양끝에 최대 1초씩 더 읽는 비용을 포함한다. 단일 스레드 세션을 재사용해
프로세스 시작·세션 생성·통신은 빠져 있다. 앱 대기 시간은 더 길 수 있다.

```sh
export PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1
python research/bass_pack.py "$@" --model "$LOCAL_ONNX" --urmp "$U" --cello "$U" > "$OUT/real.jsonl"
python research/bass_pack.py --synthetic --yr "$YR" --model "$LOCAL_ONNX" > "$OUT/subset.jsonl"
python research/bass_pack.py --fashion "$FASHION" --model "$LOCAL_ONNX" > "$OUT/fashion.jsonl"
python research/bass_pack.py --report "$OUT/real.jsonl" "$OUT/subset.jsonl" "$OUT/fashion.jsonl"
```
