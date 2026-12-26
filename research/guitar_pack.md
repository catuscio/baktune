# Guitar corroboration / 기타 교차 근거

[Sources and matching](guitar_refine.md) · [IDMT](strings_transfer.md) · [Basic Pitch](https://github.com/spotify/basic-pitch/tree/v0.4.0)

Native rate DSP d8ff03ba, Basic Pitch 2c3c1d14, ORT 1.32.0 CPU 50cdf7af (SHA-256 prefixes).
The original adapter (0a4f2901) and two-head adapter (cf4d788a) gave identical onset lists
on 703 recordings, with 297.3 and 297.4 cumulative seconds in a reused session.
The subset requires matching DSP within 35 ms, then a five-frame mean ≥.5 and rise ≥.2
on the strongest onset pitch, excluding padded futures. Counts are descriptive.
Precision conditions on existing one-to-one DSP matches. Training overlap is possible.

기존 어댑터와 두 출력 동시 추론의 시작점은 703개 녹음 전부 동일했다. 35ms 내 DSP와
연결된 모델 시작점 중 가장 강한 음높이의 후속 5프레임 평균 ≥.5, 상승 ≥.2만 집계한다.
끝 패딩은 제외한다. 기존 DSP 일대일 대응의 부분집합별 정밀도이며 확률이나 검출 성능
향상을 뜻하지 않는다. 모델 학습 자료와 겹칠 수 있다.

| Set / 자료 | DSP | Supported / 일치 | ±5/10/30 ms % | Sustained / 지속 | ±5/10/30 ms % |
|---|---:|---:|---|---:|---|
| GuitarSet 360 |37594|31789|23.21/68.15/89.91|23150|26.78/76.27/95.47|
| AG 16 |654|609|95.73/97.70/97.87|513|97.08/99.22/99.22|
| AG 319 |14810|13416|97.26/97.84/98.02|11959|98.86/99.46/99.62|
| IDMT 8 |772|706|82.15/91.78/96.88|606|87.29/95.71/99.01|

Filtering would lose 6,480 supported GuitarSet matches at 30 ms. IDMT improved in
4/8 files there, tied in three and regressed in one. A second phase (+128 samples)
and pitch consensus gave just 7 extra ±30 ms matches for 100 added AG319 markers.
Neither filtering nor extra markers ship. A disposable home tested the real worker,
model off/on/off, cold and cached. DSP results and source bytes held across three
FLOAT WAV copies including a 67.2 s IDMT excerpt (56 s cores plus context).
DSP/support/sustained counts were 118/99/90, 18/18/18 and 236/208/195.

지속 조건으로 걸러내면 GuitarSet 30ms 정답 6,480개를 잃는다. IDMT는 같은 기준에서
4곡 개선, 3곡 동률, 1곡 하락했다. 128샘플 이동 추론과 음높이 합의로 AG319에 100개를
추가해도 30ms 정답은 7개 늘었다. 두 방법 모두 실제 후보를 추가하거나 제외하지 않는다.
격리 환경에서 실제 워커로 3개 FLOAT 사본을 꺼짐·켜짐·꺼짐 순서로 처음과 캐시에서
검증했다. 67.2초 분할 입력을 포함해 DSP 결과와 원본 바이트가 유지됐다.

Local verified packs only / 검증된 로컬 runtime.zip, nmp.onnx만 사용

```sh
d=$(mktemp -d)
HOME="$d" TMPDIR="$d" PYTHONPATH="$SOURCE/scripts:$RESEARCH_DEPS" python -B research/guitar_pack.py "$GS" "$ANN" "$AG" "$PACKS" --idmt "$IDMT_ROOT" --augment
```
