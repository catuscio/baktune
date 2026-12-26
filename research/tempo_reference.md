# Independent DSP tempo checks / 독립 DSP 템포 비교

2026-12-20 · Local source experiment on GuitarSet 1.1.0. No new product
dependencies or neural inference. Use the [same ordered microphones and
annotations](pulse_next.md) as the engine study. Batch 2 is the identical
60-take sample from the [local model comparison](pack_comparison.md).
The 180-take total includes those 60 and previously examined development
recordings. These takes share musicians, material and a metronomic grid.

소스 단계의 실험으로 제품 의존성을 추가하지 않았고 신경망도 실행하지 않았다.
GuitarSet 1.1.0의 공식 마이크 ZIP 순서와 주석을 검증했다. 2번 묶음은 모델 시험과
동일한 121~180번이다. 전체 180곡은 이 60곡과 이미 개발에 활용한 녹음을 포함한다.
연주자와 곡이 겹치며 메트로놈에 맞춘 연주다.

- [aubio 0.4.9](https://aubio.org/) follows the
  [official extraction demo](https://github.com/aubio/aubio/blob/master/python/demos/demo_bpm_extract.py)
  with specdiff, 1024/512 frames and median instantaneous BPM. Final blocks
  are zero-padded. / 공식 예제의 specdiff 방식으로 순간 BPM의 중앙값을 사용했다.
- [librosa 0.11.0](https://librosa.org/doc/0.11.0/generated/librosa.beat.beat_track.html)
  uses the Ellis dynamic programming tracker with default parameters at
  native 44.1 kHz. / 원본 44.1kHz에서 Ellis 동적 계획법의 기본 설정을 사용했다.

Both start independently on each clip and receive identical mono PCM.
Center uses at most the middle 16 seconds with the same sample bounds as
the packs. Whole means the complete file for external trackers. BakTune
uses up to three 16-second passages on the original file. Beat F1 pools
one-to-one chronological matches at ±70 ms against JAMS beat positions
within the input window. BakTune DSP does not output a dense beat stream.

두 추적기 모두 같은 모노 PCM을 받아 구간마다 새로 시작한다. 가운데 구간은 팩과
동일한 최대 16초다. 원본 파일에서는 외부 추적기가 전체를 읽고 BakTune은 16초씩
최대 세 구간을 읽는다. 박 F1은 해당 구간의 JAMS 주석과 ±70ms 안에서 시간순
일대일 대응한 합산값이다. BakTune DSP는 연속적인 박 마커를 출력하지 않는다.

## Results / 결과

Strict accepts a BPM within ±3% of the annotated value. Octave also
accepts half and double. Both external tools returned one tempo on every
input. The two numbers in each cell refer to batch 2 and all three batches.
엄격 기준은 주석의 ±3%이며 배속 허용 시 절반과 두 배도 포함한다.
두 외부 도구는 항상 한 개를 출력했다. 각 칸은 60곡과 180곡 순이다.

| Tracker / 추적기 | Strict / 엄격 | Octave / 배속 허용 | Beat F1 / 박 |
| --- | ---: | ---: | ---: |
| aubio center | 27 / 87 | 32 / 105 | 42.73% / 42.83% |
| librosa center | 27 / 87 | 31 / 102 | 45.69% / 48.74% |
| aubio whole | 30 / 93 | 35 / 110 | 40.21% / 40.41% |
| librosa whole | 30 / 105 | 37 / 122 | 47.09% / 50.08% |

BakTune leaves paired BPMs open. Each cell below counts correct/returned
sets. No additional set passed solely from octave tolerance. Candidate-set
coverage cannot establish single-answer accuracy.
BakTune의 두 후보는 선택을 보류한 상태다. 아래는 정답 포함 건수/제안 수다.
배속 허용으로 추가 적중한 제안은 없다. 두 후보의 적중을 단일 정답률로 볼 수 없다.

| Input / 입력 | Single / 단일 | Pair / 두 후보 | Unknown / 미상 |
| --- | ---: | ---: | ---: |
| Center 60 | 1/1 | 36/37 | 22 |
| Center 180 | 1/1 | 111/113 | 66 |
| Original 60 | 1/1 | 35/36 | 23 |
| Original 180 | 1/1 | 107/108 | 71 |

The [subdivision audit](pulse_divisions.md) adds eight correct pairs
to each 180-take span versus the prior comb. The first listing alone
hit 23/38 centered and 25/37 original on batch 2, 75/114 and 77/109 overall.
Other takes had no answer. A position in a list never authorizes a grid.
The external trackers were unchanged.

[세부박 실험](pulse_divisions.md)에서 기존 결합 대비 180곡의 각 조건에
정답 쌍 8개가 추가됐다. 첫 값만 채점하면 2번 묶음의 중앙 23/38, 원본
25/37이고 전체는 75/114와 77/109였다. 나머지는 보류했다. 첫 값도 자동
선택하지 않는다. 외부 추적기는 동일하다.

On the same 60 centered inputs, previously measured raw Small and Full
tempos hit 40 and 38 times. Their public summaries each retained a single
suggestion on just one take. See [pack evidence](pack_comparison.md).
동일한 가운데 구간 60개에서 이전에 측정한 Small과 Full의 원시 BPM 적중은
40건과 38건이었다. 실제 단일 추천은 각 1건이었다.

## Reliability / 신뢰도

As a post hoc check, keep aubio only when it falls within 3% of librosa.
This yielded 16/27 correct on batch 2 for both spans, 52/81 centered
and 63/88 whole overall. Centered estimates near 2/3 or 3/2 of target
accounted for 15 aubio and 23 librosa errors across 180 clips. Agreement
alone is unsafe for automatic tempo selection. Future paired trials
should evaluate competing triple subdivisions and longer context with
separate reporting of wrong single suggestions and abstentions.

사후 분석으로 두 결과가 librosa 기준 3% 이내일 때만 aubio를 남겼다.
60곡의 두 조건 모두 16/27, 전체 가운데 52/81, 전체 원본 63/88이었다.
가운데 구간에서 정답의 2/3 또는 3/2로 오인한 수는 각각 15건과 23건이었다.
두 추적기의 일치만으로 자동 선택하기 어렵다. 셋잇단음과 긴 구간을 추가로
비교할 때도 잘못된 단일 추천과 보류를 따로 집계해야 한다.

Two runs preserved all tempo totals. DSP and librosa output fingerprints
matched. Whole-file aubio fingerprints differed in batches 1 and 2.
The first run had one extra matched beat on batch 2 (40.24% and 40.42%
overall). The table reports the repeat with one OpenBLAS thread.
두 번의 BPM 집계는 같았다. DSP와 librosa의 출력 지문도 일치했다. aubio의
전체 파일 지문은 1·2번 묶음에서 달랐다. 첫 실행에서 2번 묶음의 박 한 개가 더
맞았다(40.24%, 전체 40.42%). 표는 OpenBLAS 한 스레드로 재실행한 값이다.

## Reproduction / 재현

macOS arm64, CPython 3.12.13. Supply the official mono ZIP three times or
the matching three local 60-member subsets. The legacy aubio build on this
Mac required downgrading its C callback pointer warning from a compile
error. Use only an isolated research environment.
공식 ZIP을 세 번 지정하거나 동일 순서의 60곡씩 나눈 ZIP 세 개를 사용한다.
이 Mac에서는 구버전 aubio 빌드 시 C 콜백 포인터 오류를 경고로 완화했다.
연구용 격리 환경에서만 실행한다.

```sh
envdir=$(mktemp -d)
uv venv --python .venv/bin/python --no-project "$envdir"
py="$envdir/bin/python"
uv pip install --python "$py" numpy==1.26.4 'setuptools<80' wheel
CFLAGS=-Wno-error=incompatible-function-pointer-types uv pip install \
  --python "$py" --no-build-isolation --no-deps aubio==0.4.9
uv pip install --python "$py" librosa==0.11.0 numpy==1.26.4 \
  numba==0.60.0 scipy==1.14.1 scikit-learn==1.5.2
export PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1
"$py" research/tempo_reference.py "$jams" "$mono" "$mono" "$mono"
.venv/bin/python research/tempo_reference.py "$jams" "$mono" "$mono" "$mono" --engine
```
