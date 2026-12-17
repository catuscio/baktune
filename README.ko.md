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

## 박튠의 구성

“필인 뒤 첫 하이햇이 늦게 들려요.” [합성 예제](docs/verification.md#the-first-hi-hat-after-a-fill)에서 두 번째 킥은 리드 기타보다 12ms, 첫 하이햇은 22ms 늦었습니다. 드럼 전체를 그 자리에서만 12ms 당기면 킥은 기타와 맞고 하이햇은 킥보다 10ms 뒤에 남습니다. 원본과 비교해 어느 쪽이 좋은지 고르세요.

```mermaid
flowchart TD
    Q["연주자의 질문"] --> A["AI 에이전트와 스킬"]
    A --> I["WAV 목록과 기준 악기 확인"]
    I --> D["드럼 타격 분석"]
    I --> S["기타·베이스 음 분석"]
    D --> L["플레이어에서 원본과 후보 비교"]
    S --> L
    L -->|다른 안 요청| A
    L -->|연주자가 버전 승인| G{"파일과 편집 검증"}
    G -->|통과| W["새 WAV로 내보내기"]
    G -->|불일치| H["출력 보류"]
```

분석만 요청하면 측정에서 멈춥니다. 아래 목록은 개발 소스 기준입니다. [Preview 4 설치본](docs/free-preview.ko.md#drums)은 모노 드럼 WAV 2~32개를 지원합니다. 개발 소스에서는 드럼 WAV 한 개로도 시작할 수 있고, 모노와 스테레오를 섞어 쓸 수 있습니다.

<details>
<summary><strong>스킬 4개와 연주 참고 자료</strong></summary>

스킬은 AI가 무엇을 비교할지 안내합니다. 단순 조회는 도구 설명만으로도 가능합니다. 지원하는 클라이언트에서는 [`workflow` 프롬프트](scripts/mcp_server.py)로 필요한 지침을 불러올 수 있습니다.

| 스킬 | 다루는 질문 |
| --- | --- |
| [`baktune`](SKILL.md) | 후렴은 리듬 기타, 아웃트로는 리드 기타에 맞출까요? |
| [`baktune-drums`](skills/baktune-drums/SKILL.md) | 필인의 마지막 타와 다음 강박은 어떻게 이어지나요? 어느 마이크가 같은 연주를 담았나요? |
| [`baktune-guitar`](skills/baktune-guitar/SKILL.md) | 피킹이 늦었나요? 스트로크가 퍼지거나 앞 음이 남았나요? |
| [`baktune-bass`](skills/baktune-bass/SKILL.md) | 킥과 같이 내려고 한 음은 무엇인가요? 앞 음의 길이가 다음 음을 가리나요? |

[참고 자료](references)는 프레이즈, 마이크, 페이드와 잔향을 확인하는 방법을 담고 있습니다. [에이전트 설정](agents)은 스킬의 표시 이름과 시작 문구를 정합니다. [AI용 설치 안내](llms.txt)는 사용 중인 앱에 맞는 가이드를 연결합니다.

</details>

<details>
<summary><strong>AI가 호출하는 MCP 도구 13개</strong></summary>

MCP는 AI 앱이 Mac의 박튠 도구를 호출하는 연결 방식입니다. 아래는 녹음 폴더를 연결했을 때의 목록입니다. 예제 모드는 `open_player`와 `demo_decisions`만 제공합니다. 개발용 서버를 직접 실행하면 아래 목록에서 플레이어 실행을 제외한 12개를 씁니다.

| 작업 | 도구 | 하는 일 |
| --- | --- | --- |
| 파일 확인 | `inventory` | WAV 목록, 길이, 채널 수, 형식과 선택한 파일 ID 확인 |
| 드럼 측정 | `screen_drums`, `drum_hits` | 타격을 검출하고 같은 연결에서 원하는 마디만 다시 조회 |
| 드럼 미리 듣기 | `review_drums` | 같은 연주의 마이크에 공통 편집을 적용한 임시 A/B 링크 생성 |
| 기타·베이스 | `strings`, `string_notes` | 한 연주를 분석하고 필요하면 비교본 생성, 측정한 음을 이어서 조회 |
| Mac 플레이어 | `open_player`, `current_project` | 연결된 플레이어 열기, 연주자가 공유한 프로젝트 요약 읽기 |
| 프로젝트 제안 | `propose_sections`, `suggest_song_note` | 비교 구간과 이동량 제안, 확인을 기다리는 곡 메모 남기기 |
| 작업 취소 | `request_cancel` | 연주자의 요청으로 연결된 작업의 취소 요청 |
| 예제 | `demo`, `demo_decisions` | 합성 예제 링크 만들기, Mac 예제에서 저장한 선택 읽기 |

`compact=true`는 `inventory`와 `strings`의 응답을 짧은 표로 받는 옵션입니다. 음원에는 영향을 주지 않습니다. `drum_hits`와 `string_notes`로 필요한 범위만 읽을 수 있습니다. [응답 크기와 호출 횟수](docs/verification.md#response-size-and-round-trips)는 파일과 음의 수에 따라 달라집니다.

**편집을 저장하려면** Mac 플레이어에서 프로젝트를 공유하세요. AI가 제안한 구간을 확인하고 비교본을 만든 뒤 원하는 버전을 승인하세요. 임시 링크의 선택과 프로젝트 승인은 별도로 관리합니다. MCP에는 승인이나 최종 내보내기 권한이 없습니다. [도구 사용법](docs/local-mcp.md) · [한국어 편집 안내](docs/advanced.ko.md)

</details>

<details>
<summary><strong>앱, 오디오 엔진, 파일과 명령줄</strong></summary>

| 구성요소 | 역할 |
| --- | --- |
| [Mac 연결 설정](tools/mac) · [클라이언트 연결](tools/connect.py) | BakTune.app 하나에서 Codex, Claude Desktop, Claude Code와 로컬 MCP 서버 연결 및 관리 |
| [로컬 MCP 서버](scripts/mcp_server.py) · [플레이어 실행](scripts/agent_player.py) | 연결한 폴더 안에서 파일을 조회하고 설치 때 기록한 플레이어를 확인한 뒤 실행 |
| [비교 플레이어](desktop) · [파형과 재생](assets/player) | Rust/Tauri와 Astryx 화면에서 구간 반복, 버전 전환, 믹서, 메트로놈과 선택 기록 관리 |
| [로컬 작업 처리](scripts/desktop_worker.py) · [프로젝트](scripts/projects.py) | 원본 참조 또는 복사, 분석 캐시, 파일 재연결, 버전과 복구 기록 관리 |
| [WAV 입출력](assets/player/audio_io.py) · [트랙 목록](scripts/track_index.py) | 선택한 파일과 채널 순서 유지. 악기명 추정은 연주자가 확인 |
| [Python 오디오 엔진](scripts/core) · [템포 맵](scripts/timing_map.py) | 타격과 음의 위치 측정, 같은 연주의 채널에 공통 이동과 페이드 적용 |
| [구간 제안](scripts/project_link.py) · [곡의 버전과 승인](scripts/song_review.py) | 제안의 범위와 형식을 확인하고 선택한 버전을 파일과 대조 |
| [드럼 출력](scripts/delivery.py) · [기타·베이스 출력](scripts/strings_export.py) | 승인한 구간의 드라이 WAV와 검증 기록 생성. 드럼은 ZIP도 생성 |

[명령줄 도구](baktune)의 명령 15개는 기존 작업과 개발에 쓰입니다. [설계와 복구](docs/architecture.md) · [개발 및 테스트](docs/developer.md)

- 연결과 예제 · `mcp`, `install-skill`, `demo`, `serve`
- 파일과 측정 · `tracks`, `timing-map`, `drums`, `hits`, `guitar`, `bass`, `notes`, `band`
- 비교와 출력 · `prepare`, `delivery`, `final`

</details>

<details>
<summary><strong>품질 게이트와 훅, 개발 검증</strong></summary>

| 구분 | 언제 무엇을 확인하나요? |
| --- | --- |
| 연결과 권한 | 설치된 서버가 [도구 호출 전후](scripts/local_agent.py)에 활성 설치와 폴더를 확인합니다. [공유 상태](scripts/project_link.py)와 제안의 프로젝트 토큰도 확인합니다. |
| 편집과 승인 | 같은 연주만 묶고 독립 연주는 분리합니다. 원본 변경, 겹치는 페이드, 원본 범위 초과, 미승인 또는 재검토 표시가 남은 구간은 해당 편집이나 출력을 막습니다. |
| 출력 검증 | 승인한 버전과 실제 파일을 대조합니다. [드럼 편집 맵 검사](scripts/check_group.py)는 페이드 밖에서 샘플 일치, 안에서 정수 한 단계 이내의 반올림 차이를 요구합니다. |
| 청취 경고 | [타격과 반복](scripts/core/join_review.py)을 확인합니다. [별도 정밀 검사](scripts/dry_report.py)로 [채널 합산](scripts/phase_windows.py)과 [잔향 손실](scripts/decay_context.py)을 잴 수 있습니다. [해당 구간을 들어 보고](references/fill-review.md) 연주자가 판단합니다. |
| 기존 작업 검수 | [선택 기록](scripts/approvals.py)과 [오디오 대조](scripts/review_plan.py)로 빠졌거나 서로 다른 선택, 원음 구간 중복을 확인합니다. |
| 개발 검증 | [호환성 CI](.github/workflows/compatibility.yml)가 PR과 main 변경 시 [테스트](Makefile)와 모델 검사를 실행합니다. [Dependabot](.github/dependabot.yml)이 매주 의존성 업데이트를 제안합니다. |

**AI 변경 검증**은 개발자가 별도로 실행합니다. [벤치마크](tools/agent_gate.py)의 `make check-evidence`는 비교 실험을 검산하고 `make check-promotion`은 [기본 동작 변경 기준](docs/developer.md#agent-evidence)까지 확인합니다. 이 점수로 녹음이 승인되지는 않습니다.

별도의 Git 훅이나 에이전트 훅을 설치하지 않습니다. 연결과 출력 검사는 각 작업에서 직접 실행합니다.

아래는 [TLA+ 모델](formal/README.md)이 다루는 승인과 출력 조건을 단순화한 그림입니다. 모델은 개발 중 정해진 범위의 상태를 탐색합니다. 실제 WAV는 오디오 엔진이 검사합니다.

```mermaid
stateDiagram-v2
    state "선택 대기" as Pending
    state "연주자 승인" as Approved
    state "임시 출력" as Staged
    state "검증된 파일" as Delivered
    state "출력 보류" as Held
    [*] --> Pending
    Pending --> Approved : 버전 선택 및 승인
    Approved --> Pending : 재검토
    Approved --> Staged : 내보내기 요청
    Staged --> Delivered : 모든 검사 통과
    Staged --> Held : 실패, 변경 또는 취소
    Held --> Pending : 다시 확인
    Delivered --> [*]
```

- 프로젝트와 출력 · `Projects`, `Review`, `Authorization`, `Release`
- 채널 순서와 원본 구간 반복 · `Layout`, `Reuse`
- AI 실험 검증 · `Evidence`, `Inspection`
- 이전 웹 연결 실험 · `Relay`

[웹 중계](relay/README.md), [수동 교환](scripts/web_handoff.py), [예제 전용 플러그인](tools/chatgpt), [음 검출 연구](research/README.ko.md)는 현재 로컬 작업 흐름에서 사용하지 않습니다. [검증 결과와 한계](docs/verification.md)

</details>
