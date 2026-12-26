"""Localize known worker errors at the UI boundary. Preserve raw CLI diagnostics."""

import errno
import re

# Only translate exact engine messages. Do not rewrite arbitrary filenames or values.
_EN = {
    "곡 정보가 바뀌었어요. 최신 작업을 다시 열어 주세요.": "The song changed. Reopen the latest session.",
    "이 곡의 원본 폴더를 박튠에서 연결한 뒤 AI 앱을 다시 여세요.": "Connect the original WAV folder for this song in BakTune, then reopen your AI app.",
    "구간 안에서 대상 마디를 선택하세요.": "Choose a target bar within the section.",
    "선택한 음의 시작 위치를 확인하세요.": "Check the start of the selected note.",
    "감지한 음과 마디·박이 달라요. 다시 분석하고 음을 선택하세요.": "The detected note and beat differ. Analyze again and select the note.",
    "드럼, 기타, 베이스 중 작업할 악기를 선택하세요.": "Choose drums, guitar or bass.",
    "이 악기의 연주 방식을 다시 선택하세요.": "Choose a playing style for this instrument.",
    "작업할 연주를 한 트랙 이상 선택하세요.": "Select at least one recording to edit.",
    "한 번의 연주를 동시에 녹음한 트랙끼리만 묶어 주세요.": "Link only recordings made at the same time from one performance.",
    "작업할 악기와 선택한 트랙의 역할을 확인하세요.": "Check the instrument and the roles of the selected tracks.",
    "지원하지 않는 작업입니다.": "This action is unavailable.",
    "잘못된 작업 또는 버전 ID입니다.": "Check the job or version ID.",
    "캐시 드라이브를 다시 연결하거나 위치를 변경하세요.": "Reconnect the cache drive or choose a different location.",
    "작업을 취소했어요.": "Operation cancelled.",
    "박튠 프로젝트 폴더를 다시 선택하세요.": "Select the BakTune project folder again.",
    "프로젝트 내부 링크를 제거하세요.": "Remove symbolic links inside the project.",
    "이 곡의 WAV 폴더를 선택하세요.": "Choose the folder containing the WAV files for this song.",
    "같은 이름으로 인식되는 파일이 있어요. 이름을 구분해 주세요.": "Give each file a distinct name.",
    "프로젝트 기록이 손상되었습니다.": "The project history is damaged.",
    "버전 내용이 바뀌었습니다. 기존 기록을 확인하세요.": "This version changed. Check its history.",
    "원본 목록이 바뀌었습니다.": "The source list changed.",
    "다른 창에서 변경되었습니다. 다시 열어 주세요.": "The project changed in another window. Reopen it.",
    "사용하지 않은 .baktune 이름을 지정하세요.": "Choose an unused .baktune name.",
    "1마디 시작점이 0인 4/4 고정 템포 녹음과 BPM을 확인하세요.": "Check the BPM and first downbeat. Use a tempo map for meter changes.",
    "폴더의 파일 목록이 바뀌었어요. 다시 불러와 주세요.": "Files in this folder changed. Reload it.",
    "추정 템포가 만료됐어요. BPM을 직접 확인해 주세요.": "This tempo estimate expired. Confirm the BPM manually.",
    "같은 연주를 녹음한 드럼 트랙을 하나 이상 선택하세요.": "Select one or more drum tracks recorded together.",
    "기준 악기를 다시 선택하세요.": "Select the reference instrument again.",
    "원본 WAV를 확인하세요.": "Check the source WAV.",
    "분석할 마이크를 선택하세요.": "Choose a microphone for analysis.",
    "원본을 다시 연결하고 분석하세요.": "Relink the source recordings before analysis.",
    "이미 존재하는 버전입니다.": "This version already exists.",
    "다시 연결할 트랙을 선택하세요.": "Choose a track to relink.",
    "내용이 달라요. 같은 원본 파일을 선택하세요.": "The recording differs. Select the original file.",
    "분석에 실패했습니다. 트랙 형식과 사용 가능한 디스크 공간을 확인하세요.": "Analysis failed. Check the track formats and free disk space.",
    "분석 중 원본이 바뀌었어요. 다시 확인해 주세요.": "The recording changed during analysis. Check it again.",
    "잘못된 내장 파일 경로입니다.": "Check the embedded file path.",
    "프로젝트 밖의 캐시 폴더를 선택하세요.": "Choose a cache folder outside the project.",
    "같은 버전 이름에 다른 내용이 있어요.": "This version name already refers to different content.",
    "복사한 원본을 검증하지 못했어요.": "Could not verify the copied recording.",
    "원본 위치와 파일을 다시 확인해 주세요.": "Check the source files and their locations.",
    "프로젝트가 변경됐어요. 다시 열어 주세요.": "The project changed. Reopen it.",
    "중단된 작업이 있어요. 보정안을 변경하거나 이전 작업을 복구하세요.": "A previous job was interrupted. Restore it or change the edit.",
    "선택 파일 크기를 확인하세요.": "Check the decision file size.",
    "다른 곡 또는 버전의 선택 기록이에요.": "The decisions belong to a different song or version.",
    "선택 기록 개수가 달라요.": "The number of decisions changed.",
    "기존 선택 이력이 바뀌었어요.": "The previous decisions changed.",
    "선택과 이력이 달라요.": "The selection differs from its history.",
    "선택 기록 크기를 확인하세요.": "Check the decision history size.",
    "트랙 순서가 달라졌어요.": "The track order changed.",
    "저장할 폴더를 선택해 주세요.": "Choose a destination folder.",
    "프로젝트 내 exports 폴더를 사용하세요.": "Use the exports folder inside the project.",
    "선택 이력을 확인하세요.": "Check the decision history.",
    "승인 취소 기록을 확인하세요.": "Check the approval undo history.",
    "출력 파일을 확인하세요.": "Check the exported files.",
    "이 보정안의 엔진 버전을 확인하세요.": "Check the engine version used for this edit.",
    "잘못된 프로젝트 버전이에요.": "Check the project version.",
    "이전 선택 이력을 확인하세요.": "Check earlier decisions.",
    "다른 창에서 선택을 바꿨어요. 다시 열어 주세요.": "Decisions changed in another window. Reopen the project.",
    "완성본은 읽기 전용입니다.": "The final mix is read-only.",
    "원본 파일을 다시 연결해 주세요.": "Relink the source files.",
    "원본 파일이 변경됐어요.": "The source file changed.",
    "렌더 도중 원본이나 프로젝트가 변경됐어요.": "The recording or project changed during rendering.",
    "버전이 변경됐어요.": "This version changed.",
    "선택이 바뀌었어요. 다시 내보내 주세요.": "Decisions changed. Export again.",
    "이미 존재하는 결과물이에요.": "This export already exists.",
    "다른 버전의 완성본이에요.": "This export belongs to a different version.",
    "한 번에 1~100개 구간을 지정하세요.": "Choose 1–100 sections at a time.",
    "구간 안의 초 단위 위치를 지정하세요.": "Enter a time in seconds within the section.",
    "이동량이 구간 길이를 넘어요.": "The shift exceeds the section length.",
    "최소 한 샘플 이상 이동해 주세요.": "Move at least one sample.",
    "이동할 타격 앞뒤에 여유가 필요해요. 구간을 한 마디 늘려 주세요.": "Include another bar to leave room on both sides of the hit.",
    "구간을 20초 이하로 나눠 주세요.": "Split the range into sections of 20 seconds or less.",
    "각 구간에 1~8개 보정안을 지정하세요.": "Provide 1–8 edits per section.",
    "앞 마디를 포함해 20초 이하가 되도록 구간을 줄여 주세요.": "Keep the section under 20 seconds including the preceding bar.",
    "선택한 구간 안에서 타격을 지정하세요.": "Choose a hit within the selected section.",
    "시작 순서대로 겹치지 않는 구간을 지정하세요.": "Choose non-overlapping sections in chronological order.",
    "동일한 보정안이 있어요.": "Two edits are identical.",
    "편집 경계가 겹쳐요. 인접 구간을 하나로 합쳐 주세요.": "Edit boundaries overlap. Merge the adjacent sections.",
    "4/4박자의 1~4박을 선택하세요.": "Select beats 1–4 in 4/4.",
    "BakTune에서 녹음 폴더를 연결한 뒤 다시 시도하세요.": "Connect a recording folder in BakTune and retry.",
}

