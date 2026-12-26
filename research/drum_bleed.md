# BakTune Drum Bleed 1 / 드럼 블리드 선택 팩

Local experiment, 2026-12-20. This model has no published download.
It is absent from the default app. In the development build on Apple
silicon, macOS 14 or newer, install ONNX Runtime, import the file under
**Settings → Optional analysis packs → Drum Bleed**, then explicitly
choose **Enable**. Select the original `Drum-Bleed-1.zip` or the matching ONNX file. Keep the ZIP and its notice. Import leaves it off. Disable keeps the local file.
Reinstalling a damaged dependency requires enabling the affected uses again.
This feature is unavailable in the public Preview 12 build.

로컬 연구용 모델이다. 기본 앱에 포함하지 않으며 다운로드 주소도 등록하지
않았다. Apple Silicon, macOS 14 이상에서 개발 빌드의 **설정 → 선택 분석 팩**
에서 ONNX Runtime을 설치한 뒤 Drum Bleed의 **가져오기**에서 원본 `Drum-Bleed-1.zip` 또는 일치하는 ONNX 파일을 고른다. 안내문과 원본 ZIP은 보관한다.
**켜기**를 별도로 눌러야 실행한다. **끄기**를 누르면 파일은 남는다.
손상된 종속 파일을 다시 설치하면 관련 모드를 다시 켜야 한다.
공개 Preview 12에서는 쓸 수 없다.

`drum-bleed-1.onnx` · 65,364 bytes · SHA-256
`45aa4a73cdc02907949b619864b26866386fcc36c4b68603579f5f222b365eca`

## Decisions / 판정

The [built-in check](../scripts/core/mic_balance.py) compares seven bands on
unique mono kick, snare and hat mics, with at least two usable roles at
32 kHz or above. It looks for recurring cross-mic transfer. At least four
examples and 60% of eligible solo strikes must agree. At least three must have
no receiver hit within 18 ms. The transfer's interquartile range must be at
most 8 dB. Silence across all seven bands at a probe disqualifies the channel.
Direct independent energy protects simultaneous strikes.

The optional pass needs all three roles at 44.1 or 48 kHz, at least six
remaining markers per role, a supported leakage path and at most 32,768
rows. The [86 input features](../scripts/models/drum_bleed.py) include relative
energy, attack rise, spectral distribution, neighboring time differences,
articulation and confidence. The model emits the maximum of three logits.
A veto requires **all three below −3**. This is a decision score, without
probability calibration. The [transient check](transient.md) uses the same
pre-model context whether the pack ran or skipped.

Only weak, uneditable, unprotected-by-independent-energy markers can be
demoted to detail-only bleed. These remain protected neighbors during
planning. No marker is added, retimed or made editable by the model.
Failure uses built-in analysis and excludes that result from reuse.
[Five-kit and ENST measurements](kit_balance.md) include quiet-hit losses.

기본 판정은 32kHz 이상에서 킥·스네어·하이햇 중 단일 모노 마이크가 있는
역할 두 개 이상을 일곱 대역으로 비교한다. 단독 타격 중 네 번 이상이자
60% 이상에서 다른 마이크로 소리가 반복 전달돼야 한다. 최소 세 번은 받는
쪽에 ±18ms 이내의 자체 타격이 없어야 한다. 전달량의 사분위 범위는
8dB 이하여야 한다. 관측 중 한 번이라도 일곱 대역이 모두 무음이 된
마이크는 제외하고 독립적인 동시 타격을 보호한다.

선택 모델은 44.1/48kHz에서 세 역할이 모두 있고 각 역할당 남은 마커가
6개 이상이며 전체가 32,768개 이하이고 반복 누음 경로가 있을 때만 쓴다.
상대 에너지·상승량·음색·시간차·주법 등 특징 86개를 세 신경망으로 판정해
점수가 모두 −3 미만일 때만 누음 후보로 본다. 점수는 보정된 확률이 아니다.
독립 어택 근거가 없는 편집 불가 약음만 상세 보기로 옮긴다. 이웃 타격 보호를
유지하며 위치와 편집 가능 여부를 바꾸지 않는다. 실패 시 기본 분석으로
돌아가고 실패한 결과를 캐시로 재사용하지 않는다. [실측과 누락](kit_balance.md)을 참고한다.

## Rebuild / 재현

Use the four acoustic banks in [the protocol](kit_balance.md) and the unmodified
MIDI-only GMD ZIP. Its SHA-256 is
`651cbc524ffb891be1a3e46d89dc82a1cecb09a57c748c7b45b844c4841dcc1e`.
Create a new empty HOME, feature directory and output directory. Run the
following locally, once per bank for extraction. Use Python 3.12 and the
locked project stack with mido and soundfile for extraction, a separate
NumPy 1.26.4 and scikit-learn 1.5.2 environment for fitting, then ONNX
1.24.0 in the extraction environment for export. No installation command
or product build invokes these scripts.

