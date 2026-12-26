# Perceived attack versus onset / 지각 어택과 물리적 시작점

2026-12-20 · Research only / 연구 전용

[Bechtold & Senn (2018)](https://doi.org/10.3389/fpsyg.2018.01692)
measured how 40 listeners aligned nine saxophone tones with a snare
click. PAT is the signed delay from the authors' manually marked
physical onset to perceived synchronization. This is one perceptual
timing task. The study did not assess BakTune edits.

Bechtold와 Senn은 40명이 색소폰 음 9개를 스네어 클릭과 맞춘 결과를
측정했다. PAT는 연구자가 수동 표시한 물리적 시작점부터 동시에 들리는
지점까지의 부호 있는 시간차다. 이 실험은 지각 타이밍을 측정했으며
박튠 편집의 청취 품질은 평가하지 않았다.

## Replay / 재현

Use the authors' [audio](https://doi.org/10.3389/fpsyg.2018.01692.s001)
and [responses](https://doi.org/10.3389/fpsyg.2018.01692.s011).
Figshare records 7122644 through 7122674 in steps of three cover the
11 required files, each under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Save the MP3s as `Audio_1.mp3` through `Audio_10.mp3` using their filename
numbers and the workbook as `Data_Sheet_1.xlsx`. Audio 10 is the click.
Original bytes are hash checked. Match embedded MP3 titles to dynamics
and articulation in Excel. **File numbers differ from tone IDs.**
Only aggregate results are reported. Keep inputs outside Git.

위 Figshare 자료 번호 7122644부터 7122674까지 3씩 증가하는 CC BY 4.0
파일 11개를 사용한다. 원본 파일명 번호로 MP3 10개와 응답표를 위와
같이 저장한다. 10번은 클릭이다. 원본 바이트 해시를 확인하고 MP3 내장
제목을 표의 강약·주법과 연결한다. **파일 번호와 실험 음 번호는 다르다.**
원본은 저장소에서 제외하고 집계만 기록한다.

```sh
# Python project environment + soundfile 0.14.0 / libsndfile 1.2.2
PYTHONPATH=scripts python research/centers.py "$SUPPLEMENTS"
```

The workbook supplies relative delays, without physical sample indices
for the MP3s. To initialize `groove.p_center` (SHA-256 prefix `aee63068`),
skip the first ten 5 ms frames, then take the first of three consecutive
frames above −40 dB relative to peak frame RMS. Measure the positive
energy-rise centroid's delay over 60 ms. Score the predicted **delay**
against the raw mean PAT for each tone, with equal tone weights.
This excludes absolute onset localization and MP3 alignment error from
the direct comparison. Window placement can still change the estimate.

표에는 상대 지연만 있고 MP3의 물리적 시작 샘플은 없다. 5ms 프레임
10개를 건너뛰고 최대 프레임 RMS 대비 −40dB 이상이 세 번 연속 나온
첫 위치를 추정 시작점으로 삼았다. 이후 60ms의 에너지 증가 중심까지
**지연**을 각 음의 원자료 PAT 평균과 같은 가중치로 비교했다. 절대적인
시작점 검출 오차와 MP3 시간 정렬 오차는 직접 측정하지 않았다.
분석 창 위치에 따라 결과가 달라진다.

| Delay / 지연 | Tone MAE / 음별 ms | Bias / 편향 ms | Response MAE / 응답별 ms |
| --- | ---: | ---: | ---: |
| Zero / 시작점 | 50.26 | −50.26 | 51.63 |
| Median of other eight tone means / 나머지 8음 평균값의 중앙값 | 20.84 | +0.12 | 27.62 |
| P-center −40 dB | 17.32 | −11.93 | 26.16 |
| P-center −30 dB | 21.13 | −15.81 | 28.26 |
| P-center −50 dB | 17.00 | −14.57 | 26.68 |

The simple median wins at −30 dB. The soft untongued tone averaged
83.38 ms, beyond the 60 ms window. Its estimate was 35.46 ms at −40 dB.
Initial placement also mattered (ahead 59.21 ms, behind 41.32 ms).
One pitch, nine tones and repeated listeners limit transfer. Keep this
measure out of edit coordinates.

−30dB에서는 단순 중앙값이 더 정확했다. 혀를 쓰지 않은 약음의 평균은
83.38ms로 60ms 창을 넘어섰고 −40dB 추정치는 35.46ms였다. 최초 배치도
영향을 줬다(먼저 59.21ms, 나중 41.32ms). 단일 음높이와 9개 자극에 같은
사람이 반복 응답한 결과이므로 실제 편집 위치에는 적용하지 않는다.

## Listening validation still needed / 블라인드 청취 검증 과제

[ODAQ](https://github.com/Fraunhofer-IIS/ODAQ) supplies MUSHRA scores
from 26 screened listeners for 240 processed signals. Its
[paper](https://arxiv.org/abs/2401.00197) specifies licenses in the
[package](https://zenodo.org/records/10405774). Check the individual
terms before reuse. Coding and separation artifacts can serve as training
controls. They do not label join quality. No ODAQ audio was downloaded.
For small join defects use a randomized hidden reference following
[ITU-R BS.1116](https://www.itu.int/rec/R-REC-BS.1116-3-201502-I)
with unchanged timing. Test groove preference separately with matched
levels, blinded condition labels and counterbalanced order.

ODAQ는 선별한 청취자 26명이 처리 신호 240개를 평가한 MUSHRA 자료다.
개별 사용 조건은 배포본에서 확인해야 한다. 코딩·분리 왜곡은 청취
훈련에 활용 가능하나 접합 품질의 정답은 아니다. ODAQ 음원은 받지
않았다. 미세 접합 결함은 시간을 유지한 채 ITU-R BS.1116 방식의
숨은 기준음을 무작위 배치해 비교하고, 그루브 선호도는 음량을 맞추고
조건을 가린 뒤 순서를 균형 있게 나눠 따로 평가할 필요가 있다.
