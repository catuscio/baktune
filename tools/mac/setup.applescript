on run
    set tasks to {"예제 선택만 AI에 연결", "설치 또는 녹음 폴더 변경", "이 버전으로 업데이트", "박튠 연결 및 설치 파일 제거"}
    set actionList to choose from list tasks with title "BakTune · 박튠" with prompt "연결한 AI 앱을 모두 종료하고 작업을 선택하세요." default items {item 1 of tasks}
    if actionList is false then return
    set task to item 1 of actionList
    set cmd to "/bin/bash " & quoted form of (POSIX path of (path to resource "setup.sh"))
    if task is item 4 of tasks then
        display dialog "모든 앱의 박튠 연결을 해제하고 설치기가 관리하는 스킬과 실행 파일을 휴지통으로 옮깁니다. 녹음, 비교본, 설정 백업과 직접 수정한 스킬은 유지합니다." buttons {"취소", "제거"} default button 1 cancel button 1
        set cmd to cmd & " --remove"
        set resultText to "연결을 해제했어요. 비교본과 백업은 ~/Library/Application Support/BakTune에 남아 있어요. 설치 앱은 필요할 때 직접 휴지통으로 옮기세요."
    else if task is item 3 of tasks then
        set cmd to cmd & " --update"
        set resultText to "업데이트했어요. 기존 녹음 폴더와 앱 연결을 유지했어요. AI 앱을 다시 열어 주세요."
    else
        set clients to {"Codex", "Claude Desktop", "Claude Code"}
        set choices to choose from list clients with prompt "⌘ 키로 여러 앱을 선택할 수 있어요. 처음에는 Python과 필요한 패키지를 내려받아요." with multiple selections allowed
        if choices is false then return
        if task is item 1 of tasks then
            display dialog "모든 박튠 연결을 예제 전용으로 바꿉니다. AI는 Paper Lanterns에서 선택한 버전과 다시 듣기 상태만 조회할 수 있어요. 실제 녹음 폴더는 연결하지 않아요." buttons {"취소", "계속"} default button 2 cancel button 1
            set cmd to cmd & " --demo"
            set resultText to "선택한 앱을 다시 열고 이렇게 말해보세요." & return & return & "박튠 demo_decisions로 예제에서 내가 고른 두 버전을 알려 줘."
        else
            set sourceFolder to choose folder with prompt "이 곡의 WAV가 있는 폴더를 선택하세요"
            display dialog (POSIX path of sourceFolder) & return & return & "기존 연결을 포함한 모든 박튠 연결에서 이 폴더와 하위 폴더의 WAV를 분석할 수 있어요. 파일 이름과 분석 결과가 AI에 전달될 수 있어요." buttons {"취소", "연결"} default button 2 cancel button 1
            set cmd to cmd & " " & quoted form of POSIX path of sourceFolder
            set resultText to "선택한 앱을 다시 열고 이렇게 말해보세요." & return & return & "박튠으로 녹음 파일 목록만 확인해 줘. 아직 편집하지 마."
        end if
        if choices contains "Codex" then set cmd to cmd & " codex"
        if choices contains "Claude Desktop" then set cmd to cmd & " desktop"
        if choices contains "Claude Code" then set cmd to cmd & " claude"
    end if
    try
        with timeout of 1800 seconds
            set notes to do shell script cmd
        end timeout
    on error msg
        display alert "작업을 마치지 못했어요" message msg as critical
        return
    end try
    if notes is not "" then set resultText to resultText & return & return & notes
    display dialog resultText buttons {"완료"} default button 1
end run
