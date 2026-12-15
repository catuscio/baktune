# BakTune

[English](README.md) · [MIT 라이선스](LICENSE)

박튠은 드럼·기타·베이스의 타이밍을 편집하는 AI 에이전트 플러그인입니다. 합주로 원본과 보정본을 비교하고 승인한 버전을 WAV로 내보냅니다.

![스네어 타이밍을 보정한 버전과 원본 비교](screenshots/hero-ko.jpg)

## 빠른 시작

macOS 13 이상을 사용하는 Apple M 시리즈 Mac과 로컬 AI 앱이 필요합니다. 일반 웹 채팅에서는 직접 연결할 수 없습니다.

1. Mac에서 [Codex](docs/free-preview.ko.md#chatgpt), [Claude Desktop 또는 Claude Code](docs/free-preview.ko.md#claude)를 엽니다.
2. [박튠을 다운로드](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.4/BakTune-preview-arm64.zip)하고 압축을 푼 뒤 **BakTune.app**을 엽니다. Apple 공증 전인 시험판입니다. 실행이 차단되면 [설치 가이드](docs/free-preview.ko.md#install)를 확인하세요.
3. 박튠에서 AI 앱을 선택하고 **예제 곡 → 예제로 연결 → 계속**을 누릅니다.
4. AI 앱을 다시 시작하고 “박튠 예제 곡을 열어 줘”라고 입력합니다.

## 작동 방식

1. [WAV 파일이 있는 폴더를 연결](docs/free-preview.ko.md#ai)하고 AI에게 확인할 구간을 알려줍니다.
2. 구간을 반복 재생하며 원본과 보정본을 비교하고 원하는 버전을 승인합니다.
3. 승인한 결과를 별도의 WAV 파일로 내보냅니다.

[드럼](docs/free-preview.ko.md#drums) · [기타와 베이스](docs/free-preview.ko.md#strings) (고정 템포 4/4박자)

## 녹음 파일과 개인정보

박튠은 Mac에서 오디오를 처리하며 원본 WAV를 변경하지 않습니다. 파일명, 분석 결과, 곡 메모는 AI 서비스에 전달될 수 있습니다. [개인정보 안내](docs/privacy.md#ko)
