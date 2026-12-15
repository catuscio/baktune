# Mac 배포와 AI 연결 검증

[통합 플러그인 설치](free-preview.ko.md) · [MCP 도구](local-mcp.md)

Preview 2부터 Finder에는 BakTune.app 하나만 표시한다. 설정은 Swift와 WKWebView, 비교 플레이어는 내부 Player 실행 파일로 제공한다. 연결 시 기록한 실행 파일의 경로와 SHA-256을 확인하고, MCP가 연 플레이어가 준비되면 응답한다. 폴더 모드는 WAV 스캔까지 기다린다. 임시 서명은 제작자 인증을 제공하지 않는다.

## 로컬 패키지 재현

깨끗한 main에서 아래 명령을 실행한다. 검사는 사용자 프로필과 분리한 임시 홈과 합성 음원을 쓴다.

```bash
out=$(tools/mac/free-preview.sh | tail -1)
tools/mac/check-connect.sh "$out/BakTune/BakTune.app"
tools/mac/check-install.sh "$out/BakTune/BakTune.app"
```

ZIP 검사기는 단일 앱 경로, 임시 서명, 아키텍처, 소스 커밋과 파일 일치, 개인 녹음과 비밀 키 등 금지된 확장자를 검사한다. 공개 전에는 민감한 정보가 없는지 별도로 검토한다.

배포 담당자만 [Apple 공증 안내](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)를 확인한 뒤 키체인에 준비된 Developer ID Application 이름을 `BAKTUNE_SIGN_ID`, notarytool 프로필 이름을 `BAKTUNE_NOTARY_PROFILE`에 지정한다. **release.sh의 마지막 인자에 `--notarize`를 추가하면 Apple에 ZIP을 전송한다.** 이 경로는 uv와 Player, 플러그인에 서명하고 제출 상태가 Accepted일 때만 티켓을 부착한다. 검증과 Gatekeeper 평가를 거쳐 최종 ZIP을 다시 만든다. 이 Mac에서 유효한 코드 서명 신원이 0개여서 실제 제출은 하지 않았다. 공증판은 별도 Mac에 다운로드한 뒤 네트워크가 끊긴 상태에서도 플러그인이 열리는지 확인한다.

### ChatGPT Desktop 실험

[플러그인 형식](https://developers.openai.com/plugins/build/plugins)에 따라 로컬 실행 파일과 스킬을 묶었다. [Desktop 전용 제출 절차](https://developers.openai.com/plugins/deploy/desktop-only)의 조직 승인과 [계정별 제공 조건](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)을 확인하기 전에는 설치 도우미에 노출하지 않는다. 일반 웹 대화에서는 로컬 실행 파일을 호출할 수 있다고 가정하지 않는다.

```bash
tools/chatgpt/build.sh
.venv/bin/python tools/chatgpt/check.py ../BakTune-plugin.XXXXXXXX/baktune-demo.zip
```

Apple silicon용 Swift 프로세스는 `demo_decisions` 하나만 제공한다. Paper Lanterns의 고정된 예제 선택만 읽는다. 경로 인자, 심볼릭 링크, 다른 오디오 해시로 기록한 선택을 거부하는지 검사한다. 빈 상태, C/A 선택, 다시 듣기도 검사한다. 설치나 제출은 수행하지 않는다.

### 웹 실험

`python tools/portable_demo.py BakTune.html`로 합성 예제만 포함된 단일 HTML을 만든다. 두 구간의 총 열 개 오디오 레이어 SHA-256을 대조했다. 약 8.3MB 파일을 로컬 HTTP에서 열어 1–2마디의 재생 상태, C 전환, 3–4마디 이동을 확인했다. 음질이나 호스팅 서비스 내부 재생 검증은 별개다.

| 서비스 | 합성 WAV 입력 | 코드 실행 | HTML 다운로드 | 서비스 내 재생 |
| --- | --- | --- | --- | --- |
| [Claude 웹](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude) | 미확인 | 미확인 | 미확인 | 미확인 |
| [ChatGPT 웹](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) | 미확인 | 미확인 | 미확인 | 미확인 |

허용된 시험 계정에서만 짧은 합성 WAV를 입력한다. 코드로 길이와 해시를 계산해 로컬 결과와 대조하고, HTML 다운로드 후 해시, 서비스 내 재생 여부와 제한 문구를 각각 기록한다. 실녹음이나 사용자 설정은 올리지 않는다. 이 검사에는 원격 MCP 서버가 필요하지 않다.

## 첫 사용성 시험 기록지

개발 경험이 없는 뮤지션 5명에게 동일한 합성 테스트 곡과 공증된 빌드를 제공한다. 진행자는 손을 대거나 순서를 알려주지 않는다. 설치, 예제 비교, 곡에서 버전 선택, 종료 후 재개, 승인본 출력까지 스스로 마친 사람이 **4명 이상**이어야 통과다. 다운로드 대기와 직접 조작 시간을 따로 잰다. 재생 중인 버전을 승인으로 착각한 시점, 원본이 바뀌었다고 느낀 지점과 첫 막힘을 기록한다.

| 익명 ID | Mac / AI 앱 버전 | 다운로드 / 조작 시간 | 설치 / 비교 / 선택 / 재개 / 출력 | 막힌 지점과 오해 | 도움 없이 완료 |
| --- | --- | --- | --- | --- | --- |
| 01 | | | | | |
| 02 | | | | | |
| 03 | | | | | |
| 04 | | | | | |
| 05 | | | | | |

아직 진행하지 않은 시험이다. 출시 전에는 별도로 네트워크 중단, 앱 업데이트 후 재개, 제거 후 프로젝트와 출력 파일 보존도 확인한다.

## 플러그인 설정 화면 검증

데스크톱 의존성이 준비된 Mac에서는 `tools/mac/build.sh`가 별도 Vite 설정으로 Astryx Neutral 설치 화면을 빌드한다. 결과는 설치 도우미 안에 포함된다. 화면은 외부 웹 서버 없이 동작하며 설치 시 필요한 엔진 다운로드만 별도다. 빌드에는 Node와 Vite가 필요하다.

```bash
out="$(tools/mac/build.sh | tail -1)"
HOME="$(mktemp -d)" "$out/BakTune.app/Contents/MacOS/BakTune" --probe-only
```

macOS WKWebView에서 폭 820px로 작업 5개, 앱 3개, 언어와 테마 전환, 재시도, 제거 화면, 버튼 위치를 확인했다. 이 모드는 설치 요청을 거부해 재시도 화면을 검사하고 임시 PNG 경로를 출력한다. 캡처를 검수해 밝은 테마의 버튼과 선택 표시 대비를 수정했다. 실제 폴더 선택과 최종 확인은 macOS 기본 창을 사용하며 이 자동 시험에서는 누르지 않는다.

중단 요청은 현재 다운로드나 점검이 끝나면 설정 반영 전에 확인한다. 임시 홈에서 중단 코드 75와 설정 미생성을 확인했다. 이미 설정을 반영하는 중이라면 완료될 수 있고, 제거 도중에는 중단 버튼을 제공하지 않는다.
