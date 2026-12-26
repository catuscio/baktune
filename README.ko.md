<p align="center">
  <img src="assets/brand/yuja.png" width="112" height="112" alt="">
</p>

<h1 align="center">BakTune</h1>

<p align="center">
  <a href="desktop/src-tauri/Cargo.toml"><img src="https://img.shields.io/badge/Rust-292D32?logo=rust&amp;logoColor=white" alt="Rust"></a>
  <a href="desktop/src-tauri/Cargo.toml"><img src="https://img.shields.io/badge/Tauri-2-096B7B?logo=tauri&amp;logoColor=white" alt="Tauri 2"></a>
  <a href="desktop/package.json"><img src="https://img.shields.io/badge/TypeScript-2864A8?logo=typescript&amp;logoColor=white" alt="TypeScript"></a>
  <a href="desktop/package.json"><img src="https://img.shields.io/badge/React-19-116580?logo=react&amp;logoColor=white" alt="React 19"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.12%2B-306998?logo=python&amp;logoColor=white" alt="Python 3.12+"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/NumPy-193A64?logo=numpy&amp;logoColor=white" alt="NumPy"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/SciPy-365BAB?logo=scipy&amp;logoColor=white" alt="SciPy"></a>
</p>

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/English-315C87" alt="English"></a>
  <a href="docs/free-preview.ko.md"><img src="https://img.shields.io/badge/Mac%20%EC%84%A4%EC%B9%98%20%EA%B0%80%EC%9D%B4%EB%93%9C-AE4512?logo=apple&amp;logoColor=white" alt="Mac 설치 가이드"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-366553" alt="MIT 라이선스"></a>
</p>

![박튠에서 드럼 원본과 26ms 앞당긴 버전을 비교하는 화면](screenshots/hero-en.jpg)

박튠은 Mac에서 드럼·기타·베이스의 박자를 다듬는 AI 플러그인입니다. 어색하게 들리는 구간을 AI에게 알려 주세요. 다른 악기와 함께 원본과 보정본을 들어 보고, 직접 승인한 연주를 WAV로 내보낼 수 있습니다.

어디서부터 시작할지 모르겠다면 AI에게 “**박튠으로 내 녹음을 확인하려면 뭘 먼저 하면 돼?**”라고 물어보세요.

https://github.com/user-attachments/assets/bdbf6409-8caf-459c-b688-bf981f193e29

## For Agents

사용 중인 AI 대화창에 아래 요청을 복사해 보내세요. 개인 녹음 없이 예제 곡으로 시작할 수 있습니다.

```text
https://github.com/catuscio/baktune
이 저장소를 읽고 내 Mac에 박튠을 설치해 줘.
내가 쓰는 AI 앱에 연결한 뒤 예제 곡으로
원본과 보정본을 비교해 보자.
내가 직접 할 일은 단계별로 알려줘.
```

