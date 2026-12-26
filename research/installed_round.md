# Local Mac upgrade / 로컬 Mac 업데이트

2026-12-26, Apple silicon. Existing development installation `02d1165`
exited normally. Swapped to the locally built and ad hoc signed preview
`d9c814b` after package verification and the isolated three-project upgrade
exercise. Relaunched and compared the active connection's planner, beat
decoder, waveform script and skill to the installed source. All matched.
No public distribution, remote push or notarization.

기존 설치본을 정상 종료했다. 패키지 확인과 격리된 프로젝트 세 건의 이전
검증 후 로컬 개발판으로 교체했다. 다시 연 뒤 실제 연결에서 사용하는 계획기,
박자 디코더, 파형 스크립트와 스킬이 새 앱과 일치했다. 공개 배포, 원격 푸시,
공증은 하지 않았다.

| Local development / 개발판 | c8f7e17 | d9c814b |
|---|---:|---:|
| ZIP bytes | 40,532,451 | 39,360,384 |
| App bytes | 97,179,573 | 96,002,764 |
| Cold wall ms / 첫 호출 | 9,465 | 9,331 |
| Cold CPU ms / 첫 호출 CPU | 17,395 | 16,803 |
| Warm wall ms / 반복 호출 | 0.961 | 0.991 |
| Regrid ms / 그리드 변경 | 119.17 | 117.13 |
| Peak MiB after regrid / 최대 메모리 | 206.97 | 203.52 |

Run [runtime_cost.py](runtime_cost.py) with the candidate and prior bundles,
`--minutes 15 --channels 12 --repetitions 4 --bridge`. Alternating order,
31 warm requests per process. Medians for synthetic PCM24 at 44.1 kHz,
no active model. Both builds returned 7,746 events with identical hits
and summary hashes on initial, repeat and regrid. The first two pairs
under parallel research load, old first, gave 11.39 vs 13.14 s for cold
requests. Repeating after compute jobs ended reversed that difference.
Do not infer a meaningful cold speedup or regression from this spread.
Memory is child process peak RSS, excluding the UI. No long-term leak
guarantee. See the [component timings](round_results.md).

15분 12채널 합성 PCM24, 44.1kHz, 선택 모델 비활성 상태로 새 버전부터
순서를 교대해 각 네 번 실행했다. 프로세스마다 반복 요청 31회다. 두 버전
모두 7,746개 이벤트를 반환했고 각 단계의 타격 및 요약 해시가 일치했다.
병렬 연구 중 기존 버전부터 두 쌍을 실행했을 때는 첫 요청이 11.39초와
13.14초였다. 부하를 줄이자 방향이 바뀌었으므로 최초 분석의 유의미한
가속이나 저하를 주장할 수 없다. 메모리는 UI를 제외한 하위 프로세스의
최댓값이며 장기 누수 여부까지 보장하지 않는다.

## Repeated calls / 반복 호출

`python research/session_soak.py /Applications/BakTune.app` used an
isolated home with 5 minutes of 12-channel synthetic audio. Peak RSS went
from 185.28 to 185.30 MiB over 1,000 identical requests, with one job
and 311,950 bytes. The next 60 distinct tempo grids took peak RSS to
186.75 MiB and retained 61 separate jobs totaling 18,819,531 bytes.
Those job IDs remain addressable during the connection. This short
stress run cannot rule out a longer-term leak.

5분 12채널 합성 세션을 격리된 홈에서 반복했다. 동일 요청 1,000회 동안
최대 RSS는 185.28→185.30MiB, 작업 한 건의 파일은 311,950바이트였다.
이후 템포를 60번 바꾸자 최대 186.75MiB, 61건 합계 18,819,531바이트가
됐다. 연결 중 다시 조회할 수 있는 별도 작업들이며 장기 누수 여부는 미확인이다.