_KO = {
    "Expected integer": "정수를 입력해 주세요.",
    "Expected finite number": "숫자를 입력해 주세요.",
    "Expected BAR:QUARTER_BPM:METER such as 1:120:4/4.": "마디:BPM:박자 순서로 입력하세요. 예를 들어 1:120:4/4입니다.",
    "Use BAR:BPM:METER strings.": "마디:BPM:박자 순서로 입력하세요.",
    "Use 1–32 beats and 20–400 quarter notes per minute.": "분자는 1~32, 4분음표 기준 BPM은 20~400으로 입력하세요.",
    "Start at 1 and list unique changes in increasing bar order within the song.": "1마디부터 시작해 변경 지점을 마디 순으로 한 번씩 입력하세요.",
    "Provide 1–256 changes starting at bar 1.": "1마디부터 시작하는 변경점 1~256개를 입력하세요.",
    "Check the first downbeat frame against recording length.": "첫 박 위치가 녹음 길이 안에 있는지 확인하세요.",
    "A tempo change falls outside the recording.": "템포 변경 위치가 녹음 길이를 넘어요.",
    "Check the bar number in the tempo map.": "템포 맵의 마디 번호를 확인하세요.",
    "Position precedes the first downbeat.": "선택 위치가 첫 박보다 앞에 있어요.",
    "Tempo map exceeds 10,000 bars.": "템포 맵은 10,000마디까지 지원해요.",
    "Invalid BPM": "BPM을 확인해 주세요.",
    "Choose guitar or bass": "기타 또는 베이스를 선택하세요.",
    "Check tempo (30–300 BPM)": "BPM을 30~300으로 입력하세요.",
    "Confirm linked takes": "함께 편집할 트랙이 같은 연주인지 확인하세요.",
    "Choose a nonzero move within the selected bars": "선택한 구간 안에서 0이 아닌 이동량을 지정하세요.",
    "Move at least one sample": "최소 한 샘플 이상 이동해 주세요.",
    "Choose 1–100 sections": "구간을 1~100개 선택하세요.",
    "Analyze the selected bars again": "선택한 마디를 다시 분석하세요.",
    "Reopen the latest decisions": "최신 승인 기록을 다시 여세요.",
    "Approve every section before export": "모든 구간을 승인한 뒤 내보내세요.",
    "Confirm the same sources": "처음 선택한 원본인지 확인하세요.",
    "Choose original files and folders without symlinks.": "링크를 제외하고 실제 파일과 폴더를 선택하세요.",
    "Use settings and approvals up to 4 MiB each.": "설정과 승인 기록은 파일당 4MiB까지 지원해요.",
    "Choose a guitar or bass export comparison and its decisions.": "기타나 베이스의 비교본과 해당 승인 기록을 선택하세요.",
    "Choose absolute paths to the performance and backing files.": "연주 파일과 반주 파일의 전체 경로를 지정하세요.",
    "Recheck the settings and confirm the performance.": "설정을 다시 살펴보고 같은 연주인지 확인하세요.",
    "Choose a destination outside the comparison folder.": "비교본 폴더 밖에 저장하세요.",
    "Keep one performance and channel order for every section.": "모든 구간에서 같은 연주와 채널 순서를 유지하세요.",
    "Check the bar range.": "마디 범위를 확인하세요.",
    "Confirm one guitar or bass performance. Separate doubles.": "같은 연주의 트랙만 묶고 따로 연주한 더블은 분리하세요.",
    "Choose disjoint, ordered sections": "겹치지 않는 구간을 시간 순으로 선택하세요.",
    "Use aligned WAVs with mono/stereo PCM24 or float32 performance tracks": "시작점과 길이가 같은 모노·스테레오 PCM24 또는 32비트 부동소수점 WAV를 사용하세요.",
    "Choose at least one section": "구간을 하나 이상 선택하세요.",
    "Use one common source origin": "원본 시작점을 통일하세요.",
    "Keep the same performance and channel order": "같은 연주와 채널 순서를 유지하세요.",
    "Incorrect performance channel count": "연주 채널 수를 확인하세요.",
    "Check sample rate and available audio": "샘플레이트와 사용 가능한 녹음 길이를 확인하세요.",
    "Invalid window or shift": "구간 길이와 이동량을 확인하세요.",
    "Need an audible phrase with quiet handles on every channel": "연주가 들리고 모든 채널의 앞뒤가 조용한 구간을 선택하세요.",
    "Need a longer transition or lower source peak": "접합에 필요한 여유가 부족해요. 더 긴 구간을 선택하세요.",
    "Transition intersects a protected attack": "접합 위치가 보호된 타격과 겹쳐요.",
    "Stretch needs more room": "늘이기에 필요한 여유가 부족해요. 앞뒤 구간을 더 포함하세요.",
    "Check tempo and subdivisions per bar": "템포와 마디별 세분화 수를 확인하세요.",
    "Select up to 20 seconds at 8–192 kHz": "8~192kHz 음원에서 최대 20초까지 선택하세요.",
    "Duplicate performance path": "같은 연주 파일이 두 번 선택됐어요.",
    "Check aligned mono or stereo exports": "모노·스테레오 WAV의 시작점과 길이를 맞춰 주세요.",
    "Use distinct absolute source files without symlinks": "서로 다른 원본 WAV의 실제 경로를 선택하세요.",
    "Settings changed. Check them again.": "설정이 바뀌었어요. 다시 확인하세요.",
    "Settings or decisions changed. Check them again.": "설정이나 승인이 바뀌었어요. 다시 확인하세요.",
    "Wrong project, source, or approval snapshot": "프로젝트와 원본, 승인 기록이 일치하는지 확인하세요.",
    "Cannot reproduce the original comparison. Review again.": "비교본을 재현할 수 없어요. 다시 검토하세요.",
    "Output differs from the approved performance": "출력본과 승인한 연주가 달라요.",
    "Approvals changed. Check them again.": "승인이 바뀌었어요. 다시 확인하세요.",
    "Source, manifest or decisions changed during export": "출력 중에 원본, 설정 또는 승인 기록이 바뀌었어요.",
    "Output format mismatch": "출력 파일 형식이 달라요.",
    "Unexpected change outside the review": "비교 구간 밖의 소리가 바뀌었어요.",
    "Invalid float32 render": "32비트 부동소수점 출력 검증에 실패했어요.",
    "Expected mono or stereo PCM24 or float32 WAV": "모노 또는 스테레오 24비트 PCM 또는 32비트 부동소수점 WAV를 선택하세요.",
    "Expected mono or stereo PCM24 WAV": "모노 또는 스테레오 24비트 PCM WAV를 선택하세요.",
    "Backing source changed": "반주 원본이 바뀌었어요.",
    "Source format or hash changed": "원본 형식이나 내용이 바뀌었어요.",
    "Invalid source": "원본 음원을 확인하세요.",
    "Fade overload": "페이드에서 허용 레벨을 넘었어요. 접합 위치를 바꿔 주세요.",
    "Unsafe edit or source handles": "편집할 위치와 앞뒤 원본 길이를 확인하세요.",
    "Last edit must return to zero delay": "마지막 편집은 원래 타이밍으로 돌아와야 해요.",
    "Unknown section": "해당 구간을 찾을 수 없어요.",
    "Input digest changed": "원본 내용이 바뀌었어요.",
    "Source changed while preparing": "비교본을 만드는 동안 원본이 바뀌었어요.",
    "Choose an original group.json": "처음 만든 group.json 파일을 선택하세요.",
    "Choose a new .baktune destination": "새 .baktune 프로젝트를 저장할 곳을 고르세요.",
    "Check source sample rates and lengths": "원본의 샘플레이트와 길이를 확인하세요.",
    "Channel order or source changed during import": "가져오는 동안 채널 순서나 원본이 바뀌었어요.",
}

