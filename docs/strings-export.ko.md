# 실험용 기타·베이스 개별 트랙 출력

비교본에서 고른 편집을 원래 길이의 기타 또는 베이스 WAV에 적용하는 개발용 CLI다. 기존 `guitar.py`와 `bass.py`로 만든 청취 전용 비교본에는 개별 트랙 검증 정보가 없다. 출력 시험을 하려면 이 도구로 새 비교본을 만들고 다시 선택해야 한다. 데스크톱 앱과 MCP에는 이 출력 기능을 노출하지 않는다.

## 한 연주만 선택하기

아래는 고정 템포 4/4에서 마디 5~6에 들어 있는 기타 프레이즈를 10ms 앞당기는 예다. 시작과 끝에 충분한 무음이 있어야 한다. 모든 입력은 절대 경로이며 시작점, 길이, 샘플레이트가 일치해야 한다. 출력 대상은 모노 또는 스테레오 PCM24 WAV다.

```json
{
  "song": "연습곡",
  "locale": "ko",
  "instrument": "guitar",
  "same_performance": true,
  "bpm": 120,
  "sections": [
    {
      "first": 5,
      "last": 6,
      "title": "첫 프레이즈",
      "target": "/Volumes/Music/DI.wav",
      "linked": ["/Volumes/Music/Amp.wav"],
      "backing": {"드럼": "/Volumes/Music/Drums.wav"},
      "ms": -10
    }
  ]
}
```

`same_performance`는 사용자가 직접 확인한다. 동시에 녹음한 DI와 앰프처럼 같은 연주에 한해 `linked`를 넣는다. 다른 테이크와 기타 더블은 별도 요청으로 분리한다. 각 구간의 대상 파일과 순서는 같아야 한다. 한 번에 최대 8개 파일에 같은 편집을 적용한다. 베이스는 `instrument`에 `bass`를 사용한다.

## 비교와 출력

```sh
uv run python scripts/strings_export.py prepare spec.json comparison
```

`comparison/index.html`에서 원본 또는 보정안을 듣고 각 구간에서 직접 선택한다. 다시 듣기 표시를 모두 해제한 뒤 상세 정보에서 승인 기록을 내려받는다.

```sh
uv run python scripts/strings_export.py export spec.json comparison snapshot.json isolated
```

출력은 입력 순서대로 `guitar-01.wav`, `guitar-02.wav`처럼 생성된다. 트랙마다 원래 채널 수를 유지한다. 청취 볼륨과 반주를 제외한다. `receipt.json`에 편집 위치와 검증 해시가 남는다. 기존 출력 경로는 덮어쓰지 않는다.

출력 전 원본과 설정으로 비교본을 재생성한다. 원본·반주·설정·비교본·승인 해시가 달라지거나 접합부 경고가 있으면 중단한다. 새 파일에서 승인 구간은 전체 채널의 PCM24 해시로 검사하고 구간 밖은 원본 샘플과 직접 대조한다. 검사 후에만 결과 폴더를 공개한다. 플레이어 변경으로 예전 비교본을 재현하지 못하면 재검토가 필요하다.

macOS에서 합성 스테레오 기타와 연결된 모노 트랙, 모노 베이스, 다른 연주 확인 누락, 구간 중복, 반주 변경, 선택 오류와 덮어쓰기 거부를 시험했다. `test_strings*.py` 10개, `test_delivery.py` 15개, `test_song_review.py` 8개가 통과했다. 실연 기타·베이스의 주법과 잔향을 청취한 평가는 남아 있다.
