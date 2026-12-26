# Listening cues from a kit / 드럼 강세 청취 제안

Source experiment, 2026-12-20. Use [Groove MIDI](groove_transfer.md),
the three [GuitarSet microphone batches](pulse_next.md) and the
[IDMT cache](strings_transfer.md). No neural inference.
소스 실험이며 위 자료와 기존 캐시를 사용했다. 신경망 추론은 사용하지 않았다.

```sh
export PYTHONPATH=scripts
python research/downbeat_next.py --gmd "$midi_zip" --annotations "$jams" \
  --guitarset "$mono_zip" "$mono_zip" "$mono_zip" --idmt "$idmt"
python research/downbeat_next_stress.py
python research/downbeat_next_guitar.py "$jams" "$mono_zip" "$mono_zip"
```

One kick and snare channel per passage supply independent evidence.
Repeated kick emphasis and complementary snare placement must support a
unique 3- or 4-beat cycle. Equal kicks on 1 and 3, ambiguous BPM or
conflicting cycles cannot establish a kit cue. The result is an observed
kick for review. Only the musician can place the grid.

구간당 킥·스네어 한 채널씩 사용했다. 반복되는 킥 강세와 스네어 위치가 한 가지
3박 또는 4박 주기를 뒷받침해야 한다. 1·3박 킥 강도가 같거나 BPM이 모호하거나
구간별 주기가 충돌하면 킷 기준으로 첫 박을 정할 수 없다. 실제 타격을 들어 보도록
제안하며 그리드는 연주자가 결정한다.

For all Groove 3/4 and 4/4 beat performances use seconds 0–16 plus a random
120–820 ms shift. A hit requires the correct meter and a cue within 70 ms
of the shifted nominal MIDI bar grid. This proxy assumes the original
MIDI grid starts on one. The older single-channel rule yielded no cues.
The test split has no 3/4 examples. Synthetic WAVs use two decaying tones
on the same schedules and run the actual onset detector. No live kit audio
was evaluated.

Groove의 3·4박 연주 첫 16초에 임의로 120~820ms를 더했다. 원래 MIDI 시각
0이 첫 박이라는 가정 아래 이동한 그리드와 70ms 이내이며 박자도 맞아야 적중이다.
기존 단일 채널 방식은 모두 보류했다. 시험 세트에는 3박자가 없다. 합성 WAV는
같은 시간표에 감쇠음을 배치하고 실제 검출기를 사용했다. 실제 드럼 녹음은 평가하지 않았다.

| Input / 입력 | Takes / 곡 | Offered / 제안 | Correct / 적중 |
| --- | ---: | ---: | ---: |
| MIDI train, known BPM / 학습 구간 | 372 | 55 | 51 |
| MIDI validation, known BPM / 검증 | 47 | 7 | 7 |
| MIDI test, known BPM / 시험 | 77 | 24 | 24 |
| WAV test, known BPM / 지정 템포 | 77 | 17 | 16 |
| WAV test, estimated BPM / 추정 템포 | 77 | 3 | 3 |

One WAV cue missed by 70.445 ms from the target. End to end, 17/18 single
tempos were correct within 3%, 32 were ambiguous and 27 unknown. The miss
was 190 → 95 BPM. No cue followed it. These counts measure a listening
diagnostic, not the ability to infer intent.

합성 WAV 한 건은 기준과 70.445ms 차이가 났다. 전체 경로에서 단일 추천 18건
중 17건이 ±3% 안에 들었고 32건은 모호, 27건은 미상이었다. 190을 95 BPM으로
추천한 한 건에는 강세 제안이 없었다. 연주 의도까지 검증한 것은 아니다.

In 100 synthetic trials per meter, pickups, fills and separated aligned
passages each passed 200/200. Swapped roles, sparse kicks, displaced snares,
half-time snares, conflicting phases and ambiguous tempo pairs gave no cues.
Rotating the entire kit by one beat against a hidden grid fooled all 200.
With no independent anchor, that rotation sounds like a valid shifted bar.

각 박자별 100회씩 검사했다. 못갖춘마디·필인·떨어진 동일 위상 구간은 각각
200/200 적중했다. 역할 교환·희소 킥·약박 또는 하프타임 스네어·위상 충돌·두 템포
후보에서는 모두 보류했다. 외부 기준 없이 킷 전체를 한 박 돌리면 200건 모두
돌아간 강세를 제안했다. 별도 기준 없이는 마디 시작이 달라진 경우와 구분하기 어렵다.

No cue appeared on 180 GuitarSet and eight IDMT guitar recordings even
with known BPM. A separate experiment on the first 120 GuitarSet WAVs
combined spectral rise with short or multi-scale spectral change. It scored
3/22 and 11/27 offered cues respectively against JAMS downbeats. Both stay
out of the engine. IDMT lacks an independent bar reference in this audit.

GuitarSet 180곡과 IDMT 기타 8곡은 BPM을 알려 줘도 모두 보류했다. GuitarSet
첫 120곡의 스펙트럼 상승과 단기 또는 다중 구간 변화량을 결합한 별도 시험에서는
JAMS 첫 박 기준 각각 3/22, 11/27 적중에 그쳐 둘 다 엔진 적용을 보류했다.
이번 IDMT 평가에는 별도의 마디 기준이 없다.

## Harmonic consensus / 화성 변화 일치도

We tested a stricter oracle on all 360 [GuitarSet microphones](pulse_divisions.md).
[Davies and Plumbley](https://www.eurasip.org/Proceedings/Eusipco/Eusipco2006/papers/1568981125.pdf)
and [Durand et al.](https://perso.telecom-paristech.fr/grichard/Publications/2015-durand-icassp.pdf)
motivate combining harmonic novelty and accent cues. We gave the diagnostic
both exact tempo and a four-beat cycle. It folds spectral changes over
one, two and four beats by relative phase with a 50 ms Gaussian kernel,
preserving absolute timestamps across passages. A cue must hit a JAMS
bar start within 70 ms. All results here are exploratory.

위 연구를 참고해 GuitarSet 360곡에 정확한 BPM과 4박 주기를 알려 준 뒤
화성 변화와 강세를 비교했다. 1·2·4박 폭의 스펙트럼 변화를 50ms 가우스
커널로 같은 마디 위상에 모았다. 구간별 절대 시각을 유지하고 JAMS 첫 박과
70ms 이내인 경우만 적중으로 셌다. 전체 노출 후 탐색 결과다.

| Additional requirement / 추가 조건 | Correct / offered · 적중 / 제시 |
| --- | ---: |
| Strongest harmonic boundary / 가장 큰 화성 변화 | 120/360 |
| Both halves agree / 전후반 일치 | 67/130 |
| >1.25× runner-up / 차순위의 1.25배 초과 | 41/74 |
| Broadband and low flux plus all three scales agree / 전체·저역 변화와 세 폭 모두 일치 | 9/19 |

The last restriction removed many valid cues. Even the known cycle
admits a beat rotation when the most consistent chord change anticipates
bar one. The earlier short and multiscale probes scored 15/63 and 41/85
on this larger set. No guitar cue rule was promoted.

정확한 주기에서도 가장 일정한 코드 변화가 첫 박보다 앞서면 마디 위치를
오인한다. 마지막 조건은 유효한 제안도 많이 제거했다. 기존 짧은 구간과
여러 폭의 검사는 360곡에서 각각 15/63과 41/85였다. 기타 첫 박 제안에
이 규칙을 반영하지 않았다.

```sh
PYTHONPATH=scripts python research/downbeat_next_guitar.py "$jams" "$mono" "$mono" "$mono" "$mono" "$mono" "$mono"
```