브라우저 채팅에서도 설치 안내를 받을 수 있습니다. 곡을 열려면 [로컬 도구를 지원하는 AI 앱](docs/free-preview.ko.md#clients)이 필요합니다.

## 빠른 시작

[Mac용 다운로드](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.15/BakTune-preview-arm64.zip) · Apple M 시리즈 · macOS 13 이상

1. 녹음이 있는 Mac에서 압축을 풀고 **BakTune** 폴더를 **응용 프로그램**으로 옮긴 뒤 **BakTune.app**을 엽니다. [Apple 공증 전인 시험판입니다.](docs/free-preview.ko.md#security)
2. **ChatGPT로 시작하기** 또는 **Claude로 시작하기**를 누릅니다. 열린 대화에서 요청을 확인하고 보냅니다. 입력칸이 비어 있다면 박튠에서 복사해 붙여 넣습니다.
3. 폴더 선택 창에서 한 곡의 WAV 폴더를 고릅니다. “베이스를 킥에 맞추고 싶어. 어디부터 들어보면 좋을까?”처럼 말하면 됩니다.

[내 WAV 폴더 연결하기](docs/free-preview.ko.md#ai) · [비교하고 내보내기](docs/free-preview.ko.md#source) · [이전 버전에서 업데이트](docs/free-preview.ko.md#manage)

## 작동 방식

1. 박자를 맞출 연주와 기준 악기를 고릅니다. 한 번의 연주를 동시에 녹음한 트랙만 묶습니다. 따로 연주한 더블 트랙은 각각 작업합니다.
2. 곡의 BPM을 알려 주거나 [템포 후보](docs/advanced.ko.md#song-progress)가 나오면 맞는 값을 고릅니다. “브레이크 뒤에 베이스가 킥보다 먼저 들어와? 일단 확인만 해 줘”처럼 물어봅니다.
3. 보정을 요청하고 합주로 반복해서 듣습니다. 원본 A와 보정본을 비교한 뒤 원하는 버전을 승인하거나 다시 듣기로 표시합니다.
4. 모든 구간을 결정하면 WAV를 내보내고 실제 믹스에서 확인합니다.

플레이어 오른쪽 위에 오브가 보이면 **오브 → 단축키**에서 키 목록을 열 수 있습니다. 편집 중인 비교안은 `.baktune` 프로젝트에 자동 저장되고, **⌘S**로 바로 저장할 수도 있습니다. 작업이 비면 플레이어가 유효한 최신 제안을 자동으로 준비합니다. 기존 초안을 보존하고 편집이나 재생 중에는 기다립니다. 재생을 일시정지하거나 끝까지 들으면 보류한 제안이 열릴 수 있습니다. 재생·승인·내보내기는 직접 합니다. [오브 설정과 파형 비교](references/controls.ko.md#player) · [믹서와 메트로놈](references/controls.ko.md#mixer) · [전체 단축키](references/controls.ko.md#shortcuts)

## 녹음 파일과 개인정보

박튠은 Mac에서 오디오를 처리하고 원본 WAV를 보존합니다. 기본 설정에서는 AI에 녹음 파일을 전송하지 않습니다.

### 구독 중인 AI에게 전송되는 정보

채팅에 입력한 내용과 AI가 박튠 도구를 호출해 받은 결과가 사용 중인 AI 서비스로 전달될 수 있습니다.

- **녹음 폴더를 고르면** AI가 파일명과 상대 경로, 트랙 ID, 오디오 형식과 길이, 악기 역할 추정값과 템포 후보를 확인할 수 있습니다. 하위 폴더의 WAV도 포함됩니다. 프로젝트 없이도 AI는 해당 곡의 타이밍 측정값을 요청할 수 있습니다.
- 연결한 녹음 폴더와 일치하고 작업할 준비가 된 프로젝트를 저장하거나 열면 연결된 AI가 프로젝트 요약을 읽을 수 있습니다. 선택이나 버전을 저장하면 요약도 자동으로 갱신됩니다. AI는 곡 이름과 버전, 트랙 구성, 분석 요약, 구간별 승인·다시 듣기 내역을 읽을 수 있습니다. 같은 곡에 저장한 메모도 확인할 수 있습니다.
- **예제 곡에서는** 내가 저장한 선택과 다시 듣기 표시를 AI가 확인할 수 있습니다.

재생 위치, A/B 전환, 믹서 음량과 비교안 초안은 Mac에 남습니다. 임시 비교본을 요청하면 AI가 이 Mac에서 재생할 수 있는 링크를 받으니 비공개로 보관하세요.

**AI 제안 → 공유 중단**은 현재 열어 둔 프로젝트의 연결을 중지합니다. 녹음 폴더가 연결된 채로 프로젝트를 다시 열면 자동으로 연결됩니다. 폴더 접근도 끝내려면 AI에게 “박튠 녹음 폴더 연결을 해제해 줘”라고 요청하세요. [공유 범위와 해제 방법](references/controls.ko.md#sharing) · [개인정보 안내](docs/privacy.md#ko)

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
<summary><strong>Mac에 연결한 대화용 스킬 1개와 도구 17개</strong></summary>

[스킬](SKILL.md)이 대화 순서를 안내하고, 필요할 때 [작업 절차](references/session.md)와 [청취 기준](references/listening.md)을 읽습니다. 박튠은 차이를 측정하고 편집을 검사합니다. 어떤 느낌이 좋은지는 연주자가 결정합니다.

| 할 일 | 설치되는 MCP 도구 |
| --- | --- |
| 피드백을 지원하는 버전에서 검토용 초안 열기 | `prepare_feedback` |
| 연결 확인과 곡 선택·해제 | `connection_status`, `choose_recordings` |
| 트랙 구성 제안과 구간 함께 보기 | `suggest_setup`, `inspect_passage` |
| 예제 곡의 선택 확인 | `demo_decisions` |
| 녹음 목록 확인과 플레이어 열기 | `inventory`, `open_player` |
| 전체 연주 분석과 측정값 조회 | `screen_performance`, `performance_events` |
| 선택 구간 정밀 분석과 측정값 조회 | `measure_window`, `window_events` |
| 임시 비교본 듣기 | `preview_performance` |
| 공유한 프로젝트 확인과 편집·곡 메모 제안 | `current_project`, `propose_sections`, `suggest_song_note` |
| 진행 중인 작업 취소 | `request_cancel` |

곡을 고르기 전에는 녹음에 접근할 수 없습니다. 곡을 고르지 않아도 피드백 초안을 요청할 수 있습니다. 전송은 연주자만 Mac에서 할 수 있습니다. 예제 곡에서는 플레이어를 열고 선택을 확인할 수 있습니다. 임시 비교본은 프로젝트의 선택 기록을 바꾸지 않습니다. 승인과 내보내기는 연주자만 할 수 있습니다. [도구 안내](docs/advanced.ko.md)

**Preview 12** · 전체 곡에서 찾은 타격의 절대 샘플 위치를 지정하고 `preview_performance`에서 `ms`를 생략하면 이동량을 자동으로 제안해요. 음향 검사를 통과하지 못하면 더 작게 이동해 보고, 통과한 경우에만 듣기 링크를 제공해요. 최종 선택은 연주자가 합니다.

기본 분석에는 추가 다운로드가 필요 없어요. Apple Silicon과 macOS 14 이상에서 [선택 분석 팩](docs/free-preview.ko.md#packs)을 켜면 Beat This!로 박자와 마디 첫 박을, Basic Pitch로 기타 어택을 한 번 더 확인할 수 있어요. [기술 결정과 실험 결과](docs/timing-decisions.ko.md)

**Preview 15** · [Lite Orb](https://github.com/catuscio/lite-orb/tree/v0.1.1)가 화면과 부하에 맞춰 오브의 해상도와 프레임 속도를 조절해요. 추가 다운로드 없이 로컬에서 동작해요.

**Preview 13**에서 마디 안의 박별 그루브 보존, BPM 충돌 표시, 근접 마이크 누음 판별과 Mac 실행 환경 경량화를 [검증했어요](docs/verification.md#development-audio). 기본 앱에는 신경망 가중치와 추론 런타임이 없어요. Small + Full, 베이스 듣기 안내, 실험용 Drum Bleed는 각각 따로 켜야 해요.

</details>

<details>
<summary><strong>플레이어·엔진·품질 검사·훅</strong></summary>

| 구성 요소 | 역할 |
| --- | --- |
| [Tauri 설정](desktop/src-tauri/src/setup.rs) · [연결](tools/connect.py) | 선택한 AI 앱을 연결합니다. 대화 중에 Mac에서 한 곡의 폴더를 고릅니다. |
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

설치된 Mac 앱의 `BakTune.app/Contents/Resources/THIRD-PARTY-NOTICES.txt`에 외부 구성 요소의 고지가 들어 있습니다. **설정 → 오픈소스 라이선스**에서 박튠과 외부 구성 요소의 라이선스, 선택 분석 팩 고지를 오프라인으로 읽을 수 있습니다. 고지를 열어도 팩은 다운로드되지 않습니다.
