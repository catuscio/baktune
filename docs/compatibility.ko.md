# 박튠 호환성 검증

2026-12-15 · Apple Silicon · macOS 27.2.1 · Python 3.12 · 합성 예제

| 대상 | 확인한 범위 | 남은 확인 |
| --- | --- | --- |
| [기존 프로젝트](../tools/check-upgrade.sh) | Astryx 적용 직전 5667142로 생성한 프로젝트를 현재 엔진에서 열었다. C/A 선택, 이력, 기존 출력 경로를 확인하고 재출력한 WAV 4개의 바이트를 대조했다. | 모든 과거 버전과 외장 SSD의 실제 녹음 |
| [드럼과 CLI](audio-compat.ko.md) | 4개 조합에서 46개 마이크 출력의 모든 PCM24 샘플 일치. 지원하지 않는 입력 10건 거부 | 변박·템포 변화는 지원 대상 밖이다. 기타·베이스 독립 출력은 실험 CLI에 한정한다. |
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
