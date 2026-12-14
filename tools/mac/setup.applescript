on run
    set clients to {"Codex", "Claude Desktop", "Claude Code"}
    display dialog "BakTune · 박튠" & return & return & "AI 앱을 종료한 뒤 연결할 앱과 녹음 폴더를 선택하세요. 선택한 앱은 해당 폴더와 하위 폴더의 WAV를 분석할 수 있어요. 파일 이름과 분석 결과가 AI에 전달될 수 있어요." & return & return & "처음에는 Python과 필요한 패키지를 내려받아요. 기존 연결의 녹음 폴더도 함께 바뀌어요." buttons {"취소", "계속"} default button 2 cancel button 1
    set choices to choose from list clients with prompt "연결할 앱을 선택하세요. ⌘ 키로 여러 개를 선택할 수 있어요." with multiple selections allowed
    if choices is false then return
    set sourceFolder to choose folder with prompt "이 곡의 WAV가 있는 폴더를 선택하세요"
    set cmd to "/bin/bash " & quoted form of (POSIX path of (path to resource "setup.sh")) & " " & quoted form of POSIX path of sourceFolder
    if choices contains "Codex" then set cmd to cmd & " codex"
    if choices contains "Claude Desktop" then set cmd to cmd & " desktop"
    if choices contains "Claude Code" then set cmd to cmd & " claude"
    try
        with timeout of 1800 seconds
            do shell script cmd
        end timeout
    on error msg
        display alert "설치를 마치지 못했어요" message msg as critical
        return
    end try
    display dialog "선택한 앱을 다시 열고 이렇게 말해보세요." & return & return & "박튠으로 녹음 파일 목록만 확인해줘. 아직 편집하지 마." buttons {"완료"} default button 1
end run
