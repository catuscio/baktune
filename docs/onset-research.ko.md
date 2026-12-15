# 타격과 피킹 시작 시점 비교

이 실험은 로컬에서만 실행한다. 앱의 기본 분석기와 기존 [기타·베이스 평가](verification.md#onset-evaluation)는 그대로 유지했다. 모델이나 음원을 내려받지 않는다.

```sh
uv run --locked scripts/evaluate_onsets.py --synthetic --method dsp
uv run --locked scripts/evaluate_onsets.py --synthetic --method maxflux
uv run --locked scripts/evaluate_onsets.py --synthetic --method maxflux-dsp
```

- `dsp`는 드럼의 `analyze.events`와 현악기의 `core.events.detect`를 사용한다. 현악기의 검출 간격 설정은 기존 평가와 동일하게 100 BPM과 16분음표를 적용한다.
- `maxflux`는 SuperFlux에서 착안한 자체 실험 구현이다. 32ms 창과 2ms 간격으로 구한 로그 크기 스펙트럼에서 6ms 전 이웃 주파수 세 칸의 최댓값을 뺀 뒤 양의 변화량을 합산한다. 공식 구현과의 동등성은 검증하지 않았다.
- `maxflux-dsp`는 위 후보 중 다른 후보가 50ms 이내에 없고 주변 약 25ms 안에 DSP 타격이 하나인 경우에만 그 위치를 사용한다. 가까운 플램이나 롤은 그대로 둔다.
- `model`은 외부에서 미리 계산한 시작 시각을 채점한다. `hybrid`는 그 예측에 같은 DSP 위치 보정을 적용한다. 모델을 호출하는 의존성은 포함하지 않았다.

## 재현 가능한 개발용 측정

각각 3초인 합성 WAV 여섯 개로 macOS arm64에서 각 방법을 별도 프로세스로 한 번 실행했다. 표는 악기별로 합산한 F1이며 각 칸의 순서는 ±5 / ±10 / ±30ms다.

| 방법 | 기타 비브라토 | 베이스 느린 어택 | 스네어 네 종류 | 검출 시간 | 프로세스 최대 RSS |
| --- | --- | --- | --- | ---: | ---: |
| DSP | .667 / .667 / .667 | .000 / .000 / .133 | .769 / .769 / .769 | 26 ms | 150,650,880 B |
| 최대 필터 | .000 / .667 / .667 | .000 / .133 / .133 | .514 / .933 / .933 | 85 ms | 118,947,840 B |
| 최대 필터와 DSP | .667 / .667 / .667 | .000 / .000 / .133 | .876 / .933 / .933 | 110 ms | 146,931,712 B |

스네어에는 플램, 롤, 고스트 노트, 블리드가 포함된다. 베이스는 신호 시작 후 음량이 천천히 커지도록 만들었다. 이때 파일에 기록한 시작과 귀로 듣는 어택은 다를 수 있다. 기존 DSP와 결합해도 이 문제가 남았다. 합성 신호의 점수만으로 기본 분석기를 변경하지 않는다.

## 로컬 데이터로 평가하기

아래와 같은 형식으로 연구 폴더에 `manifest.json`을 만든다. WAV 경로는 이 파일 기준이고 시각은 초 단위다. 한 트랙에는 한 악기와 한 주법을 지정한다. 주법이 섞인 곡은 평가 구간을 별도로 준비하고 같은 원본의 마이크, 발췌본과 증강본에는 같은 `source`를 쓴다. 악기는 `guitar`, `bass`, `kick`, `snare`, `tom`, `hat`, `oh`를 지원한다.

```json
{"tracks":[{"id":"take1","song":"song1","performer":"player1","source":"session1","split":"test","kind":"snare","technique":"roll","wav":"take1.wav","onsets":[0.12,0.19,0.26],"precision_ms":1}]}
```

같은 매니페스트 안에서 곡, 연주자, 원본 ID 또는 WAV 해시가 개발용 `dev`와 평가용 `test`에 모두 등장하면 실행을 거부한다. 변환한 파일의 공통 출처와 모델 학습에 사용한 데이터는 별도로 확인해야 한다.

```sh
uv run --locked scripts/evaluate_onsets.py --manifest /path/to/manifest.json --split test --method dsp
uv run --locked scripts/evaluate_onsets.py --manifest /path/to/manifest.json --split test --method hybrid --predictions /path/to/model.json
```

예측 파일 예시에서 `model_bytes`와 `inference_seconds`는 해당 모델 환경에서 측정해 적는 선택 항목이다. 실제 모델이 검출하지 못한 트랙에는 빈 배열을 사용한다.

```json
{"onsets":{"take1":[0.124,0.195]},"model_bytes":123456,"inference_seconds":0.2}
```

시간순 일대일 매칭을 각 허용 오차마다 다시 수행한다. ±2ms는 그룹 내 모든 정답의 명시된 시간 정밀도가 1ms 이내일 때만 평가한다. `bias_ms`는 검출 시각에서 정답 시각을 뺀 값의 평균이며 양수면 늦게 잡은 것이다. 중앙값과 95백분위는 매칭에 성공한 항목의 절대 오차다. 매칭이 없으면 오차 통계는 비워 둔다. `local_seconds`는 로컬 검출 및 보정 시간으로 모델 추론, 자료 생성, 해시 검사와 채점 시간을 제외한다. 최대 RSS에는 Python 초기화와 합성 자료 준비도 포함된다.

MDB Drums와 사용 허가를 받은 독립 평가 녹음, Basic Pitch와 드럼 모델의 실제 추론 및 청취 검증이 남아 있다. 합성 테스트의 정답을 그대로 전달한 예측 파일은 입력 경로 검사에만 사용했다.

## IDMT 개발용 녹음 재측정

[기존 평가](verification.md#onset-evaluation)와 같은 IDMT 베이스 17개와 기타 3개를 원본 폴더에서 직접 읽었다. 총 438.37초의 녹음에 정답이 각각 948개와 131개 있다. 베이스 튜닝에 쓴 곡이 포함돼 있어 `--idmt`는 개발용으로만 실행된다. 같은 곡에서 이전 결과를 재현하는 검사이며 독립 평가에는 별도로 분리한 매니페스트를 사용한다.

```sh
uv run --locked scripts/evaluate_onsets.py --idmt /path/to/directory --method dsp
uv run --locked scripts/evaluate_onsets.py --idmt /path/to/directory --method maxflux
uv run --locked scripts/evaluate_onsets.py --idmt /path/to/directory --method maxflux-dsp
```

F1은 ±5 / ±10 / ±30ms 순서다. 나머지 수치는 모두 ±30ms에서 측정했다. 오차와 편향의 단위는 ms다.

| 악기와 방법 | F1 | 매칭 | 누락 | 오검출 | 편향 | 절대 오차 중앙값 | 95백분위 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 기타 DSP | .444 / .609 / .812 | 108 | 23 | 27 | +3.48 | 4.63 | 23.90 |
| 기타 최대 필터 | .307 / .701 / .890 | 113 | 18 | 10 | −4.21 | 7.35 | 20.37 |
| 기타 결합 | .472 / .685 / .890 | 113 | 18 | 10 | −0.07 | 4.94 | 21.70 |
| 베이스 DSP | .198 / .372 / .780 | 776 | 172 | 265 | −0.40 | 10.53 | 26.65 |
| 베이스 최대 필터 | .156 / .300 / .621 | 809 | 139 | 848 | +1.96 | 10.84 | 27.38 |
| 베이스 결합 | .161 / .312 / .634 | 826 | 122 | 831 | −1.09 | 10.45 | 27.29 |

기타 3곡에서는 두 방식을 결합하자 ±5ms F1이 소폭 상승했지만, 베이스는 오검출이 세 배 이상으로 늘었다. 현재 기본 DSP를 유지한다. macOS arm64에서 같은 순서로 DSP, 최대 필터, 결합의 검출 시간은 1.258초, 2.093초, 3.378초였고 최대 RSS는 각각 682,426,368 B, 189,693,952 B, 690,077,696 B였다. IDMT의 검출 시간에는 ZIP과 WAV 읽기를 제외했다.

예측 파일을 쓸 때 트랙 ID는 `evaluate_strings.examples`가 반환하는 악기별 순서에 맞춰 `bass-01`부터 `bass-17`, `guitar-01`부터 `guitar-03`까지 부여한다. 자료 구성이 달라지면 순번도 달라지므로 모델 예측을 만들 때와 채점할 때 같은 폴더를 사용한다.
