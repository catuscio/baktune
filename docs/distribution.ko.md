# Mac 배포와 AI 연결 검증

**공개 배포 전 로컬 미리보기**다. Mac에서 엔진과 도구가 실행되는 것까지 확인했다. 실제 AI 대화, Apple 공증, 비개발자 시험은 아직 통과로 표시하지 않는다.

## 뮤지션이 시작하는 순서

1. 두 앱을 같은 폴더에 둔다. **BakTune**에서 **예제 들어보기**를 열면 설치나 로그인 전에 A/B/C를 비교할 수 있다. 비교 중인 버전과 선택한 버전이 같은지 확인한다.
2. 내 파일을 쓰려면 작업을 저장하고 박튠과 연결할 AI 앱을 종료한다. **BakTune Connect**에서 **AI 없이 오디오 엔진 준비** 또는 **설치 또는 녹음 폴더 변경**을 고른다. 첫 설치는 약 55MB를 내려받는다. 500MB 이상의 여유 공간을 권장한다. 네트워크를 복구한 뒤 **다시 시도**를 누를 수 있다.
3. AI와 작업한다면 앱을 고르고 해당 곡의 WAV만 든 폴더를 지정한다. 목록의 ‘설치 감지’는 기본 설치 경로를 확인했다는 뜻이다. 별도 설치 경로라면 직접 고를 수 있다. **모든 기존 박튠 연결이 같은 폴더와 하위 폴더에 접근한다.** 분석은 Mac에서 하고 파일명, 측정값, 선택 정보가 AI 제공사로 전달될 수 있다. 실제 녹음을 연결하기 전에는 **예제 선택만 AI에 연결**을 쓸 수 있다.
4. AI 앱을 다시 열어 “박튠으로 녹음 목록만 확인해 줘. 아직 편집하지 마”라고 요청한다. 실제 도구 호출 결과가 표시되는지 확인한다. 예제 전용이면 “박튠 demo_decisions로 예제에서 내가 고른 두 버전을 알려 줘”라고 요청한다. 설정 저장만으로 연결 성공을 판단하지 않는다.
5. 업데이트는 새 앱 두 개를 준비하고 새 Connect에서 **이 버전으로 업데이트**를 선택한다. 녹음 폴더가 이동했다면 폴더를 다시 선택한다. 업데이트 후 기존 프로젝트를 다시 열고 선택을 대조한다. 음원과 작업물을 백업한 뒤에만 휴지통을 비운다.
6. 제거할 때는 **박튠 연결 및 설치 파일 제거**를 먼저 실행하고 두 앱을 휴지통으로 옮긴다. 녹음, 프로젝트, 비교본, 설정 백업, 직접 수정한 스킬은 남는다. 백업에 개인 인증 정보가 포함될 수 있으므로 공유하지 않는다. [경로와 복구 안내](local-mcp.md)를 참고한다.

## 실제로 확인한 범위

macOS 27.2.1 arm64에서 개발 도구가 설치된 Mac과 비어 있는 임시 홈을 사용했다. 기존 계정과 실제 녹음은 사용하지 않았다.

| 대상 | 통과한 검사 | 남은 검사 |
| --- | --- | --- |
| 설치 도우미 | AppleScript 컴파일, 로컬 서명 확인, 오프라인 첫 실패와 불완전 설치 정리, 온라인 재시도, AI 없는 준비, 예제, 세 설정 파일 생성, 오프라인 업데이트, 제거, 작업 보존 | 개발 도구가 없는 다른 Mac에서 버튼을 눌러 진행 표시와 취소, 재시도 확인 |
| Claude Desktop | 임시 JSON 설치와 제거, 독립 MCP SDK로 inventory와 demo_decisions 호출 | [로컬 MCP](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)를 첫 대화로 검증. 합성 WAV 목록과 비교 링크를 실제 앱에서 열기 |
| Codex, Claude Code | 임시 TOML 및 JSON 설정, 스킬 변경 보존, 설정 충돌 시 이전 값 복원 | 두 앱을 번갈아 열어 동일한 선택과 분석을 재사용하고 내보내기 |
| ChatGPT Desktop | 예제 전용 플러그인 ZIP, 공개 스키마 두 개 대조, 압축 해제 후 MCP SDK 실제 호출 | 대상 계정의 설치 자격, 실제 로컬 대화, 권한 승인 및 호출 확인 |