_EN_PATTERNS = (
    (
        r"(\d+)마디에는 (\d+)박이 있어요\. 박 위치를 확인해 주세요\.",
        "Bar {0} has {1} beats. Check the beat position.",
    ),
    (r"(\d+)마디가 녹음 길이를 넘어요\.", "Bar {0} extends past the recording."),
    (
        r"공간이 (\d+) MB 더 필요해요\. 다른 저장 위치를 선택하세요\.",
        "Free another {0} MB or choose a different destination.",
    ),
    (
        r"(.+)에 (\d+) MB가 더 필요해요\. 저장 위치를 바꿔 주세요\.",
        "Free another {1} MB on {0} or choose another location.",
    ),
    (
        r"(.+)의 형식 또는 길이가 달라요\. DAW에서 같은 시작·끝과 (\d+)Hz로 다시 내보내세요\.",
        "{0} differs in format or length. Export it with the same start and end at {1} Hz.",
    ),
    (
        r"(.+)은 모노 또는 스테레오 24비트 PCM 또는 32비트 부동소수점 WAV로 다시 내보내거나 묶음에서 빼세요\.",
        "Export {0} as a mono or stereo 24-bit PCM or 32-bit float WAV or remove it from the group.",
    ),
    (
        r"(.+) · 모노 또는 스테레오 24비트 PCM 또는 32비트 부동소수점 WAV로 다시 내보내 주세요\.",
        "Export {0} as mono or stereo 24-bit PCM or 32-bit float WAV.",
    ),
    (
        r"(.+) · 같은 샘플레이트와 시작·끝 지점으로 다시 내보내 주세요\.",
        "Export {0} at the same rate with the same start and end.",
    ),
    (r"(.+) 파일을 중복 선택했습니다\.", "You selected {0} twice."),
    (r"(.+)의 역할을 확인하세요\.", "Check the role for {0}."),
    (r"(.+) 파일을 확인하세요\.", "Check the file {0}."),
    (r"(.+) 링크 폴더는 열 수 없습니다\.", "Cannot open the linked folder {0}."),
    (
        r"(.+) 파일이 작업 중 바뀌었습니다\.",
        "The file changed during the operation · {0}",
    ),
    (
        r"파일이 변경됐어요\. 다시 확인하세요 · (.+)",
        "The file changed. Check again · {0}",
    ),
    (r"원본이 변경됐어요 · (.+)", "The recording changed · {0}"),
    (
        r"아직 확인할 구간이 있어요 · (.+)\. 원본 위치도 확인하세요\.",
        "Review sections {0} and check source locations.",
    ),
    (r"(\d+)번 구간의 승인 기록을 확인하세요\.", "Check approval for section {0}."),
    (
        r"(\d+)번 구간의 음원이 달라졌어요\. 다시 들어 주세요\.",
        "Audio changed in section {0}. Listen again.",
    ),
    (
        r"(\d+)번 구간의 비교 음원이 변경됐어요\. 다시 생성하세요\.",
        "Rebuild the changed preview for section {0}.",
    ),
)
_KO_PATTERNS = (
    (
        r"Resolve section (\d+) (?:first|before exporting\.)",
        "{0}번 구간을 승인하고 다시 듣기 표시를 해제하세요.",
    ),
    (
        r"Approval hash mismatch in section (\d+)",
        "{0}번 구간의 승인본과 음원이 달라요.",
    ),
    (
        r"Need exactly one mono or stereo PCM24 source matching (.+)",
        "{0}에 해당하는 모노 또는 스테레오 PCM24 원본 하나를 지정하세요.",
    ),
    (
        r"Bars (\d+)–(\d+) cannot fit a complete review\. No edits imported\.",
        "{0}~{1}마디는 한 비교 구간에 담을 수 없어 편집을 가져오지 않았어요.",
    ),
)


