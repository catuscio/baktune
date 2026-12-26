# Live player engine and optional packs / 플레이어 엔진과 선택 팩

2026-12-26 · Local Mac source check. Set `BAKTUNE_TEST_PACKS` to a folder
containing the pinned runtime.zip, small0.onnx and final0.onnx. This test is
opt-in and skips when the folder variable is absent or the OS is unsupported.

로컬 Mac 소스 시험이다. 고정된 세 파일이 있는 폴더를 `BAKTUNE_TEST_PACKS`에
지정한다. 환경 변수가 없거나 지원하지 않는 OS에서는 건너뛴다.

```sh
.venv/bin/python -B -m unittest discover -s scripts -p test_pack_live.py
```

The same desktop worker served 11 analyses of one synthetic four-microphone
project. Importing local files preserved DSP-only cache hits. The next analysis
after enabling Small, Ensemble and Full respectively ran real inference with
the selected mode and no DSP fallback. Each repeat reused its matching result.
Disabling Full restored the DSP result. Re-enabling Small restored its result.
Removing the runtime restored DSP. Project revision stayed unchanged.
The test passed in 7.3 s using a disposable home and separate pack commands.
No network or musician data. This covers transitions between requests,
excluding GUI interaction and changing a pack during inference.

임시 홈에서 동일한 플레이어 엔진 프로세스가 합성 4마이크 프로젝트를
11회 분석했다. 파일만 가져오면 기본 DSP 캐시를 유지했다. Small, Ensemble,
Full을 차례로 활성화하자 다음 분석부터 각각 실제 추론을 실행했다.
각 모드를 반복하면 해당 캐시를 재사용했다. Full을 끄면 DSP, Small을
다시 켜면 Small, 공용 실행 환경을 지우면 DSP 결과로 돌아왔다. 프로젝트
리비전은 유지됐다. 7.3초 만에 통과했다. 네트워크와 개인 자료를 사용하지
않았다. 분석 요청 사이의 전환을 시험했고 화면 조작과 추론 도중의 변경은
시험하지 않았다.
