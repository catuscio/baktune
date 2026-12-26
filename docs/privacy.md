# Recordings and privacy

[한국어](#ko) · [Disconnect](free-preview.md#manage)

- **Choose one song.** A new connection with the folder picker starts without recording access. Choosing a folder gives that running connection access to the WAVs in it and its subfolders. An app may reuse the connection across chats. Cancelling the picker keeps the previous selection. Switching to the example, choosing another folder or disconnecting releases it.
- **Older connections** can still share a fixed folder. Reconnect each client from the [start screen](free-preview.md#clients) to use the picker.
- **Tempo detection** samples short passages on your Mac when available. Your assistant can receive the tempo candidates when you choose a folder. The setup window reads a local activity stage and timestamp. It displays no song names, recordings or chat text.
- **[Optional analysis packs](free-preview.md#packs).** Choosing **Download** for a pack contacts GitHub and its file hosts over HTTPS. ONNX Runtime and Beat This! come from the Preview 12 release. Basic Pitch comes from Spotify’s repository at v0.4.0. The hosts may see the requested file and your IP address. Importing local files and running models work offline. Pack requests contain no recordings, file paths or chat. The connected assistant may receive analysis results and fallback status. Uninstalling through BakTune disables models and retains installed packs. Remove them in Settings first to delete them.
- The orb responds to the current stage. It uses no microphone, recording samples or chat content. Your choice of colour stays on this Mac. The GitHub mark opens a fixed repository URL in your browser without including song details.
- The [controls guide](../references/controls.md#sharing) is available through `connection_status` before choosing recordings. The assistant gets instructions and connection mode. Playhead movement, auditions, monitoring levels and unsent comparison drafts stay local. Saving a draft in a `.baktune` project does not share or approve it.
- **What your AI service receives.** Your provider may process the conversation and the results of tool calls. Choosing a folder makes relative filenames, track IDs, audio formats, durations, suggested roles and timing measurements available. When you save or open a ready project matching the connected recordings folder, BakTune automatically makes its summary available to the connected assistant. Saved decisions and version changes refresh it. It can request the song name, version, track setup, analysis summary, decisions and song notes. It can read saved choices in the example song. BakTune processes WAVs locally and sends no audio files by default. Review your provider’s retention settings and any separate file access you grant to other tools.
- **What stays sensitive?** A generated player can contain recoverable audio. Other local users with port access may hear a preview. Keep local links, reports, projects, logs and backups private. Configuration backups may contain credentials. Share only the requested deliverables.
- Song notes persist on this Mac in BakTune’s DesktopLink directory. Reopening the same project for the connected folder makes pending and confirmed notes available to the connected client. Forgetting a note removes the local copy. Earlier chat messages remain with the provider.
- Only the open matching project links. Creating a local snapshot does not send files over the network. The assistant receives metadata through tool calls.
- **Proposals → Stop sharing** stops the link for the current open project. Reopening links it again while the folder remains connected. The client still has access to the folder. Ask your assistant to disconnect the recording folder to end that access. [Disconnect and uninstall](free-preview.md#manage) removes managed connections. Projects, recordings and backups remain. Review any copies shared with your provider separately.
- **Local engine diagnostics.** Starting in Preview 11 the Mac player records the operation name, time, duration and success or failure on this Mac. Each write keeps the latest 256 entries and removes entries older than 14 days. These entries contain no audio, song names, paths or conversation text. They are never attached to feedback.

<a id="ko"></a>

## 녹음과 개인정보

- **한 곡만 고르세요.** 폴더 선택 창을 사용하는 새 연결에서는 한 곡의 폴더를 골라야 해당 폴더와 하위 폴더의 WAV에 접근할 수 있어요. AI 앱이 여러 대화에서 같은 연결을 쓸 수 있어요. 폴더 선택을 취소하면 이전 선택이 유지돼요. 예제나 다른 폴더를 고르거나 연결을 해제하면 이전 폴더 접근이 종료돼요.
- **구버전 연결**은 여러 앱이 같은 폴더를 계속 사용할 수 있어요. [시작 화면](free-preview.ko.md#clients)에서 각 앱을 다시 연결하면 대화 중에 폴더를 고를 수 있어요.
- **템포 자동 추정**을 지원하는 앱은 폴더를 고르면 Mac에서 짧은 구간을 분석해요. 템포 후보는 AI에 전달될 수 있어요. 시작 화면은 로컬에 기록된 작업 단계와 시각을 사용해요. 곡 이름이나 녹음, 대화 내용은 이 화면에 표시하지 않아요.
- **[선택 분석 팩](free-preview.ko.md#packs).** 팩의 **다운로드**를 누르면 HTTPS로 GitHub와 파일 배포 서버에 연결해요. ONNX Runtime과 Beat This!는 Preview 12 릴리스에서, Basic Pitch는 Spotify 저장소의 v0.4.0에서 받아요. 서버는 요청한 파일과 IP 주소를 볼 수 있어요. 파일 가져오기와 모델 실행은 오프라인에서도 가능해요. 팩 요청에 녹음, 로컬 경로, 대화 내용은 포함되지 않아요. 연결한 AI는 분석 결과와 기본 분석으로 전환한 상태를 받을 수 있어요. 박튠에서 앱을 제거하면 모델은 꺼지고 팩 파일은 남아요. 파일도 지우려면 먼저 설정에서 팩을 삭제하세요.
- 오브는 작업 단계에 따라 움직여요. 마이크나 녹음 데이터, 대화 내용을 사용하지 않아요. 선택한 색상은 이 Mac에만 저장해요. GitHub 로고는 브라우저에서 정해진 저장소 주소를 열어요. 곡 정보는 주소에 포함되지 않아요.
- 녹음을 고르기 전에도 AI는 `connection_status`로 [조작 안내](../references/controls.ko.md#sharing)와 연결 상태를 읽을 수 있어요. 재생 위치, 바꿔 듣기, 믹서 음량과 작성 중인 초안은 이 Mac에만 남아요. `.baktune` 프로젝트에 초안을 저장해도 공유되거나 승인되지 않아요.
- **구독 중인 AI에게 전송되는 정보**에는 대화 내용과 도구 호출 결과가 포함될 수 있어요. 폴더를 고르면 AI가 파일명과 상대 경로, 트랙 ID, 오디오 형식, 길이, 악기 역할 추정과 타이밍 측정값을 확인할 수 있어요. 연결한 녹음 폴더와 일치하고 작업할 준비가 된 프로젝트를 저장하거나 열면 연결된 AI가 프로젝트 요약을 읽을 수 있습니다. 선택이나 버전을 저장하면 요약도 자동으로 갱신됩니다. AI는 곡 이름, 버전, 트랙 구성, 분석 요약, 선택 내역과 곡 메모도 읽을 수 있어요. 예제 곡에서는 저장한 선택을 확인할 수 있어요. 박튠은 Mac에서 WAV를 처리하고 기본 설정에서는 녹음 파일을 보내지 않아요. 서비스별 보관 설정과 다른 도구에 따로 허용한 파일 접근 권한도 확인하세요.
- **어떤 파일을 보관해야 하나요?** 비교 플레이어에는 오디오가 포함될 수 있고 같은 컴퓨터에서 해당 포트에 접근하면 미리 듣기를 재생할 수 있어요. 로컬 링크, 분석 보고서, 프로젝트, 로그와 백업은 비공개로 관리하세요. 설정 백업에는 인증 정보가 포함될 수 있어요. 엔지니어에게는 요청한 결과물만 보내세요.
- 곡 메모는 Mac의 박튠 DesktopLink 폴더에 남아요. 해당 녹음 폴더에 연결된 프로젝트를 다시 열면 연결된 AI가 확인 전 메모와 확인한 메모를 읽을 수 있어요. 메모를 삭제해도 이전 AI 대화는 남아요.
- 현재 열어 둔 해당 프로젝트만 연결합니다. 요약을 만들 때 파일을 네트워크로 전송하지 않습니다. AI가 도구를 호출하면 그 결과로 요약을 읽습니다.
- **AI 제안 → 공유 중단**은 현재 열어 둔 프로젝트의 연결을 중지합니다. 녹음 폴더가 연결된 채로 프로젝트를 다시 열면 자동으로 연결됩니다. 폴더 접근까지 끝내려면 AI에게 박튠 녹음 폴더 연결을 해제해 달라고 하세요. [연결 및 설치 파일 제거](free-preview.ko.md#manage)를 해도 녹음, 프로젝트와 백업은 남아요. AI 서비스에 이미 전달된 정보는 서비스에서 따로 확인하세요.
- **로컬 엔진 진단 기록.** Preview 11부터 Mac 플레이어는 작업 종류와 실행 시각, 걸린 시간, 성공 여부를 이 Mac에 기록해요. 기록할 때마다 최근 256건만 남기고 14일이 지난 항목을 지워요. 녹음, 곡명, 파일 경로, 대화 내용은 기록하지 않으며 피드백에도 첨부하지 않아요.

## Feedback · 피드백

In a feedback-enabled build, review your message and optional category and email. The final Mac confirmation sends them over HTTPS to feedback.catuscio.dev with a random request ID. The development team uses them to review the issue and respond if requested. The inbox records the receipt time and processing status. Entries expire after 90 days. The network provider and proxy may process connection metadata, including IP address. The intake uses it temporarily for abuse prevention. Do not include sensitive details. There are no automatic attachments or retries. Local test builds use only a test receiver on this Mac. Your assistant can open a draft without song access and cannot submit through MCP or read the inbox.

피드백을 지원하는 빌드에서는 본문과 선택한 분류·이메일을 검토하고 Mac 확인 창에서 전송을 결정합니다. 전송하면 임의 요청 ID와 함께 HTTPS로 feedback.catuscio.dev에 전달됩니다. 개발팀은 피드백 검토와 요청한 답장에만 사용합니다. 수신함에 접수 시각과 처리 상태가 기록되며 접수 90일 후 자동 삭제됩니다. 네트워크 제공자와 프록시가 IP 주소 등 연결 정보를 처리할 수 있으며 접수 서버는 남용 방지를 위해 일시적으로 사용합니다. 민감한 정보는 적지 마세요. 자동 첨부와 자동 재전송은 없습니다. 로컬 테스트 빌드는 이 Mac의 테스트 수신기만 사용합니다. AI는 곡 접근 없이 초안을 열 수 있고 MCP로 제출하거나 수신함을 읽을 수 없습니다.