def message(exc: Exception, locale: str | None) -> str:
    """Translate only at dispatch time. Legacy callers can omit the locale."""
    raw = str(exc) or type(exc).__name__
    if locale not in ("en", "ko"):
        return raw
    if isinstance(exc, OSError):
        label = None
        if isinstance(exc, FileExistsError):
            label = (
                "이미 존재하는 경로예요. 다른 이름을 선택하세요.",
                "This path already exists. Choose another name.",
            )
        elif isinstance(exc, FileNotFoundError):
            label = (
                "파일이나 폴더를 찾지 못했어요. 위치를 확인하세요.",
                "File or folder missing. Check the location.",
            )
        elif isinstance(exc, PermissionError):
            label = (
                "파일 또는 폴더의 접근 권한을 확인하세요.",
                "Check file or folder permissions.",
            )
        elif exc.errno == errno.ENOSPC:
            label = (
                "저장 공간이 부족해요. 여유 공간을 확인하세요.",
                "Free up storage and try again.",
            )
        if label:
            path = exc.filename or (raw if exc.errno is None else None)
            return label[locale == "en"] + (f" · {path}" if path else "")
    lookup, patterns = (_EN, _EN_PATTERNS) if locale == "en" else (_KO, _KO_PATTERNS)
    if raw in lookup:
        return lookup[raw]
    for pattern, translated in patterns:
        if match := re.fullmatch(pattern, raw, re.DOTALL):
            return translated.format(*match.groups())
    return raw
