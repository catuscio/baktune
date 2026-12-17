# BakTune

[English](README.md) · [Mac 설치 가이드](docs/free-preview.ko.md) · [MIT](LICENSE)

박튠은 드럼·기타·베이스의 박자를 다듬는 로컬 AI 플러그인입니다. 어색하게 들리는 구간을 AI에게 알려 주세요. 다른 악기와 함께 원본과 보정본을 비교하고, 직접 승인한 연주를 WAV로 내보낼 수 있습니다.

![같은 구간의 원본과 보정본을 비교하는 박튠 플레이어](screenshots/hero-ko.jpg)

## 빠른 시작

녹음 파일이 있는 Mac에서 시작하세요. [Preview 5](docs/free-preview.ko.md#clients)는 Apple M 시리즈 Mac, macOS 13 이상, Codex·Claude Desktop·Claude Code 중 하나가 필요합니다. 일반 웹 채팅에서는 설치 안내를 받을 수 있지만 녹음 폴더에 직접 연결할 수 없습니다.

1. [Mac용 ZIP을 다운로드](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.5/BakTune-preview-arm64.zip)하고 압축을 푼 뒤 **BakTune.app**을 엽니다. Apple 공증 전인 시험판입니다. [처음 열 때 나오는 경고 화면 보기](docs/free-preview.ko.md#install)
2. 사용할 AI 앱을 선택하고 **예제 곡 → 예제로 연결 → 계속**을 누릅니다.
3. AI 앱을 다시 열고 “박튠 예제 곡을 열어 줘”라고 입력합니다.

[내 WAV 폴더 연결하기](docs/free-preview.ko.md#ai) · [비교하고 내보내기](docs/free-preview.ko.md#source) · [이전 버전에서 업데이트](docs/free-preview.ko.md#manage)

## 작동 방식

1. 박자를 맞출 연주와 기준 악기를 고릅니다. 한 번의 연주를 동시에 녹음한 트랙만 묶습니다. 따로 연주한 더블 트랙은 각각 작업합니다.
2. “브레이크 뒤에 베이스가 킥보다 먼저 들어와? 일단 확인만 해 줘”처럼 물어봅니다.
3. 보정을 요청하고 합주로 반복해서 듣습니다. 원본 A와 보정본을 비교한 뒤 원하는 버전을 승인하거나 다시 듣기로 표시합니다.
4. 모든 구간을 결정하면 WAV를 내보내고 실제 믹스에서 확인합니다.

## 녹음 파일과 개인정보

박튠은 Mac에서 오디오를 처리하고 원본 WAV를 보존합니다. 파일명, 타이밍 측정값, 선택 내역과 곡 메모는 AI 서비스에 전달될 수 있습니다. [개인정보 안내](docs/privacy.md#ko)

## 박튠의 구성

**드럼·기타·베이스** 모두 같은 플레이어에서 비교하고 승인합니다. 내보낼 때도 같은 기준으로 파일을 검증합니다.

```mermaid
flowchart TD
    A["연주와 기준 악기 선택"] --> B["AI와 타이밍 확인 · 보정안 요청"]
    B --> C["박튠이 채널별 편집과 연결부 검사"]
    C -->|무결성 오류| B
    C -->|검사 완료| D["원본과 보정본 비교"]
    D -->|다시 듣기| B
    D -->|연주자가 모두 승인| E["승인본과 출력 파일 대조"]
    E -->|일치| F["새 WAV · ZIP · 검증 기록"]
    E -->|불일치| G["내보내기 중단"]
```

<details>
<summary><strong>스킬 1개와 녹음용 도구 11개</strong></summary>

[스킬](SKILL.md)이 대화 순서를 안내하고, 필요할 때 [작업 절차](references/session.md)와 [청취 기준](references/listening.md)을 읽습니다. 박튠은 차이를 측정하고 편집을 검사합니다. 어떤 느낌이 좋은지는 연주자가 결정합니다.

| 할 일 | 설치되는 MCP 도구 |
| --- | --- |
| 녹음 목록 확인과 플레이어 열기 | `inventory`, `open_player` |
| 전체 연주 분석과 측정값 조회 | `screen_performance`, `performance_events` |
| 선택 구간 정밀 분석과 측정값 조회 | `measure_window`, `window_events` |
| 임시 비교본 듣기 | `preview_performance` |
| 공유한 프로젝트 확인과 편집·곡 메모 제안 | `current_project`, `propose_sections`, `suggest_song_note` |
| 진행 중인 작업 취소 | `request_cancel` |

예제에 연결하면 `open_player`와 `demo_decisions`만 보입니다. 임시 비교본은 프로젝트의 선택 기록을 바꾸지 않습니다. 승인과 내보내기는 연주자만 할 수 있습니다. [도구 안내](docs/advanced.ko.md)

</details>

<details>
<summary><strong>플레이어·엔진·품질 검사·훅</strong></summary>

| 구성 요소 | 역할 |
| --- | --- |
| [Tauri 설정](desktop/src-tauri/src/setup.rs) · [연결](tools/connect.py) | BakTune.app에서 로컬 AI 앱과 한 곡의 폴더를 연결합니다. |
| [MCP 서버](scripts/mcp_server.py) · [프로젝트 공유](scripts/project_link.py) | 연결한 폴더, 원본 파일, 트랙 순서와 제안 대상 버전을 확인합니다. |
| [Tauri 플레이어](desktop/src-tauri/src/main.rs) · [파형](assets/player) | 반복 재생, 버전 전환, 모니터 믹스와 메트로놈 조절, 승인과 다시 듣기를 담당합니다. |
| [프로젝트](scripts/projects.py) · [박자](scripts/timing_map.py) | 기준 악기, 템포 변화, 분석 캐시와 버전 기록을 관리합니다. |
| [오디오 엔진](scripts/prepare.py) · [페이드](scripts/adaptive_joins.py) · [무결성](scripts/performance_quality.py) | 연결한 모든 채널에 같은 이동과 페이드를 적용했는지 검사합니다. 원본 변경, 편집 여유 부족, 이동량 불일치가 있으면 편집을 중단합니다. |
| [청취 검사](scripts/core/join_review.py) · [위상](scripts/phase_windows.py) · [잔향](scripts/decay_context.py) | 음의 중복·누락 가능성, 모노 합산 변화와 울림 감소를 표시합니다. 신호가 약하거나 측정이 불완전한 구간은 직접 듣고 실제 믹스에서도 모노로 확인하세요. |
| [승인](scripts/song_review.py) · [출력](scripts/delivery.py) · [WAV 검사](scripts/check_group.py) | 결정이 끝나지 않은 구간이 있으면 출력을 중단합니다. 승인한 샘플과 파일 형식, 채널 순서, ZIP 내용을 검증합니다. |

박튠은 에이전트 훅이나 Git 훅을 설치하지 않습니다. 필요한 검사는 해당 작업 안에서 실행합니다. 기존 [CLI](baktune)도 유지합니다. [구조](docs/architecture.md) · [개발](docs/developer.md) · [TLA+ 모델](formal/README.md) · [검증 결과](docs/verification.md) · [벤치마크 기준](tools/agent_gate.py)

</details>

## 라이선스

[MIT](LICENSE)
