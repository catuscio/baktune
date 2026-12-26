# Bass onset references · 베이스 어택 비교

Local source experiment on the [bass candidate](bass_next.md) based on
`e955d16`. These are previously inspected recordings. No default was selected.
A 50 ms hit measures broad note agreement. The timing labels do not establish
which physical attacks are within 5 ms.

`e955d16` 기반 [베이스 후보](bass_next.md)를 기존에 검토한 녹음으로 비교했다.
기본값을 선택하는 실험은 아니다. 50 ms는 대략적인 음 대응을 보여 준다.
물리적 어택과 5 ms 이내로 일치하는지는 이 주석으로 확정하기 어렵다.

| Corpus / 자료 | Method / 방식 | Markers | F1 ±2 | ±5 | ±10 | ±20 | ±50 ms | P/R ±5 | Δ95% |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| IDMT | BakTune | 1001 | 7.18 | 19.91 | 39.61 | 64.65 | 92.46 | 19.38/20.46 | — |
| IDMT | aubio | 1339 | 6.30 | 13.99 | 26.50 | 48.80 | 79.32 | 11.95/16.88 | +1.51…+10.77 |
| IDMT | librosa | 1860 | 2.64 | 8.12 | 17.66 | 37.04 | 63.18 | 6.13/12.03 | +7.42…+16.96 |
| FiloBass | BakTune | 17128 | 15.74 | 37.45 | 61.66 | 79.68 | 88.58 | 36.33/38.64 | — |
| FiloBass | aubio | 19981 | 16.11 | 38.41 | 62.39 | 74.87 | 83.46 | 34.69/43.03 | −8.19…+6.77 |
| FiloBass | librosa | 19979 | 3.88 | 10.67 | 25.09 | 60.83 | 83.12 | 9.64/11.96 | +19.26…+33.62 |

Percentages use chronological one-to-one matching and pooled counts at each
tolerance. Δ is BakTune minus the reference at ±5 ms in percentage points,
paired percentile bootstrap over takes (4,000 draws, seed 39153). FiloBass
shows higher aubio recall and higher BakTune precision at ±5 ms, with an
inconclusive F1 difference. Repeated players and pieces limit generalization.

각 허용 오차에서 시간 순으로 일대일 대응시켜 합산한 백분율이다. Δ는
±5 ms F1의 박튠과 비교기 간 차이(%p)다. 테이크를 짝지어 4,000회
재표집한 백분위 구간이다(시드 39153). FiloBass ±5 ms에서 aubio는 재현율,
박튠은 정밀도가 높고 F1의 우열은 불확실하다. 반복 연주자와 곡 때문에
일반화에 한계가 있다.

## Labels · 주석

