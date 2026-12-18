# Mac에 박튠 설치하기

[English](free-preview.md) · Apple M 시리즈 Mac · macOS 13 이상 · Preview 12

[다운로드](#install) · [첫 실행 경고](#security) · [AI 앱 연결](#clients) · [내 녹음](#ai) · [선택 분석 팩](#packs) · [업데이트](#manage)

<a id="install"></a>

## 1. 박튠 열기

1. 녹음이 있는 Mac에서 [**박튠 무료 다운로드**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/BakTune-preview-arm64.zip)를 누르세요. 분석 엔진이 앱에 들어 있어서 오프라인에서도 준비할 수 있어요. 클라우드 AI와 업데이트 다운로드에는 인터넷이 필요해요.
2. **Finder → 다운로드**에서 **BakTune-preview-arm64.zip**을 더블클릭하세요. 이미 **BakTune** 폴더가 보이면 다음으로 넘어가세요.
3. **BakTune** 폴더를 통째로 왼쪽 **응용 프로그램**으로 끌어 놓으세요.
4. **응용 프로그램 → BakTune**에서 **BakTune** 앱을 더블클릭하세요.

이 시험판은 Apple 공증을 받지 않았어요. 배포처를 신뢰하고 위 링크에서 직접 받은 파일일 때만 계속하세요.

<details>
<summary>선택 사항 · 다운로드한 ZIP이 배포본과 같은지 확인하기</summary>

[**SHA256SUMS**](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/SHA256SUMS)와 원본 ZIP을 다운로드 폴더에 보관하세요. 파일명은 그대로 두고 터미널에 아래 한 줄을 붙여 넣으세요.

```sh
cd ~/Downloads && shasum -a 256 -c SHA256SUMS
```

OK가 나오면 다운로드한 파일이 배포본과 같다는 뜻이에요. 일치하지 않으면 중단하세요. 이 검사로 앱의 안전성을 확인할 수는 없어요.

</details>

<a id="security"></a>

## 첫 실행이 차단됐나요?

바로 열렸다면 [AI 앱 연결하기](#clients)로 넘어가세요. 아래는 Mac에 표시되는 문구와 버튼을 옮긴 안내 그림이에요.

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

<a id="clients"></a>
<a id="chatgpt"></a>
<a id="claude"></a>

## 2. AI 앱 연결하기

![박튠 시작 화면에 요청문, 복사 아이콘, ChatGPT와 Claude 버튼이 보입니다.](../screenshots/preview6/home-ko.png)

1. **ChatGPT로 시작하기** 또는 **Claude로 시작하기**를 누르세요. **Mac 앱 받기**가 보이면 눌러 공식 앱을 설치하고 로그인한 뒤 박튠으로 돌아오세요.
2. 박튠이 선택한 앱에 연결을 등록해요. 종료 안내가 뜨면 AI 앱에서 작업을 저장하고 **⌘Q**로 종료한 뒤 같은 버튼을 다시 누르세요.
3. 새 대화에 적힌 요청을 확인하고 직접 보내세요. 입력칸이 비면 박튠의 요청 옆 **복사 아이콘**을 누르고 대화에 **⌘V**로 붙여 넣으세요. 악기를 이미 정했다면 “기타부터 봐 줘”처럼 덧붙이세요.

ChatGPT는 [로컬 Codex 도구](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)를 쓸 수 있는 Mac 앱이 필요해요. Claude는 [Mac용 Claude](https://claude.com/download)를 쓰세요. 계정이나 조직 설정에 따라 로컬 도구가 제한될 수 있어요. [연결 확인](#help)

<details>
<summary>웹, 휴대폰이나 터미널에서 쓰고 있어요</summary>

- 일반 ChatGPT·Claude 웹 대화와 휴대폰에서 설치 안내를 받을 수 있어요. 녹음 폴더를 열 때는 녹음이 있는 Mac의 로컬 연결이 필요해요.
- 터미널은 박튠 오른쪽 위 **설정 → 터미널 연결**에서 **Codex CLI** 또는 **Claude Code**를 연결하세요. 터미널에서 에이전트를 다시 시작하고 `/mcp`에 `baktune`이 보이면 첫 화면의 요청을 붙여 넣으세요.
- Mac에 연결된 Claude Code 세션은 [Remote Control](https://code.claude.com/docs/en/remote-control)로 브라우저에서 조작할 수도 있어요. 박튠과의 조합은 실계정 검증 전이에요. Mac을 켜 둬야 하며 폴더 선택과 청취는 Mac에서 진행해요.

</details>

<a id="demo"></a>

**녹음 없이 체험하려면** 첫 요청 대신 “박튠 예제 곡을 열어 줘”라고 보내세요. 예제 곡에서 ▶를 누르고 A·B·C를 번갈아 들은 뒤 마음에 드는 버전을 승인해 보세요. 예제에서는 내보내기가 없어요.

<a id="setup"></a>
<a id="ai"></a>

## 3. 내 녹음 열기

1. 한 곡의 WAV를 한 폴더에 모으세요. 같이 들을 반주도 넣으세요. 파일명은 자유예요. 하위 폴더까지 읽으니 다른 곡이나 백업은 빼세요.
2. AI가 박튠을 호출하면 Mac에서 폴더 선택 창이 열려요. 곡 폴더를 고르고 폴더 이름과 WAV 개수를 확인한 뒤 **계속**을 누르세요. [파일 이름과 분석값은 AI 서비스로 전달될 수 있어요.](privacy.md#ko)
3. 어떤 악기를 다듬을지 말하지 않았다면 드럼·기타·베이스 중 하나를 알려 주세요. 트랙 구분이 맞는지 확인하고, 같은 연주를 동시에 녹음한 파일과 템포, 박자를 맞출 기준을 알려 주세요.
4. 플레이어에서 구성을 확인하세요. **구성 확인하기**가 보이면 눌러 제안을 불러오세요. 분석을 함께 보려면 **분석 결과와 트랙 이름을 연결한 AI에 공유하기**를 체크하고 **저장하고 전체 분석**을 누르세요.

![연주와 시작점, 분석 결과 공유 여부를 확인하는 화면](../screenshots/preview6/consent-ko.png)

<details>
<summary>어떤 WAV를 같이 움직이나요?</summary>

모든 트랙을 같은 시작점과 샘플레이트로 내보내세요. 앞의 무음도 남기세요. 모노·스테레오 WAV(24비트 PCM 또는 32비트 float, 22.05~384 kHz)를 사용하세요. 같이 움직일 파일은 길이도 같아야 해요. 반주는 끝점이 달라도 돼요.

- **드럼**은 같은 연주의 킥, 스네어, 오버헤드, 룸 등을 함께 고르세요.
- **기타**는 같은 연주의 DI와 앰프를 묶고 따로 친 더블은 따로 작업하세요.
- **베이스**는 같은 연주의 DI와 앰프를 묶으세요. 킥에 맞추려면 킥은 타이밍 기준으로만 고르세요.

</details>

<a id="source"></a>
<a id="drums"></a>
<a id="strings"></a>

## 4. 듣고 결정하기

1. 분석이 끝나면 AI에게 “곡 전체에서 먼저 들을 구간 세 곳을 짚어 줘”라고 해 보세요. 차이가 큰 음도 의도한 연주일 수 있어요.
2. “첫 번째 구간을 같이 보자. 살짝 당겨서 비교해 줘”라고 요청하세요. **AI 따라가기**를 켜면 AI가 살펴보는 구간과 새 제안이 보여요. 재생 중이면 멈춘 뒤 **새 제안 듣기**를 누르세요.

![AI와 함께 살펴보는 구간과 파형](../screenshots/preview6/passage-ko.png)

3. ▶를 누르고 **A 원본**, **B 제안한 만큼 이동**, **C 절반 이동**을 들어보세요. 이동량에 따라 선택지 수가 달라져요. 연결부와 잔향도 들어본 뒤 구간마다 원하는 버전을 승인하세요. 변경한 내용을 AI와 다시 보려면 **AI와 비교본 공유**를 누르세요.
4. **‹ 작업으로 → 내보내기 → 작업 폴더에 출력**을 누르세요. 개별 WAV와 악기별 ZIP이 생겨요. **완성본 듣기**로 확인하고 원본과 작업 폴더는 보관하세요.

![원본과 보정본의 이동량과 연결부 검사 결과](../screenshots/preview6/checks-ko.png)

다른 연주는 **‹ 곡 목록 → 다른 연주 시작**에서 이어 가세요.

<a id="packs"></a>

## 선택 분석 팩

기본 분석과 편집, 내보내기는 팩 없이 사용할 수 있어요. 팩을 쓰려면 Apple Silicon과 macOS 14 이상이 필요해요. 박튠 **설정 → 선택 분석 팩**에서 ONNX Runtime과 원하는 모델을 차례로 설치한 뒤 모델의 **켜기**를 누르세요. 박자 모델은 한 번에 하나만 켤 수 있고 기타 모델은 함께 사용할 수 있어요.

**다운로드**를 누른 항목만 GitHub에서 받아요. 실행 환경과 두 박자 모델은 박튠 Preview 12 릴리스에서, Basic Pitch는 Spotify의 공식 저장소에서 받아요. 파일이 있다면 **가져오기**로 오프라인 설치할 수 있어요. `runtime.zip`은 압축을 풀지 마세요. 박튠은 각 파일의 크기와 SHA-256을 확인합니다.

| 항목 | 파일 | MB |
| --- | --- | ---: |
| ONNX Runtime | [runtime.zip](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/runtime.zip) | 12.11 |
| Beat This! Small | [small0.onnx](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/small0.onnx) | 9.99 |
| Beat This! Full | [final0.onnx](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/final0.onnx) | 82.59 |
| Basic Pitch | [nmp.onnx](https://raw.githubusercontent.com/spotify/basic-pitch/v0.4.0/basic_pitch/saved_models/icassp_2022/nmp.onnx) | 0.23 |

[라이선스와 출처](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/Analysis-Packs-NOTICES.txt) · [릴리스 팩 3종 체크섬](https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/Analysis-Packs-SHA256SUMS.txt)

분석은 Mac에서 실행돼요. 모델이 실패하면 박튠이 알리고 기본 분석을 사용해요. 템포가 두 배나 절반으로 들리면 직접 박자를 확인하세요. **끄기**는 파일을 남기고 **삭제 → 삭제 확인**은 설치된 파일을 지워요. 실행 환경을 삭제하면 모든 모델이 꺼져요. 이미 승인한 연주와 직접 지정한 박자는 유지돼요.

## 이전 작업 열기

AI 앱을 연결한 뒤 박튠 시작 화면에서 **최근 작업 이어하기**를 누르세요. 다른 곡은 **프로젝트 열기**에서 최근 목록을 확인하거나 **녹음 또는 작업 열기**로 저장한 `.baktune` 폴더를 선택하세요.

**예전 드럼 편집 가져오기**에서는 원본 WAV 폴더를 열고 템포와 첫 박을 확인한 뒤 기존 출력의 `group.json`을 선택하세요. **새 프로젝트로 저장**하면 승인 내역을 복사하지 않고 비교안을 만듭니다. 기타와 베이스는 **기타·베이스 비교 복원**을 선택하세요.

세션 기록이 손상되면 박튠이 마지막으로 저장한 기록과 원본 목록을 검증해요. 복구할 수 있으면 버전을 확인하고 **기록 복원**을 누르세요. 손상된 기록은 따로 보관합니다. 이전 프로젝트는 다음에 새 기록을 저장하면 복원 사본이 생겨요.

<a id="manage"></a>

## 업데이트와 연결 해제

Preview 9 이하는 위 링크로 Preview 12 버전을 직접 설치하세요. Preview 10부터는 작업을 저장하고 플레이어와 AI 앱을 닫은 뒤 **BakTune → 업데이트 확인…**을 누르세요. 서명된 새 프리뷰가 있으면 **다운로드 및 설치**를 선택하세요. 박튠이 파일을 검증하고 앱을 교체한 뒤 기존 연결을 갱신하고 다시 열립니다. 쓰기 권한이 있는 응용 프로그램 폴더에서 실행하세요.

앱을 옮겼다면 이전 창을 종료하고 새 위치에서 박튠을 한 번 여세요. 기존 연결을 자동으로 갱신해요. 박튠이 같은 위치에서 실행 중이면 열려 있던 창이 앞으로 와요.

오브 설정에서 **피드백 보내기**를 선택하거나 AI에게 초안을 요청하세요. 이메일 없이도 보낼 수 있고 Mac에서 확인한 뒤 전송돼요. [개인정보 안내](privacy.md)

- **직접 업데이트**하려면 작업을 저장하고 플레이어와 AI 앱을 종료하세요. 이전 앱을 따로 옮기고 [새 버전을 설치](#install)하세요. 새 앱의 **설정 → 이 버전으로 업데이트**는 기존 연결 방식을 유지해요. 대화 중에 폴더를 고르려면 사용하는 앱마다 [연결 버튼](#clients)을 한 번씩 누르세요. 새 버전이 열리면 이전 앱만 휴지통에 넣으세요.
- **현재 곡 연결을 해제**하려면 AI에게 “박튠에서 이 녹음 폴더 연결을 해제해 줘”라고 하세요. **공유 중단**은 프로젝트 요약 공유만 멈춰요.
- **삭제**하려면 새 앱의 **설정 → 제거 확인**에서 제거를 완료하고 앱을 휴지통에 넣으세요. 녹음, 프로젝트와 설정 백업은 남아요. 백업에는 인증 정보가 있을 수 있어요. 앱을 제거하면 모델은 꺼지고 파일은 남아요. 용량을 확보하려면 설정에서 팩을 먼저 삭제하세요.

<a id="help"></a>

## 창이 안 열려요

“박튠 연결 상태를 확인해 줘”라고 하세요. 도구가 없다면 작업을 저장하고 AI 앱을 **⌘Q**로 종료한 뒤 박튠에서 해당 앱 버튼을 다시 누르세요. 일반 웹 대화에서는 Mac 창이 뜨지 않아요. [검증 범위](verification.md) · [자세한 사용법](advanced.ko.md)
