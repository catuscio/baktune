# 박튠 호환성 검증

2026-12-15 · Apple Silicon · macOS 27.2.1 · Python 3.12 · 합성 예제

| 대상 | 확인한 범위 | 남은 확인 |
| --- | --- | --- |
| [기존 프로젝트](../tools/check-upgrade.sh) | Astryx 적용 직전 5667142로 생성한 프로젝트를 현재 엔진에서 열었다. C/A 선택, 이력, 기존 출력 경로를 확인하고 재출력한 WAV 4개의 바이트를 대조했다. | 모든 과거 버전과 외장 SSD의 실제 녹음 |
| [드럼과 CLI](audio-compat.ko.md) | 4개 조합에서 46개 마이크 출력의 모든 PCM24 샘플 일치. 지원하지 않는 입력 10건 거부 | 드럼 보정은 고정 4/4만 지원한다. [변박 표](timing-map.ko.md)는 위치 계산 전용이다. |
| [플레이어](ui-compat.ko.md) | 재생 중 모노 전환 시 WebKit 측정 신호가 사라지는 현상을 재현했다. 고정 스테레오 출력에서 좌우를 절반씩 합산하도록 수정하고 두 채널의 솔로·모노·클릭·복귀 신호를 대조했다. | 전환 직후 60ms와 다음 전환 직전 20ms는 안정 구간 오차에서 제외한다. 하드웨어 출력, 실녹음 잔향, 전체 버튼 조합과 VoiceOver는 별도 검사다. |
| 복구 | 저장 완료 직후 테스트 앱을 강제 종료하고 재실행했다. 저장 동기화와 출력 폴더 이동 중 디스크 부족 오류를 주입해 이전 승인과 ZIP 보존, 재시도 성공을 확인했다. | 물리적 디스크 분리 및 전원 차단 |
| [AI](client-compat.ko.md) | Codex 로컬 도구 호출, Claude Code 연결, 3개 프로필과 ChatGPT 예제 플러그인의 SDK 검사 | 실제 계정의 모델 대화, Desktop UI, 웹 서비스 |
| [TLA+](../formal/README.md) | 승인 5,833개, 프로젝트 102개, 출력 복구 19개 고유 상태에서 위반 없음. 보호 조건 10개를 하나씩 해제한 검사는 모두 반례 발견 | 모델은 구현 전체와 음질을 보증하지 않는다. |

## 성능과 재현

5분 48kHz PCM24 합성 16채널에서 첫 분석 4.30초, 캐시 재사용 2.7ms였다. 같은 워커로 서로 다른 2초 편집 100건을 만드는 데 2.98초가 걸렸고 저장 공간은 약 86MiB 증가했다. 워커의 최대 RSS는 10회 시점 약 202MiB에서 100회 시점 약 215MiB로 증가했다. 최대치만 측정했으므로 장시간 메모리 누수 여부는 판단할 수 없다.

```sh
make check-p0
make check-formats
tools/check-upgrade.sh
uv run --locked --extra mcp python desktop/benchmark.py --projects --edits 100
```

[GitHub Actions](https://github.com/catuscio/baktune/actions/workflows/compatibility.yml)는 Linux와 macOS의 엔진, 이전 프로젝트, 형식 확장, TLC, Mac 빌드와 Rust 검사를 실행한다. WebKit 재생 검사는 로컬 Mac의 48kHz 출력이 필요하다. Windows와 Intel Mac, 개발 도구 없는 Mac의 설치, Apple 공증은 이번 검증에 포함하지 않았다.

## 베타 추가 검사

- [실험용 기타·베이스 출력](strings-export.ko.md)을 홈에서 연다. 준비는 CLI에서, 선택은 기존 플레이어에서 한다. Mac 앱에서 합성 기타 승인본을 읽고 단일 연주 확인 전에는 출력할 수 없는지 확인했다. 확인 후 연결 트랙 2개와 검증 기록을 생성했다. 테스트용 파일 선택기를 사용했다. 실제 Finder 선택과 권한 거절은 추가 확인 대상이다.
- 실녹음 기타 두 연주와 베이스를 분리해 A/B 비교본을 두 번 생성했다. 원본 기타의 부동소수점 형식과 서로 다른 길이 때문에 임시 PCM24 발췌본을 사용했다. 미승인 출력 차단을 확인했다. 원본 부동소수점 기타의 개별 출력과 실제 연주자의 청취 평가는 남았다.
- [이전 드럼 PCM 검사](legacy-pcm.ko.md)에서 기존 ZIP과 공통 이동 맵은 통과했다. 페이드에서 최대 한 단위 차이를 확인했으며 기존 승인 해시는 유지했다. 별도 8채널 작업 사본을 Mac 앱에서 열고 A/B/A 전환 전후 선택이 같은지 검사했다. 과거의 50ms 초과 편집을 현재 GUI에 자동으로 이관하지 않는다.
- Intel용 앱을 교차 빌드하고 Rosetta에서 합성 예제의 재생·선택·복구와 출력을 확인했다. Intel 기기나 Intel용 설치 패키지를 검증한 것은 아니다. [APFS 검사](../tools/mac/check-volume.sh)는 임시 볼륨을 분리한 상태의 원본 누락 및 캐시 오류와 재연결 후 캐시 재사용을 검증한다.
- 선택적으로 불러오는 화면을 늘려 초기 JavaScript 주 파일이 852kB에서 629kB로 줄었다. 500kB 경고는 남아 있다. [워커 검사](../desktop/check_worker.py)에서 합성 구간을 2,000회 번갈아 읽는 데 12.88초가 걸렸다. 100회와 2,000회 시점의 RSS는 각각 약 119MiB와 127MiB였다. 장시간 GUI 재생이나 외부 장치 지연은 포함하지 않는다.
- [공증과 베타 검수](beta.ko.md)에 배포 전 검사와 참여자 5명 기록지를 정리했다. 실제 계정 대화와 웹 지원 범위는 [클라이언트별 기록](client-compat.ko.md)을 참고한다.

```sh
desktop/check-mac.sh --intel
tools/mac/check-volume.sh
uv run --locked --extra mcp python desktop/check_worker.py --reads 2000
```