처음 엔진만 준비한 직후 `du -sh`로 잰 설치 경로는 약 142MiB, 관리형 Python은 55MiB, uv 캐시는 119MiB였다. 앱 두 개, 휴지통의 이전 버전, 사용자 프로젝트는 별도다. APFS의 파일 공유 때문에 항목 합계가 실제 추가 사용량과 다를 수 있다. 설치 안내의 다운로드 크기는 큰 파일 다섯 개 합계 47.4MiB와 소형 패키지를 포함한 근삿값이다.

### 로컬 패키지 재현

저장소 루트에서 실행한다. 새 파일은 먼저 Git에 등록한다. 앱과 도우미 사이에 scripts 또는 assets가 달라지면 묶음 생성을 중단한다. 아래 마지막 단계는 임시 홈에 고정 의존성을 내려받으며 기존 AI 설정을 바꾸지 않는다.

```bash
desktop/package-mac.sh
tools/mac/release.sh desktop-preview.XXXXXXXX/BakTune.app
tools/mac/check-install.sh "../BakTune-release.XXXXXXXX/BakTune/BakTune Connect.app"
```

각 X 부분은 직전 명령이 출력한 실제 폴더명으로 바꾼다. `BakTune-preview-arm64.zip`과 SHA256SUMS를 만든다. 미리보기는 임시 서명이며 다운로드한 앱은 macOS에서 차단될 수 있다. 보안 설정 완화를 안내하거나 공증판으로 배포하지 않는다.

배포 담당자만 [Apple 공증 안내](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)를 확인한 뒤 키체인에 준비된 Developer ID Application 이름을 `BAKTUNE_SIGN_ID`, notarytool 프로필 이름을 `BAKTUNE_NOTARY_PROFILE`에 지정한다. **release.sh의 마지막 인자에 `--notarize`를 추가하면 Apple에 ZIP을 전송한다.** 이 경로는 uv와 두 앱에 서명하고 제출 상태가 Accepted일 때만 티켓을 부착한다. 검증과 Gatekeeper 평가를 거쳐 최종 ZIP을 다시 만든다. 이 Mac에서 유효한 코드 서명 신원이 0개여서 실제 제출은 하지 않았다. 공증판은 별도 Mac에 다운로드한 뒤 네트워크가 끊긴 상태에서도 두 앱이 열리는지 확인한다.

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

## Connect 화면 검증

데스크톱 의존성이 준비된 Mac에서는 `tools/mac/build.sh`가 별도 Vite 설정으로 Astryx Neutral 설치 화면을 빌드한다. 결과는 설치 도우미 안에 포함된다. 화면은 외부 웹 서버 없이 동작하며 설치 시 필요한 엔진 다운로드만 별도다. Node나 Vite가 없는 빌드 환경, 또는 `BAKTUNE_APPLESCRIPT=1`에서는 이전 AppleScript 도우미를 쓴다.

```bash
out="$(tools/mac/build.sh | tail -1)"
HOME="$(mktemp -d)" "$out/BakTune.app/Contents/MacOS/Connect" --probe-only
```

macOS WKWebView에서 폭 820px로 작업 5개, 앱 3개, 언어와 테마 전환, 재시도, 제거 화면, 버튼 위치를 확인했다. 이 모드는 설치 요청을 거부해 재시도 화면을 검사하고 임시 PNG 경로를 출력한다. 캡처를 검수해 밝은 테마의 버튼과 선택 표시 대비를 수정했다. 실제 폴더 선택과 최종 확인은 macOS 기본 창을 사용하며 이 자동 시험에서는 누르지 않는다.

중단 요청은 현재 다운로드나 점검이 끝나면 설정 반영 전에 확인한다. 임시 홈에서 중단 코드 75와 설정 미생성을 확인했다. 이미 설정을 반영하는 중이라면 완료될 수 있고, 제거 도중에는 중단 버튼을 제공하지 않는다.
