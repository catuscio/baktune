# AI 연결 호환성 검사

2026-12-15 · macOS 27.2.1 arm64 · 격리한 임시 홈과 합성 예제

| 대상 | 이번에 확인한 동작 | 남은 확인 |
| --- | --- | --- |
| Codex 0.177.4 | 실제 CLI에서 `mcp get` 후 app-server의 `mcpServerStatus/list`로 BakTune Demo를 찾았다. 임시 스레드의 `mcpServer/tool/call`에서 `demo_decisions`를 호출해 미개봉 상태와 C/A 승인 완료 상태를 각각 읽었다. | 대화 중 모델의 도구 선택, 앱에서 비교 링크 열기, 사용자 승인 후 출력 |
| Claude Code | 실제 CLI의 `claude mcp get baktune`이 임시 홈의 stdio 서버를 Connected로 표시했다. | 이번 빌드에서 대화로 전체 작업 진행 |
| Claude Desktop | 생성된 JSON 설정의 명령으로 Python MCP SDK가 예제 선택을 읽었다. | 실제 앱 재시작, 권한 확인과 대화 |
| ChatGPT Desktop | Swift 시제품을 빌드하고 ZIP을 풀어 SDK로 예제 전용 명령을 실행했다. C/A 선택, 다시 듣기, 해시 변경, 심볼릭 링크, 예상 밖 인수 처리를 확인했다. | 계정별 설치 권한, 앱에서 실제 호출 |
| 웹 | 이번 검사에 포함하지 않았다. | 원격 연결과 로컬 파일 권한 설계 |

Codex에서 모델 요청을 시작하지 않았다. 격리 환경에서 Responses WebSocket 사전 연결은 실패했다. 로컬 도구 호출은 정상 동작했다. 실제 계정 설정과 녹음은 사용하지 않았다.

## 자동 검사

```sh
uv run --locked --extra mcp python -m unittest discover -s tools -p test_client_compat.py
```

기존 `make check`에도 포함된다. 임시 홈에 세 클라이언트 프로필을 생성하고 각 프로필에서 실제 Mac 실행 스크립트를 시작한다. 예제 전용 도구 한 개만 공개되는지, 세 프로필이 같은 C/A를 읽는지 검사한다. 이어서 폴더를 연결한 뒤 기존 명령으로 다시 접속해 한글 파일명의 합성 PCM24 WAV 정보와 기존 선택 보존을 확인한다. 클라이언트 프로그램 없이 Bash와 Python SDK로 실행한다.

Apple Silicon Mac에서는 ChatGPT 시제품도 별도로 확인할 수 있다.

```sh
out=$(tools/chatgpt/build.sh) && uv run --locked --extra mcp python tools/chatgpt/check.py "$out/baktune-demo.zip"
```

실제 앱 검수는 [연결 안내](distribution.ko.md)에 따라 예제 전용 프로필부터 진행한다. 연결 상태, 모델 호출, 사용자가 고른 버전과 출력물이 일치하는지를 각각 기록한다.
