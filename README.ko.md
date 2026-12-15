<div align="center">

<img src="assets/brand/app-light.png" width="96" height="96" alt="BakTune">

# BakTune

**드럼·기타·베이스 타이밍을 합주로 비교하는 AI 에이전트 플러그인**

[![Preview 2](https://img.shields.io/badge/preview-0.1.0%20p2-blue?style=flat-square)](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.2)
![Apple silicon](https://img.shields.io/badge/macOS-Apple%20silicon-22262B?style=flat-square&logo=apple)
[![MCP](https://img.shields.io/badge/AI-MCP-52659B?style=flat-square)](docs/local-mcp.md)

[**Mac 다운로드**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.2/BakTune-preview-arm64.zip) · [**설치 가이드**](docs/free-preview.ko.md) · [화면 둘러보기](screenshots/README.md) · [English](README.md)

Codex · Claude Desktop · Claude Code 중 하나가 필요해요. Apple 공증 전인 무료 시험판입니다.

[![박튠에서 스네어를 13ms 앞당긴 C와 원본을 비교하는 화면](screenshots/hero-ko.jpg)](docs/free-preview.ko.md#demo)

</div>

## AI에게 이 링크를 보냈다면

> 박튠을 써 보고 싶어. 내 Mac에서 어떤 AI를 열어야 하는지 알려주고, 먼저 예제 곡으로 연결을 확인해 줘.

[ChatGPT로 시작](docs/agents.ko.md#chatgpt를-써요) · [Claude로 시작](docs/agents.ko.md#claude를-써요)

웹에서도 설치 안내를 받을 수 있어요. Preview 2에서 녹음을 열려면 Apple M 시리즈 Mac(macOS 13 이상)에서 로컬 AI를 연결하세요. 웹 전용 플러그인은 아직 배포 전이에요.

## 스네어를 13ms만 당기면 어떨까요?

예제곡 **Paper Lanterns**의 첫 마디 넷째 박을 들어보세요. 기타와 베이스는 그대로 두고 드럼 마이크 네 개를 함께 움직였어요.

| A · 원본 | B · 박에 맞춤 | C · 느낌 유지 |
| :--- | :--- | :--- |
| 26ms 늦게 | 정박 | 13ms 늦게 |

같은 구간을 반복하며 A/B/C를 바꿔도 재생 위치가 유지돼요. 원본이 가장 잘 어울리면 A를 승인하세요.

## 밴드와 작업하기

| 악기 | AI에게 이렇게 말해 보세요 | 박튠에서 할 수 있는 일 |
| --- | --- | --- |
| [드럼](docs/free-preview.ko.md#drums) | “후렴 첫 킥을 리듬 기타에 맞춰 줘.” | 마이크를 함께 옮기고 개별 WAV를 검증해 ZIP으로 출력 |
| [기타](docs/free-preview.ko.md#strings) | “두 번 따로 친 기타야. 벤딩은 살려 줘.” | 연주별로 한 음이나 프레이즈를 비교 |
| [베이스](docs/free-preview.ko.md#strings) | “킥이랑 같이 치는 음만 봐 줘.” | 기준 트랙과 비교하고 승인한 연주를 WAV로 출력 |

기타와 베이스는 고정 템포 4/4에서 비교·승인하고 PCM24 또는 float32 WAV로 내보낼 수 있어요. [자동 감지한 음](docs/strings-evaluation.md)은 귀로 확인하세요.

## 내 녹음과 AI

원본 WAV는 Mac에 남고 편집 결과는 별도 파일로 저장돼요. [Codex, Claude Desktop, Claude Code](docs/free-preview.ko.md#ai)에 연결하면 파일 이름과 분석 결과가 해당 서비스에 전달될 수 있어요. [개인정보 안내](docs/privacy.md#ko)

## 문서

[플레이어](assets/player/STUDIO.md) · [변박·출력·예전 편집 복원](docs/advanced.ko.md) · [개발자 안내](docs/developer.md) · [검증 범위](docs/verification.md) · [TLA+](formal/README.md)
