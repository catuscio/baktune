# 플랫폼별 검증과 재현 방법

2026-12-16에 Apple Silicon Mac에서 합성 예제만 사용했다. 무료 개발용 ZIP은 [미리보기](free-preview.ko.md), 배포 절차는 [Mac 배포](distribution.ko.md)를 참고한다.

## 확인한 범위

| 대상 | 결과 | 남은 확인 |
| --- | --- | --- |
| Connect | 한국어·영어 시작 화면, 언어 우선순위와 직접 선택 저장, 테마 변경, 설치 오류와 재시도 화면 통과. 두 앱에 흰 배경 아이콘을 사용한다. | 실제 사용자 계정에서 재실행과 Finder 폴더 선택 |
| 업데이트 확인 | 설치 버전과 정식 버전의 숫자 비교, 잘못된 태그, 배포 파일 누락, 주간 확인의 기본 꺼짐과 간격을 오프라인으로 검사했다. | 실제 정식 배포 후 GitHub 조회와 다운로드 |
| 새 임시 홈 | 오프라인 실패, 온라인 엔진 설치, 예제, 합성 녹음 폴더, 클라이언트 3개 설정, 오프라인 업데이트, 제거와 자료 보존 통과. 제거 시 Connect 내부에 Python 캐시가 생성되던 문제를 수정하고 앱의 서명을 다시 검사했다. | 개발 도구가 없는 다른 Mac과 실제 설치 버튼 |
| Codex | 설치된 CLI에서 합성 드럼 분석과 제안, 기타·베이스 각각 킥 기준 분석과 −76ms·−38ms 비교본 생성을 확인했다. | 모델의 자율 도구 선택과 실제 계정 대화 |
| Claude Code | 임시 설정으로 로컬 MCP 연결을 확인했다. | 대화에서 실제 도구 호출과 작업 재개 |
| Intel | Rosetta에서 Intel용 데스크톱 앱과 Connect 설치 화면 실행. 선택 복원, 재생, 승인본 출력, 기타·베이스 WAV 4개와 출력 기록 3개 확인. | 실제 Intel 기기와 Intel용 엔진 설치. 현재 패키지의 uv는 arm64 전용이다. |
| Windows | 파일 잠금, 작업 확인, 다른 드라이브의 경로, 임시 파일 교체, 실행 경로와 앱 아이콘을 준비했다. 아래 합성 검사 7건은 Mac에서 통과했다. | Windows 실행, WebView2, 실제 파일 잠금과 교차 드라이브 내보내기, 설치·서명·배포 |

## Mac 재현

설치된 AI 클라이언트를 점검할 때 임시 홈을 쓴다. 모델에 프롬프트를 전송하지 않는다. 설치 검사는 관리형 Python과 고정된 의존성을 내려받는다. Rosetta가 없는 Mac에서는 Intel 검사를 생략한다.

```sh
.venv/bin/python tools/check-client-local.py
desktop/check-mac.sh --intel
out=$(tools/mac/build.sh | tail -1)
tools/mac/check-connect.sh "$out/BakTune.app" --intel
tools/mac/check-install.sh "$out/BakTune.app"
```

## Windows 개발용 점검

일반 사용자용 Windows 설치 파일은 아직 없다. Windows 개발 환경에서 Git, Python 3.12를 관리할 uv, Node.js와 npm, Rust MSVC 툴체인, Visual Studio C++ 빌드 도구, WebView2 런타임을 준비한다. 깨끗한 체크아웃에서 PowerShell로 실행한다.

```powershell
.\tools\platform-windows.ps1
```

스크립트는 의존성을 설치한 뒤 엔진 합성 검사, 데스크톱 빌드와 Rust 테스트를 실행한다. 마지막으로 임시 폴더에 BakTune.exe와 실행용 runtime 폴더를 만든다. Python 가상 환경에 절대 경로가 들어가므로 폴더를 이동하거나 배포하지 않는다. WebView2는 일반적인 설치 위치만 확인한다. 앱을 실행해 예제 비교부터 재실행, 승인 복원, 한글 경로와 다른 드라이브로의 출력까지 별도로 확인한다. Windows용 AI 클라이언트 자동 연결은 포함하지 않는다.

이미 의존성이 준비된 환경에서 엔진 검사만 실행하려면 아래 명령을 사용한다.

```sh
uv run --locked --extra mcp python tools/platform_preflight.py --smoke
```
