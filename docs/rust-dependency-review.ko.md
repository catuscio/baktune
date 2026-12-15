# BakTune의 Rust 전환과 의존성 호환성

조사 기준은 커밋 `55b015b`와 [uv.lock](../uv.lock)이다. 현재 권장안은 **앱과 저장 공간 관리는 Rust로 만들고, 기존 녹음의 분석과 승인본 출력은 고정된 Python 환경에서 계속 실행**하는 것이다. 사용자가 Python을 직접 설치하지 않아도 되도록 앱이 실행 환경을 관리할 수 있다.

## 전환 경계

| 현재 의존성 | 실제 쓰임 | Rust 후보와 확인할 조건 |
|---|---|---|
| NumPy 2.5.5 | 채널별 배열, 이동 창, 백분위수, 반올림, FFT | PCM 버퍼는 슬라이스로 표현 가능하다. [RealFFT](https://docs.rs/realfft/latest/realfft/)는 역변환도 정규화하지 않으므로 기타·베이스 자기상관 계산에서 길이 보정이 필요하다. 32비트와 64비트 계산 경로를 구분한다. |
| SciPy 1.18.1 signal | 타격 검출, 위상, 크로스페이드 경계 평가 | [sci-signal](https://docs.rs/sci-signal/latest/sci_signal/) 0.2.0에 필터와 피크 검출 함수가 있다. 검출 조건, 필터 계수, 양방향 필터의 패딩과 초기값은 별도 대조가 필요하다. |
| SciPy ndimage | 이동 평균과 중앙값으로 주변 소리의 크기 추정 | [fill_audit.py](../scripts/fill_audit.py)의 길이 13, origin 6인 과거 구간 평균과 [events.py](../scripts/core/events.py)의 길이 101, nearest 경계 처리를 보존한다. |
| SciPy optimize | [연주 평가](../scripts/performance.py)에서 예상 음과 실제 타격을 일대일 배정 | [직사각형 할당 문제](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linear_sum_assignment.html)를 지원하는 [Rust 후보](https://docs.rs/rumenx-assign/latest/rumenx_assign/)가 있다. 누락 처리용 열과 동점에서 선택한 타격까지 비교한다. |
| 자체 WAV 처리 + 선택형 SoundFile 0.14.0 | [audio_io.py](../assets/player/audio_io.py)가 WAV와 WAVEX를 직접 처리한다. 다른 형식에만 선택적으로 libsndfile을 쓴다. | [hound](https://docs.rs/hound/3.5.1/hound/) 3.5.1의 일반 IEEE float 판독 경로는 32비트만 허용한다. 기존 64비트 지원을 유지하려면 보완이 필요하다. AIFF와 FLAC은 선택 기능으로 분리한다. |
| MCP 1.30.0 선택 설치 | stdio 도구 5개와 악기별 workflow 프롬프트 | [공식 Rust SDK](https://github.com/modelcontextprotocol/rust-sdk)로 이전 가능성을 검토한다. 기존 도구 이름, 입력 스키마, 오류, 프롬프트와 녹음 폴더 접근 범위를 비교한다. |

CLI와 스킬 설치기도 Python 실행 경로를 갖고 있다. 데스크톱만 전환하면 [CLI](../baktune), [스킬 배포](../tools/install_skill.py), [Mac 설치기](../tools/mac/setup.sh)는 Python을 계속 사용한다. Ruff와 ty는 개발용이다.

## 합성 음원으로 확인한 차이

기본 데모의 raw WAV 네 개에 [analyze.events](../scripts/analyze.py)를 실행했다. 같은 SciPy에서 `find_peaks`의 거리와 돌출도 조건만 제거하고 최종 후보 개수를 비교했다. 역할은 kick, snare, oh, oh 순서다.

| 마이크 | 기존 조건 | 조건 제거 |
|---|---:|---:|
| 킥 | 11 | 56 |
| 스네어 | 8 | 101 |
| 오버헤드 L | 31 | 31 |
| 오버헤드 R | 31 | 31 |

이는 조건을 생략했을 때의 영향이다. Rust 라이브러리의 정확도 측정은 아니다. sci-signal 0.2.0의 `find_peaks(x)`는 국소 최댓값을 찾는다. [SciPy의 조건 적용 순서](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.find_peaks.html)를 재현해야 하며 현악기 검출에는 위치마다 달라지는 돌출도 하한도 필요하다.

## PCM24 반올림 비교

Rust 1.95.0과 NumPy 2.5.5로 정수 n이 -4096부터 4095까지인 x = (n + 0.5) / 2²³ 값을 비교했다. 반올림 경계만 고른 합성 입력이므로 실제 녹음의 오류율로 해석할 수 없다.

- [delivery.codes](../scripts/delivery.py)는 2²³을 곱하고 가장 가까운 짝수로 동점을 처리한다. Rust의 round()와 4,096개가 달랐고 round_ties_even()과는 모두 일치했다.
- 일반 WAV 작성기는 2³¹ 배율에서 짝수 반올림한 뒤 하위 8비트를 버린다. 같은 순서의 Rust 연산과 모두 일치했다. 최종 출력은 미리 구한 정수 코드를 왼쪽으로 8비트 이동해 전달하므로 두 변환 경로를 구분해야 한다.

## 이전 순서와 판정

1. 프로젝트 목록, 원본 참조, 캐시 정리부터 Rust로 구현한다. 캐시 키에 원본 해시, 작업 조건, 구간과 연산에 필요한 앞뒤 여유, 엔진 및 알고리즘 버전을 포함한다. 승인 기록은 캐시와 분리한다.
2. 같은 편집 계획을 양쪽 엔진에서 렌더링한다. 원본 보존 구간, 채널 순서, PCM24 코드, 미리듣기 WAV 해시, 승인한 구간의 해시와 변조 거부 동작을 [출력 테스트](../scripts/test_delivery.py)로 대조한다. 차이가 있는 기존 프로젝트는 원래 엔진에서 연다.
3. 실제 연주에서 고스트 노트, 롤, 플램, 긴 잔향과 구간 경계의 타격을 대조한다. 검출 시점과 개수, 추천 구간, 누락 판정이 왜 바뀌는지 확인한다.
4. 같은 Mac에서 설치 전체 크기, 첫 분석 시간, 반복 분석 시간, 최대 메모리를 측정한 뒤 분석 엔진 전환을 결정한다. 현재 조사는 성능 비교나 실제 녹음 검증을 포함하지 않는다.