```sh
# K and BANK select drs, mul, cro and aasi in four runs.
HOME="$EMPTY_HOME" PYTHONPATH=scripts "$FEATURE_PYTHON" research/drum_bleed_data.py \
  --kit "$K" --samples "$BANK" --more "$EXTRA" --midi "$GMD" --output "$ROWS"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
"$FIT_PYTHON" research/drum_bleed_train.py fit "$ROWS" "$OUT/weights.npz"
"$FEATURE_PYTHON" research/drum_bleed_train.py export "$OUT/weights.npz" "$OUT/drum-bleed-1.onnx"
shasum -a 256 "$OUT/drum-bleed-1.onnx"
```

[Feature extraction](drum_bleed_data.py) uses only official GMD **train**.
The local selectors `dev`, `test` and `reserve` choose 29, 26 and 40
schedules within train. Crocell omits dev. Three variations of the 26
schedules per bank add leakage, gain and saturation, velocity, room
decay and noise, or isolation. The late off-axis veto is disabled only
during feature extraction to obtain the same pre-model features. Targets
use chronological one-to-one matching within ±20 ms by voice. The 23
training shards have the combined input and feature fingerprint
`7b0be244357df8da87f0822ef8d49af1d83c0af615e23a8432eca210ee3ee2e8`.
The training code uses an explicit name allowlist. No validation or
official test schedules, ENST recordings, MDB material or private music enter training.

[Fit and export](drum_bleed_train.py) uses two hidden layers (48, 24),
ReLU, Adam, batch 384, alpha 0.15 and learning rate 0.003. Seeds
1042/2061/94290 use 104,293/76,832/104,293 rows, respectively. The middle
member excludes the room and isolated variations. The final member reverses
shard order. Each reached the 35-epoch budget and emitted a convergence
warning. ONNX opset 17, IR 8. Repeated fits reproduced the same artifact
locally. Compare the SHA-256 before importing. Different math libraries may
change fitted bytes. The NumPy and ONNX decision sets matched on 26,664
validation rows. No waveform or dataset is packaged.

위 순서대로 네 키트별로 특징을 추출한 뒤 격리된 학습 환경에서 한 번 학습하고
ONNX로 내보낸다. 제품 설치나 빌드는 이 코드를 실행하지 않는다. 로컬 구분명
`dev`, `test`, `reserve`는 모두 GMD의 공식 **훈련** 분할에서 각각 29·26·40개를
고른다. Crocell은 첫 묶음을 제외한다. 키트마다 26개를 세 조건으로 변형해
총 23묶음을 만든다. 모델 입력 시점의 특징을 얻기 위해 학습 자료 추출 중에만
후단 판정을 끈다. 정답은 악기별 ±20ms 일대일 대응이다. 공식 검증·시험
분할, ENST, MDB 및 개인 음원은 학습에 쓰지 않았다.

은닉층 48·24의 세 모델 모두 35회 학습 상한에 도달해 미수렴 경고를 냈다.
가운데 모델은 잔향·격리 변형을 제외했고 마지막 모델은 묶음 순서를 뒤집었다.
같은 환경에서 다시 학습해 같은 파일을 얻었고 검증용 26,664행에서 NumPy와
ONNX 판정이 일치했다. 수치 라이브러리에 따라 파일이 달라질 수 있어
가져오기 전 위 해시를 확인한다.

## Attribution / 자료 출처

The following inputs were selected from [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
materials. The experiment re-timed and mixed selected drum strikes to match
MIDI schedules, varied gain, dynamics and leakage, and extracted numerical
features. The pack contains classifier parameters. It includes no sampled
audio, MIDI sequences or performance annotations. The original creators have
not endorsed this experiment.

아래 출처의 타격을 골라 MIDI 시간표에 맞춰 합성하고 음량·강약·누음을
변형해 수치 특징을 추출했다. 팩에는 분류기 파라미터만 들어간다.
원본 오디오·MIDI·연주 주석은 포함하지 않는다. 원 저자가 이 실험을
보증한다는 뜻은 아니다.

- [Groove MIDI Dataset v1.0.0](https://magenta.withgoogle.com/datasets/groove), Google LLC, Jon Gillick et al., *Learning to Groove with Inverse Sequence Transformations*, ICML 2019. MIDI only.
- [DRSKit 1.0](https://github.com/sfzinstruments/DrumGizmo.DRSKit/tree/b01448990a31f722542f1812e56159a97a6a2a82) and [MuldjordKit](https://github.com/sfzinstruments/DrumGizmo.MuldjordKit/tree/fc165714974aa843125ce88597f341b31376e1d5), Lars Muldjord, Bent Bisballe Nyeng and the DrumGizmo team, Jes Eiler (DRS), SFZ adaptations by kinwie.
- [CrocellKit 1.1](https://www.drumgizmo.org/wiki/doku.php?id=kits:crocellkit), DrumGizmo, Crocell and Jacob Olsen of JBOSound.
- [The Aasimonster 2.1](https://www.drumgizmo.org/wiki/doku.php?id=kits:the_aasimonster), DrumGizmo, Deva, DIE and Chaot4 (kit conversion).
