# Mac에 박튠 설치하기

[English](free-preview.md) · Preview 5 · Apple M 시리즈 Mac · macOS 13 이상 · Apple 미공증 시험판

**녹음이 있는 Mac에서 박튠을 설정하고, AI에게 플레이어를 열어 달라고 하세요.** 녹음 파일이 없어도 예제 곡으로 시작할 수 있어요.

[설치](#install) · [예제 듣기](#demo) · [내 녹음 연결](#ai) · [문제 해결](#help) · [업데이트와 삭제](#manage)

<a id="clients"></a>

## 지금 어디서 AI를 쓰세요?

**웹이나 휴대폰** · 채팅에서 설치 안내를 받을 수 있어요. 일반 ChatGPT·Claude 웹 대화에서는 Preview 5로 Mac 폴더를 열 수 없어요. Mac에서 쓸 AI 앱에 로그인하세요. [Mac용 Claude 받기](https://claude.ai/download) · [웹 연결과 Mac 연결의 차이](https://support.claude.com/en/articles/11725091-when-to-use-desktop-and-web-connectors)

<a id="chatgpt"></a>
<a id="claude"></a>

| 지금 쓰는 AI | 박튠에서 체크할 항목 | **설정을 저장했어요**가 뜨면 |
| --- | --- | --- |
| Mac용 Claude | **Claude Desktop** | 앱을 다시 열고 Mac의 도구를 쓸 수 있는 새 대화를 시작하세요. |
| Mac용 Codex | **ChatGPT (Codex)** | Codex를 다시 열고 이 Mac에서 새 대화를 시작하세요. |
| Mac용 ChatGPT | **ChatGPT (Codex)** | 로컬 Codex 도구가 있을 때만 시도하세요. 없다면 Codex나 Claude Desktop을 쓰세요. |
| 터미널의 Codex | **ChatGPT (Codex)** | Codex를 다시 열고 `/mcp` 목록에서 `baktune`을 확인하세요. |
| 터미널의 Claude Code | **Claude Code** | Claude Code를 다시 열고 `/mcp` 목록에서 `baktune`을 확인하세요. |

계정과 회사·학교의 설정에 따라 도구 사용이 제한될 수 있어요. [ChatGPT의 로컬 Codex 연결](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)은 Preview 5에서 아직 실사용 검증 전이에요.

<details>
<summary>이미 Claude Code를 쓰고 있고 브라우저에서 계속하고 싶다면</summary>

박튠을 연결한 Mac의 Claude Code에서 `/remote-control`을 입력하고 표시된 링크를 여세요. Mac과 세션은 켜 두세요. [Claude Code Remote Control](https://code.claude.com/docs/en/remote-control)은 박튠에서 검증 전이니 예제부터 확인하세요.

</details>

<a id="install"></a>

## 맥에 설치하기

1. Mac에서 [**박튠 Preview 5 무료 다운로드**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.5/BakTune-preview-arm64.zip)를 누르세요. 처음 설치할 때는 인터넷이 필요해요.
2. **Finder → 다운로드**에서 **BakTune-preview-arm64.zip**을 더블클릭하세요. 이미 **BakTune** 폴더가 보이면 다음으로 넘어가세요.
3. **BakTune** 폴더를 통째로 왼쪽 **응용 프로그램**에 끌어다 놓으세요.
4. AI 앱을 **⌘Q**로 종료하세요. 터미널이라면 AI 세션을 종료하세요. **응용 프로그램 → BakTune** 폴더에서 **BakTune**을 더블클릭하면 **어떤 AI와 작업할까요?** 화면이 열려요.

<details>
<summary>선택 사항 · 다운로드한 ZIP이 배포본과 같은지 확인하기</summary>

[**SHA256SUMS**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.5/SHA256SUMS)와 원본 ZIP을 다운로드 폴더에 보관하세요. 파일명은 그대로 두고 터미널에 아래 한 줄을 붙여 넣으세요.

```sh
cd ~/Downloads && shasum -a 256 -c SHA256SUMS
```

OK가 나오면 다운로드한 파일이 배포본과 같다는 뜻이에요. 일치하지 않으면 중단하세요. 이 검사로 앱의 안전성을 확인할 수는 없어요.

</details>

<a id="security"></a>

## 첫 실행이 차단됐나요?

바로 열렸다면 [예제 듣기](#demo)로 넘어가세요. 아래는 Mac에 표시되는 문구와 버튼을 옮긴 안내 그림이에요.

**Apple이 악성 코드가 없음을 확인할 수 없다고 할 때만** 아래 순서를 참고하세요. 악성 코드가 발견됐거나 앱이 손상됐다면 열지 마세요.

**1.** 첫 경고에서 맨 아래 **완료**를 누르세요.

<img src="../screenshots/install/blocked.ko.svg" width="460" alt="완료">

**2.**  → **시스템 설정 → 개인정보 보호 및 보안**에서 아래로 내려 **보안**을 찾으세요. 위 링크에서 받은 BakTune.app을 신뢰할 때만 오른쪽 **그래도 열기**를 누르세요.

<img src="../screenshots/install/security.ko.svg" width="460" alt="그래도 열기">

<details>
<summary>‘그래도 열기’가 안 보여요</summary>

BakTune을 다시 더블클릭하고 **완료**를 누른 뒤 이 화면으로 돌아오세요. 버튼은 실행을 시도한 뒤 약 1시간 동안 표시돼요. 계속 안 보이면 [Apple 안내](https://support.apple.com/ko-kr/102445)를 확인하세요.

</details>

**3.** 다시 물어보면 가운데 **그래도 열기**를 누르세요.

<img src="../screenshots/install/confirm.ko.svg" width="460" alt="그래도 열기">

**4.** **Touch ID**로 인증하세요. 암호로 인증하려면 **암호 사용…**을 눌러 Mac 관리자 암호를 입력하세요.

<img src="../screenshots/install/authenticate.ko.svg" width="460" alt="암호 사용…">

<a id="demo"></a>

## 예제 듣기

1. 왼쪽에서 [사용할 AI 앱](#clients)을 체크하세요. 오른쪽에서 **예제 곡 → 예제로 연결 → 계속**을 누르세요. 연결된 모든 앱이 예제 전용으로 바뀌어요.
2. **설정을 저장했어요**가 보이면 **요청 복사**를 누르세요. AI 앱을 다시 열고 새 대화에 아래 문장을 붙여 넣어 보내세요.

   > 박튠으로 예제 곡을 열어 줘. 내가 고른 뒤 선택을 확인해 줘.

3. **Paper Lanterns**가 열리면 파형 아래 **▶**를 누르세요. **A 원본**, **B 박에 맞춤**, **C 느낌 유지**를 번갈아 들어 보세요.
4. 마음에 드는 버전을 승인하면 **✓**가 붙어요. 원본 A를 골라도 돼요. AI에게 내가 고른 버전을 확인해 달라고 해 보세요.

![예제 곡 Paper Lanterns의 C 버전을 듣는 화면](../screenshots/hero-ko.jpg)

<a id="setup"></a>
<a id="ai"></a>

## 내 녹음 연결하기

1. **Finder** · 한 곡의 WAV 복사본을 한 폴더에 모으세요. 모든 트랙의 시작점과 샘플레이트를 맞추고, 늦게 들어오는 악기 앞의 무음도 남겨 두세요.

   모노 또는 스테레오 WAV(24비트 PCM 또는 32비트 float, 22.05~384 kHz)를 사용하세요. 같이 움직일 파일끼리는 길이도 같아야 해요. 반주는 끝점이 달라도 돼요.

   | 폴더 예시 | 넣을 파일 |
   | --- | --- |
   | `내 곡/드럼` | `킥.wav`, `스네어.wav`, `오버헤드 L.wav`, `오버헤드 R.wav` |
   | `내 곡/기타` | `기타 DI.wav`, `기타 앰프.wav`, `더블.wav` |
   | `내 곡/베이스` | `베이스 DI.wav`, `베이스 앰프.wav` |

   파일명은 자유롭게 정하세요. 위 예시에서는 **내 곡** 폴더를 선택하면 세 악기를 함께 들을 수 있어요.

2. **박튠** · 플레이어와 AI 앱을 종료하세요. BakTune을 다시 열거나 **연결 설정으로**를 누르세요. 왼쪽에서 앱을 체크하고 **내 녹음 폴더 → 폴더 선택**을 누르세요.

   ![왼쪽에서 AI 앱을 체크하고 오른쪽에서 내 녹음 폴더 선택](../screenshots/preview3-connect.ko.png)

3. 곡 폴더를 고르세요. 연결된 모든 AI 앱이 하위 폴더의 WAV까지 읽을 수 있어요. 파일명과 분석값은 AI 서비스로 전달될 수 있어요. 폴더 이름과 WAV 개수를 확인하고 **계속**을 누르세요.
4. **설정을 저장했어요**가 뜨면 **요청 복사**를 누르세요. AI 앱을 다시 열고 새 대화에 아래 문장을 붙여 넣어 보내세요.

   > 박튠으로 녹음 목록을 확인하고 내 곡을 열어 줘. 아직 편집하지 마.

플레이어에서 곡 이름과 **녹음 목록**을 확인하세요. [플레이어가 안 열려요](#help)

<a id="source"></a>
<a id="drums"></a>
<a id="strings"></a>

## 드럼·기타·베이스 비교하고 내보내기

1. **드럼**, **기타**, **베이스** 중 하나를 고르세요. 같은 연주를 동시에 녹음한 파일만 체크하세요. 기타와 베이스는 음을 찾기 쉬운 파일부터 고르세요.
2. 원하는 파일이 안 보이면 **다른 파일 보기 · 역할 변경**을 여세요. 같은 연주와 시작점인지 물으면 확인하세요.
3. **템포 (BPM)** 및 **타이밍 기준**을 정하고 **작업 저장 → AI 제안 → 분석하고 공유**를 누르세요. 이미 분석했다면 **현재 상태 공유**를 누르세요.
4. 베이스를 골랐다면 AI에게 “박튠에서 공유한 곡의 베이스가 킥과 잘 맞는지 보고, 한 구간만 플레이어로 보내 줘.”라고 해 보세요.
5. **연결 확인과 제안 받기 → 비교 → 비교본 만들기**를 누르세요. A(원본), B(전체 이동), C(절반 이동)를 들어 보세요. 구간마다 하나를 승인하고 표시된 연결부는 한 번 더 들어 보세요.
6. **‹ 작업으로 → 내보내기 → 작업 폴더에 출력**을 누르면 개별 WAV와 **Drums.zip**, **Guitar.zip**, **Bass.zip** 중 해당 악기의 ZIP이 생겨요. **완성본 듣기**로 확인하고 원본과 작업 폴더는 보관하세요.

따로 연주한 트랙은 **‹ 곡 목록 → 다른 연주 시작**으로 이어 가세요.

<details>
<summary>어떤 파일을 같이 움직여야 하나요?</summary>

- **드럼** · 같은 연주를 담은 킥, 스네어, 오버헤드, 룸을 함께 고르세요.
- **기타** · 같은 연주의 DI와 앰프는 묶으세요. 따로 연주한 더블은 각각 작업하세요.
- **베이스** · 같은 연주의 DI와 앰프를 묶으세요. 킥에 맞추고 싶다면 킥을 타이밍 기준으로만 고르세요.

</details>

<a id="manage"></a>

## 업데이트와 삭제

[Preview 5를 직접 내려받아](#install) 업데이트하세요. 이전 화면은 [Preview 4 가이드](https://github.com/catuscio/baktune/blob/v0.1.0-preview.4/docs/free-preview.ko.md)에서 볼 수 있어요.

1. 작업을 저장하고 플레이어와 AI 앱을 종료하세요. 기존 BakTune 폴더는 다른 곳에 보관하세요. BakTune Connect도 있다면 함께 옮기세요.
2. 새 BakTune을 응용 프로그램으로 옮긴 뒤 열고 **관리 → 이 버전으로 업데이트 → 계속**을 선택하세요. 이전에 AI를 연결하지 않았다면 [내 녹음 연결](#ai)부터 진행하세요.
3. AI 앱을 다시 열어 예제 또는 녹음이 열리는지 확인하세요. 확인 후 이전 버전만 휴지통으로 옮기세요. 이전 설치 도우미에서 연결 제거를 누르면 새 연결도 해제됩니다.

완전히 삭제하려면 새 BakTune에서 **관리 → 박튠 연결 및 설치 파일 제거 → 제거 확인**을 실행한 뒤 BakTune을 휴지통으로 옮기세요. 프로젝트와 설정 백업은 남아요. 백업에는 인증 정보가 있을 수 있으니 공유하지 마세요.

<a id="help"></a>

## 플레이어가 안 열려요

- **설정을 저장했어요**는 연결 정보를 기록했다는 뜻이에요. 연결한 AI가 플레이어를 열면 **플레이어 연결 확인**으로 바뀌어요. 각 계정의 연결을 따로 확인하지는 않아요.
- **AI가 박튠을 못 찾아요** · [선택한 앱](#clients)을 확인하고 완전히 종료한 뒤 Mac에서 새 대화를 시작하세요. 회사·학교 계정이라면 로컬 도구를 쓸 수 있는지 확인하세요.
- **다른 곡이 보이거나 파일이 빠졌어요** · 작업을 멈추고 WAV가 들어 있는 폴더를 확인한 뒤 [다시 연결하세요](#ai). 채팅에 녹음, 설정 파일이나 인증 정보를 붙여 넣지 마세요.

[첫 실행 경고](#security) · [업데이트 또는 연결 해제](#manage) · [검증 범위](verification.md)