- [Fraunhofer IDMT bass lines](https://www.idmt.fraunhofer.de/en/publications/datasets/bass_lines.html)
  cover 17 electric takes and 948 starts in this run. [The grid audit](bass_next.md)
  found unusually regular label timing. A large increase toward ±50 ms can reflect
  both performance deviations and detector error.
  일렉트릭 베이스 17개 녹음의 948음이다. [격자 검사](bass_next.md)에서 주석
  시각의 규칙성이 컸다. ±50 ms까지 점수가 오르는 데는 연주 편차와
  검출 오차 모두 기여할 수 있다.
- [Riley & Dixon, FiloBass](https://zenodo.org/records/10069709) contributes
  15 separated double-bass stems and 16,106 fully aligned MIDI starts.
  [Sections 2 and 5](https://webspace.eecs.qmul.ac.uk/s.e.dixon/pub/2023/RileyDixon-ISMIR2023.pdf)
  describe manual Melodyne correction, subsequent algorithmic realignment
  using model activations and a 50 ms transcription evaluation.
  분리한 더블베이스 15곡과 정렬 MIDI 16,106음이다. 논문은 Melodyne 결과의
  수동 수정, 모델 활성값에 따른 재정렬과 50 ms 채보 평가를 설명한다.
- [IDMT isolated notes](https://zenodo.org/records/7188892) have playing-style
  labels. The archive directory and enclosed v1.1 guide did not establish
  a per-note attack clock. [CPJKU](https://github.com/CPJKU/onset_db)'s legacy
  Modal archive link returned HTTP 404. [Modal](https://github.com/johnglover/modal)
  lists hand labels but I could not verify separate audio rights and
  sub-10 ms label quality. Neither source entered the scores.
  IDMT 단음 자료는 주법 주석이 있다. 압축 목록과 동봉 설명서에서 각 음의
  어택 시각 기준은 확인하지 못했다. CPJKU의 옛 Modal 링크는 404였다.
  Modal 수동 주석의 10 ms 미만 정확도와 별도 음원 이용 조건을 확인하지
  못해 두 자료를 점수에서 제외했다.

## Reproduction · 재현

Use isolated NumPy 1.26.4, SciPy 1.14.1, soundfile, mido 1.3.3, aubio 0.4.9
and librosa 0.11.0 with the [local inputs](bass_next.md). Each FiloBass folder
contains the ZIP suffix named `tail` and WAV files named by the FIRST, FRESH
and CONFIRM lists respectively. Keep audio local. BakTune uses its native
finger path at 100 BPM without a grid. References use the same WAVs
downmixed by channel mean at native rate, aubio default with 1024/256
window/hop and native delay compensation, librosa onset_detect with default
512 hop. The different hop sizes limit strict timing comparisons. No fitted
offset, tuning, pitch evaluation, model download or listening test.

격리 환경에 위 버전과 [로컬 입력](bass_next.md)을 준비한다. 각 FiloBass 폴더에
ZIP 끝부분 `tail`과 FIRST, FRESH, CONFIRM 목록별 WAV를 둔다. 음원을 외부에
보내지 않는다. 박튠은 격자 없이 100 BPM finger 경로를 썼다. 비교기는 동일
WAV를 채널 평균으로 합치고 원래 표본율을 유지한다. aubio는 기본 방식과
자체 지연 보상에 창 1024, 간격 256을 썼다. librosa onset_detect는 기본 간격
512다. 분석 간격이 달라 정밀 시각 비교에 제약이 있다. 시차 맞춤, 튜닝,
음높이 평가, 모델 다운로드, 청취 실험은 하지 않았다.

```sh
PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1 python -B research/bass_reference.py \
  --idmt "$IDMT_ROOT" --first "$F" --fresh "$FRESH" --confirm "$CONFIRM"
```

## Expanded comparison · 34곡 확장 비교

Append `--holdout "$F8" --retest "$F11"` with [the two additional
directories](bass_release.md) to the preceding command. The table uses
all 34 FiloBass stems and 37,186 positive-velocity note starts. Same
settings, precision and recall at ±5 ms, paired interval as above. The
console output orders F1 at ±2/5/10/20/30/50 ms for both corpora.

앞 명령에 [추가 두 폴더](bass_release.md)의 `--holdout "$F8" --retest "$F11"`을
붙인다. FiloBass 34곡의 양의 벨로시티 시작 37,186개를 썼다. 설정과 ±5ms
정밀도·재현율, 대응 구간은 위와 같다. 두 자료 모두 콘솔에
±2/5/10/20/30/50ms 순으로 F1을 출력한다.

| Method / 방식 | Markers / 수 | ±2 | ±5 | ±10 | ±20 | ±30 | ±50 | P/R ±5 | Δ95% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| BakTune | 39445 | 16.83 | 39.48 | 64.28 | 81.12 | 86.03 | 89.13 | 38.35/40.68 | — |
| aubio | 46880 | 15.25 | 36.34 | 60.35 | 73.66 | 77.24 | 82.87 | 32.58/41.07 | −2.18…+8.47 |
| librosa | 47254 | 3.60 | 9.75 | 22.94 | 58.43 | 77.76 | 82.30 | 8.71/11.07 | +25.10…+33.94 |

BakTune's point estimate at ±5 ms now exceeds aubio's. The paired interval
still includes zero. As a sensitivity check, pair BakTune and aubio within
5 ms and compare the midpoints against labels. Among 13,226 such FiloBass
pairs, 6,503 match at ±5 ms and 12,298 at ±50 ms. For IDMT only 40 pairs
agree, of which 2 and 34 match respectively. This selection strongly
depends on detector timing. The aligned FiloBass MIDI files encode 500,000
microseconds per beat, with 220 ticks per beat for 33 files and 480 for
one. Their 2.27 or 1.04 ms tick spacing measures representation granularity.
Neither agreement nor tick spacing can separate label error from shared
detector bias or a difference between contact and sustained sound.

34곡 합산에서는 박튠의 ±5ms 점수가 aubio보다 높아졌지만 대응 구간에는
여전히 0이 있다. 두 검출기 사이 5ms 이내인 짝의 중간점을 주석과 비교했다.
FiloBass 13,226쌍 중 ±5ms는 6,503개, ±50ms는 12,298개 일치했다.
IDMT는 두 검출기가 일치한 40쌍 중 각각 2개, 34개였다. 검출 방식에 따라
선택되는 짝이 크게 달라진다. 정렬 MIDI의 박당 500,000μs에 대해 33곡은
220틱, 한 곡은 480틱이다. 2.27ms 또는 1.04ms는 표기 해상도다. 두 검출기의
공통 편향, 손가락 접촉과 음 본체의 시차, 주석 오차를 이 자료로 분리할
수 없다. [주기 기반 비교](bass_period.md)도 참고한다.
