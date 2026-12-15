<div align="center">

<img src="assets/brand/app-light.png" width="128" height="128" alt="BakTune · 박튠">

**밴드의 연주 타이밍을 AI와 함께 다듬는 도구**

[English](README.md) · **한국어**

</div>

## Mac에 박튠 설치하기

Apple M 시리즈 Mac용 · Connect는 macOS 13 이상 · Apple 미공증 시험판

1. [**박튠 무료 다운로드**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.1/BakTune-preview-arm64.zip)를 누르세요.
2. Finder → **다운로드**에서 **BakTune-preview-arm64.zip**을 더블클릭하세요. 이미 **BakTune** 폴더가 보이면 다음으로 넘어가세요.
3. **BakTune** 폴더를 왼쪽 **응용 프로그램**으로 끌어다 놓으세요.
4. **응용 프로그램 → BakTune** 폴더를 열면 앱 두 개가 보여요. **BakTune**을 더블클릭하세요. **BakTune Connect**는 나중에 써요.

**‘BakTune.app을 열지 않음’이 뜨면 맨 아래 완료를 누르세요.**

<img src="screenshots/install/blocked.png" width="330" alt="첫 경고 아래쪽 완료">

[ → 시스템 설정 → 개인정보 보호 및 보안 · 다음 화면부터 사진으로 따라 하기](docs/free-preview.ko.md#security)

**악성 코드가 감지됐거나 앱이 손상됐다는 경고라면 열지 마세요.**

**Paper Lanterns**가 보이면 오른쪽 **▶**를 누르세요. 파형이 뜨면 아래 가운데 **▶**를 눌러 재생하세요.

![예제곡 Paper Lanterns 오른쪽의 큰 흰색 재생 버튼](screenshots/01-home.png)

위쪽 **A 원본**, **B 박에 맞춤**, **C 느낌 유지**를 번갈아 눌러 보세요. 마음에 드는 버전을 고르고 오른쪽 아래 **승인**을 누르세요. **✓**가 붙으면 저장된 거예요.

[사진으로 따라 하기](docs/free-preview.ko.md) · [내 녹음 열기](docs/free-preview.ko.md#setup) · [AI 연결](docs/free-preview.ko.md#ai) · [드럼](docs/free-preview.ko.md#drums) · [기타·베이스](docs/free-preview.ko.md#strings)

## 어떤 차이가 들리나요?

데모의 첫 마디 넷째 박에 나오는 스네어를 들어보세요. 기타와 베이스는 그대로 두고, 드럼 마이크 네 채널을 함께 옮겼습니다.

| 버전 | 스네어 위치 | 원본 대비 |
| --- | --- | --- |
| **A** 원본 | 박보다 26ms 늦게 | 그대로 |
| **B** 정박 | 박에 맞게 | 26ms 앞당김 |
| **C** 중간안 | 박보다 13ms 늦게 | 13ms 앞당김 |

## AI에게 이렇게 말해 보세요

| 스킬 | 요청 예시 | 결과 |
| --- | --- | --- |
| [드럼](skills/baktune-drums/SKILL.md) | “스네어 롤 마지막 타가 크래시에 묻히는지 봐줘.” | 마이크를 묶어서 만든 비교본과 믹싱용 드럼 파일 검증 |
| [기타](skills/baktune-guitar/SKILL.md) | “두 번 따로 친 기타야. 벤딩은 살리고 타이밍만 비교해 줘.” | 비교·승인 후 원본 형식으로 개별 WAV 출력 · 실험 단계 |
| [베이스](skills/baktune-bass/SKILL.md) | “킥이랑 같이 치는 음만 봐줘. 미리 들어가는 음은 살려 줘.” | 비교·승인 후 원본 형식으로 개별 WAV 출력 · 실험 단계 |
| [밴드](SKILL.md) | “후렴은 리듬 기타, 아웃트로는 리드 기타를 기준으로 봐줘.” | 구간별 기준 트랙과 검토 순서 |

AI에 연결하면 선택한 폴더의 파일 이름과 분석 결과가 서비스에 전달될 수 있어요. [연결 전에 확인할 점](docs/free-preview.ko.md#ai) · [업데이트와 삭제](docs/free-preview.ko.md#manage) · [호환성 검증](docs/compatibility.ko.md)

## 더 알아보기

[드럼 변박과 템포](docs/timing-map.ko.md) · [이전 편집 가져오기](docs/legacy-import.ko.md) · [기타·베이스 출력](docs/strings-export.ko.md) · [플레이어 사용법](assets/player/STUDIO.md)

<details>
<summary>개발자용 브라우저 데모와 명령어 펼치기</summary>

Mac 앱과 브라우저 데모는 선택을 따로 저장합니다. 앱으로 작업한다면 이 부분은 건너뛰세요.

## 데모 체험

Git과 Python 3, [uv](https://docs.astral.sh/uv/getting-started/installation/)가 필요합니다. 처음 실행할 때 uv가 작업에 필요한 Python 3.12 이상과 패키지를 준비합니다. 드럼·기타·베이스 소리는 내 컴퓨터에서 합성합니다.

```sh
git clone https://github.com/catuscio/baktune.git
cd baktune
./baktune demo ../drum-demo --locale ko
./baktune serve ../drum-demo/studio
```

[첫 구간 열기](http://127.0.0.1:18775/index.html?1) · 볼륨을 낮추고 시작하세요. 서버는 내 컴퓨터에서만 접근할 수 있으며 터미널에서 Ctrl+C로 종료합니다.

1. 반복 구간을 설정하고 **재생**을 누르세요. 기타와 스네어가 만나는 순간에 집중해 보세요.
2. **A**, **B**, **C** 키를 누르면 같은 위치에서 버전이 바뀝니다. **타격 분석**에서 시간 차이를 보고 **믹서**에서 드럼만 들어보세요.
3. 마음에 드는 버전을 **승인**하세요. 원본도 선택할 수 있습니다. **→** 키로 다음 구간으로 넘어가 킥이 다시 들어오는 순간을 들어보세요.
4. 두 구간의 선택을 마쳤으면 **상세 정보 → 승인 기록 내보내기**로 `../drum-demo/snapshot.json`을 저장하세요. **다시 듣기** 표시가 남은 구간은 최종 출력 전에 검토를 마쳐야 합니다.

강조된 버튼은 지금 듣는 버전이고 체크 표시는 승인한 버전입니다. 승인 기록은 브라우저 프로필, 호스트, 포트, 프로젝트 ID별로 저장됩니다. 환경을 바꾸기 전에 꼭 내보내세요.

<details>
<summary>믹싱 엔지니어에게 전달할 드럼 파일 만들기</summary>

저장소 최상위 폴더에서 실행하세요. 다시 만들 때는 새 출력 폴더를 지정합니다.

```sh
uv run --locked scripts/delivery.py build ../drum-demo/plan.json ../drum-demo/snapshot.json ../drum-demo/release
uv run --locked scripts/delivery.py verify ../drum-demo/release/Drums/group.json ../drum-demo/release/Drums.zip --receipt ../drum-demo/release/receipt.json
uv run --locked scripts/final_player.py ../drum-demo/plan.json ../drum-demo/release ../drum-demo/listen
uv run --locked assets/player/serve_studio.py ../drum-demo/listen --port 18776
```

[최종 플레이어](http://127.0.0.1:18776/index.html?1)에서 이어 붙인 연주를 확인하세요. 데모는 마이크 네 개, 실제 작업은 확인한 트랙 수만큼 WAV를 출력합니다.

| 파일 | 용도 |
| --- | --- |
| `release/Drums.zip` | 엔지니어에게 전달할 마이크별 모노 PCM24 WAV |
| `release/Drums/group.json` | 원본 정보와 전체 마이크에 적용한 샘플 단위 편집 기록 |
| `release/receipt.json` | 선택한 버전과 변경 이력, 검증용 해시 |
| `listen/` | 반주와 함께 듣는 최종 확인용 파일 |

원본과 편집 계획, 작업 폴더, 승인·검증 기록은 함께 보관하세요. 플레이어에서 바꾼 볼륨, 솔로, 모노 설정은 전달용 드럼에 반영되지 않습니다.

</details>

</details>

## 내 녹음으로 시작하기

[Mac에서 화면을 보며 내 녹음 열기](docs/free-preview.ko.md#setup)

모든 트랙을 같은 시점부터 WAV로 내보내세요. 연주가 늦게 시작하는 트랙도 앞쪽 무음을 유지해야 합니다. 기본 설치는 WAVEX를 포함한 PCM·IEEE float WAV를 읽습니다. 믹싱용 드럼 출력에는 모노 PCM24 원본이 필요합니다. AIFF나 FLAC은 [추가 형식과 주의 사항](docs/dependencies.md#optional-audio-formats)을 확인하세요.

| 상황 | 참고 문서 |
| --- | --- |
| 스템 이름만 보고 악기 구분이 어려워요 | [파일 목록과 역할 확인](assets/player/STUDIO.md#map-existing-exports) |
| 드럼과 기타·베이스가 어긋나는 구간을 찾고 싶어요 | [타이밍 분석](references/analysis.md) · [기타와 베이스](references/strings.md) |
| 마이크 원본으로 비교본을 만들고 싶어요 | [편집 기록으로 플레이어 만들기](references/preflight.md#build-a-review-from-raw-microphones) |
| 필인에서 한 타가 사라지는 것 같아요 | [롤과 플램, 의도한 쉼표 확인](references/performance.md) |
| 탐이 끊기거나 심벌 잔향이 겹쳐요 | [편집 경계 검사](references/fill-review.md) · [크로스페이드 비교](references/gaps.md) |
| Logic Pro에서 마무리하고 싶어요 | [그룹·극성·실제 믹스 확인](references/logic.md) |
| 작업이 끝났어요 | [보관할 파일 정리](references/preflight.md#retention) |

### 드럼 편집과 검증

동시에 녹음한 마이크에는 같은 이동량과 크로스페이드 경계를 적용합니다. 선택한 구간을 샘플 단위로 옮긴 뒤 원래 시간축으로 복귀합니다. 다른 구간의 타이밍은 유지하고 음량, EQ, 극성, 타임 스트레칭을 자동으로 바꾸지 않습니다.

승인할 때 청취용 WAV의 SHA-256 해시를 기록합니다. 원본 마이크로 준비한 세션은 믹싱용 샘플도 확인합니다. 조립 전에는 비교본을 다시 만들어 두 해시를 대조하고 편집 구간이 충돌하면 중단합니다. 출력 후에는 WAV와 압축 파일을 다시 읽어 검사합니다. [검증 기준](references/preflight.md)도 참고하세요.

필인의 흐름과 잔향, 컴프레서가 걸린 실제 믹스에서의 연결은 귀로 확인해야 합니다. 앞뒤 구간까지 밴드 전체와 함께 듣고 모노로도 확인하세요.

### 지원 범위와 개인정보

- 드럼은 마디 단위 템포·박자 변화와 첫 박 위치를 지원합니다. 기타와 베이스는 고정 4/4입니다. 필인 분석은 실측한 타격 위치나 단계별 템포 맵도 활용할 수 있습니다. 일부 고역 분석에는 32kHz 이상의 음원과 마이크 그룹 지정이 필요합니다.
- 청취용 파일은 PCM16입니다. 미리 믹스한 비교본으로도 듣고 승인할 수 있지만 마이크별 출력에는 원본과 편집 기록이 필요합니다.
- Logic Pro로 가져오기와 그룹 지정, 바운스 확인은 DAW에서 따로 진행하세요.
- `data.js`에는 복원 가능한 오디오가, 보고서와 편집 계획에는 개인 경로가 포함될 수 있습니다. 세션은 저장소 밖에 보관하고 출처가 확실한 플레이어만 여세요.

## 스킬 설치

저장소 최상위 폴더에서 필요한 명령만 실행하세요. 각 스킬에 실행 파일과 자료가 함께 설치됩니다.

```sh
python3 tools/install_skill.py baktune-drums
python3 tools/install_skill.py baktune-guitar
python3 tools/install_skill.py baktune-bass
python3 tools/install_skill.py baktune
```

기본 경로는 `~/.agents/skills`입니다. 다른 위치는 `--location PATH`로 지정하세요. 기존 폴더는 덮어쓰지 않습니다. 수동 업데이트는 새 폴더에 설치한 뒤 변경점을 비교하고 AI 세션을 다시 시작하세요.

> $baktune-drums로 두 기타와 드럼이 모두 어긋나는 전환부를 우선순위대로 찾아줘. 비슷한 리듬이 자연스럽게 연주된 구간도 하나씩 짚어 줘. 아직 편집하지 마.

## 명령어

저장소에서 `./baktune --help`를 실행하세요. 각 명령 뒤에 `--help`를 붙이면 옵션을 볼 수 있습니다.

| 명령 | 기능 |
| --- | --- |
| `./baktune mcp` | AI 연결용 로컬 서버 실행 |
| `./baktune drums` | 설정 파일을 바탕으로 드럼 분석 |
| `./baktune guitar`, `./baktune bass` | 분석 및 비교 플레이어 생성 |
| `./baktune band` | 검토 순서 정리와 주석 가져오기 |
| `./baktune demo`, `./baktune serve` | 데모 생성과 로컬 재생 |
| `./baktune prepare`, `./baktune delivery`, `./baktune final` | 드럼 비교본 준비, 출력·검증, 최종 확인 |
| `./baktune install-skill` | 독립 스킬 설치 |

## 개발과 검증

`make check`로 잠금 파일, 배포용 의존성 목록, Ruff, ty, 설치기·엔진·플레이어 테스트를 실행합니다. `make audit`은 업데이트와 알려진 취약점을 확인하며 `make update`는 안정 버전으로 잠금 파일을 갱신하고 테스트합니다. 한국어 UI는 데모 명령의 `--locale ko` 또는 세션 설정의 `"locale": "ko"`로 선택하세요.

[개별 테스트 명령](README.md#development) · [의존성 관리](docs/dependencies.md) · [브라우저 검수](tools/README.md) · [디자인](assets/player/DESIGN.md) · [연주 분석 자료](references/guitar-bass-research.md) · [타격 감지 평가](docs/strings-evaluation.md)
