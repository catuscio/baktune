on run
    set tasks to {"예제 선택만 AI에 연결", "설치 또는 녹음 폴더 변경", "이 버전으로 업데이트", "박튠 연결 및 설치 파일 제거", "AI 없이 오디오 엔진 준비"}
    set actionList to choose from list tasks with title "BakTune Connect · 박튠" with prompt "박튠과 연결한 AI 앱을 종료하세요. 처음 설치할 때 약 55MB를 내려받아요. 여유 공간 500MB 이상을 권장해요." default items {item 1 of tasks}
    if actionList is false then return
    set task to item 1 of actionList
    set cmd to "/bin/bash " & quoted form of (POSIX path of (path to resource "setup.sh"))
    set stepText to "오디오 엔진을 내려받고 실행을 확인하고 있어요"
    if task is item 4 of tasks then
        display dialog "모든 앱의 박튠 연결을 해제하고 설치기가 관리하는 스킬과 실행 파일을 휴지통으로 옮깁니다. 녹음, 비교본, 설정 백업과 직접 수정한 스킬은 유지합니다." buttons {"취소", "제거"} default button 1 cancel button 1
        set cmd to cmd & " --remove"
        set stepText to "연결을 해제하고 설치 파일을 정리하고 있어요"
        set resultText to "연결을 해제했어요. 비교본과 백업은 ~/Library/Application Support/BakTune에 남아 있어요. 앱은 필요할 때 직접 휴지통으로 옮기세요."
    else if task is item 3 of tasks then
        set cmd to cmd & " --update"
        set resultText to "업데이트했어요. 기존 녹음 폴더와 앱 설정을 유지했어요. 앱을 다시 열어 주세요."
    else if task is item 5 of tasks then
        set cmd to cmd & " --engine"
        set resultText to "오디오 엔진이 준비됐어요. 기존 AI 설정은 유지했어요. BakTune에서 녹음을 열어 보세요."
    else
        set clients to {"Codex", "Claude Desktop", "Claude Code"}
        set labels to {}
        set checks to {"test -d /Applications/Codex.app || test -d ~/Applications/Codex.app || command -v codex", "test -d /Applications/Claude.app || test -d ~/Applications/Claude.app", "command -v claude"}
        repeat with i from 1 to 3
            set clientName to item i of clients
            try
                do shell script "export PATH=$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH; " & item i of checks
                set clientName to clientName & "  ·  설치 감지"
            end try
            set end of labels to clientName
        end repeat
        set choices to choose from list labels with prompt "설정할 앱을 선택하세요. 별도 경로에 설치한 앱도 고를 수 있어요. ⌘ 키로 여러 앱을 선택할 수 있어요." with multiple selections allowed
        if choices is false then return
        if task is item 1 of tasks then
            display dialog "모든 박튠 연결을 예제 전용으로 바꿉니다. AI는 Paper Lanterns에서 선택한 버전과 다시 듣기 상태만 조회할 수 있어요. 실제 녹음 폴더는 연결하지 않아요." buttons {"취소", "계속"} default button 2 cancel button 1
            set cmd to cmd & " --demo"
            set resultText to "설정을 저장했어요. 선택한 앱을 다시 열고 다음 질문으로 연결을 확인하세요." & return & return & "박튠 demo_decisions로 예제에서 내가 고른 두 버전을 알려 줘."
        else
            set sourceFolder to choose folder with prompt "이 곡의 WAV가 있는 폴더를 선택하세요"
            display dialog (POSIX path of sourceFolder) & return & return & "기존 연결을 포함한 모든 박튠 연결에서 이 폴더와 하위 폴더의 WAV를 분석할 수 있어요. 파일 이름과 분석 결과가 AI에 전달될 수 있어요." buttons {"취소", "연결"} default button 2 cancel button 1
            set cmd to cmd & " " & quoted form of POSIX path of sourceFolder
            set resultText to "설정을 저장했어요. 선택한 앱을 다시 열고 다음 질문으로 연결을 확인하세요." & return & return & "박튠으로 녹음 파일 목록만 확인해 줘. 아직 편집하지 마."
        end if
        if choices contains (item 1 of labels) then set cmd to cmd & " codex"
        if choices contains (item 2 of labels) then set cmd to cmd & " desktop"
        if choices contains (item 3 of labels) then set cmd to cmd & " claude"
    end if
    repeat
        set progress total steps to -1
        set progress description to stepText
        set progress additional description to "처음에는 인터넷 속도에 따라 몇 분 정도 걸릴 수 있어요."
        try
            with timeout of 1800 seconds
                set notes to do shell script cmd
            end timeout
            exit repeat
        on error msg number errNum
            if errNum is -128 then return
            set progress description to ""
            if (length of msg) > 480 then set msg to "…" & text -480 thru -1 of msg
            display alert "작업을 마치지 못했어요" message ("인터넷과 저장 공간을 확인한 뒤 다시 시도하세요. 다른 폴더를 고르려면 취소하고 다시 열어 주세요." & return & return & msg) as critical buttons {"취소", "다시 시도"} default button 2 cancel button 1
        end try
    end repeat
    set progress total steps to 1
    set progress completed steps to 1
    if notes is not "" then set resultText to resultText & return & return & notes
    display dialog resultText buttons {"완료"} default button 1
end run
