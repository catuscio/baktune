# Evidence and release checks

[Mac guide](free-preview.md) · [Architecture](architecture.md) · [Test commands](developer.md#development)

## Local checks

### Lite Orb · Development after Preview 14 / Preview 14 이후 개발판

The desktop source pins [Lite Orb v0.1.1](https://github.com/catuscio/lite-orb/releases/tag/v0.1.1)
at the commit recorded in `desktop/src/lite-orb/REVISION`. Production builds
use the local files. No network access or second checkout is needed to
render the orb. BakTune retains its own palette preferences, waveform colors,
transition animation and settings UI. Its balanced profile caps the backing
texture at 512 px and the draw target at 30 fps. The controller observes
browser frame delays, not direct GPU load. No energy savings measured.

To update, check out a trusted Lite Orb revision beside this repository,
run `npm ci && npm test` there, then run `desktop/update-lite-orb.sh` here.
Use `--check` to compare without replacing files. The desktop build, 19 Node
tests and Korean and English WebKit setup probes at 820 × 588 passed,
including WebGL loss in a hidden window, recovery and palette switching.

데스크톱 개발판은 Lite Orb v0.1.1을 로컬에 고정해 사용한다. 실행 중 별도
다운로드는 없다. 박튠에서 팔레트 설정과 파형 색상, 전환 효과, 설정 화면을
관리한다. 최대 512px, 목표 30fps 이내에서 브라우저 프레임 지연에 맞춰
조절한다. GPU 사용량과 배터리 절감량은 측정하지 않았다. 빌드와 Node
테스트 19건, 한영 WebKit 설정 시험을 통과했다. 숨겨진 창의 WebGL 손실과
복구, 팔레트 변경도 확인했다. 공개 Preview 14에는 이 변경이 포함되지 않는다.

### Preview 14 · Settings probe / 설정 화면 검사

The Preview 13 setup probe failed locally and on macOS CI when the licenses
button separated the removal row from the feedback area. The probe now
locates the localized removal button in Settings and waits for the terminal
control independently of the row count. Both Korean and English passed
`desktop/check-setup.sh` locally at 820 × 588. This script runs only in
probe builds. The shipped controls and audio engine are unchanged.

Preview 13에서 라이선스 버튼 추가 후 제거 항목과 피드백 영역의 인접 여부를
검사하던 테스트가 로컬과 macOS CI에서 실패했다. 수정 후에는 언어별 제거 버튼
이름을 확인하고 설정 행 수와 관계없이 터미널 버튼을 기다린다. 820 × 588에서
한국어와 영어 설정 시험을 모두 통과했다. 테스트 전용 코드로 배포 앱의 조작
방식과 오디오 엔진은 그대로다.

[Preview 12 checklist](timing-todo.md) · [Preview 12 package checks](#preview-12-package-checks) · [Preview 11](#preview-11-package-checks)

### December 26, 2026 · Player and optional pack / 플레이어와 선택 팩

Local development after `582caa6`. Compare its extracted player directory
with this tree using `node research/player_cost.mjs OLD assets/player`.
Across 120 synthetic wipe moves, mock canvas strokes fell from 15,240 to
450 in the regular view and 7,680 to 414 in pair view. Run with `--webkit`
and pipe to the [pixel checker](../research/player_cost.swift). Across
five pixel ratios and both views, all 130 frames matched exactly.
The GPU window failed the visibility check in all 13 measured blocks.
Discard its timings and utilization readings. The Korean live WebKit
probe passed. Engine, tools, player, desktop Node and listening protocol
suites passed 593, 86, 34, 19 and 7 tests respectively.

[Optional beat preprocessing](../research/pack_cost_round.md) cut median
traced peak allocation by 39–41% on two sets without changing feature
bytes. A separate bundled interpreter check matched 50 synthetic inputs
at five sample rates. No weights or ONNX runtime added to the base app.
Keep the following as research only. [Bass localization](../research/bass_agreement.md)
regressed on IDMT. [Beat refinement](../research/beat_adaptive.md) missed
its primary target. [Calibration](../research/calibration_round.md) did
not transfer consistently across 19,303 eligible markers.
[Two-window fades](../research/join_pareto.md) improved synthetic results
but worsened an active band in [one of 532 edits](../research/join_pareto_mics.md).

로컬 개발판을 `582caa6`과 비교했다. 합성 A/B 경계를 120회 움직였을 때
선 그리기 호출은 일반 화면 15,240→450회, 두 버전 비교 화면 7,680→414회였다.
두 화면과 배율 5종의 WebKit 130프레임은 픽셀까지 일치했다. GPU 측정 13구간은
창 가시성 검사를 통과하지 못해 사용량과 시간 수치를 제외했다. 한국어 WebKit
실행 시험과 엔진 593건, 도구 86건, 플레이어 34건, 데스크톱 19건, 청취 절차
7건을 통과했다. 선택 박자 팩 전처리에서 추적한 최대 할당량 중앙값은 두 자료에서
39~41% 줄었다. 앱 내장 런타임에서도 5개 표본율의 합성 입력 50건이 기존 출력과
바이트까지 같았다. 기본 앱에 신경망 가중치와 ONNX 런타임을 추가하지 않았다.

베이스 위치 보정은 IDMT에서 악화됐고 박 위치 보간은 주 평가 기준을 충족하지
못했다. 편집 후보 19,303개의 신뢰도 보정 효과도 악기별로 엇갈렸다. 두 구간을
비교한 크로스페이드는 합성 시험에서 개선됐지만 실제 녹음 기반 532건 중 한 건에서
활성 대역 손실이 늘었다. 이 네 가지는 연구 단계에 남겼다.

### December 26, 2026 · Linked kick evidence / 마이크 간 킥 판별

Development after `d9c814b`. [The three-mic rule](../research/linked_kick_round.md)
removed 23 unmatched kick markers from 146 ENST takes. In the [full report
comparison](../research/linked_grid_round.py), 20,256 original rows at a fixed
120 BPM produced 20,233 identical retained rows. No dropped marker was
editable or moved. Only one nonzero proposal occurred. This checks report
stability, not the musical quality of shifts. Sixteen synthetic cases
(44.1 and 48 kHz, 1,552 slots, 2,222 original rows) preserved match counts
and moves. The Korean live drum probe, 19 Node tests and seven listening
protocol tests also passed. Use the same baseline module as the three-mic study with
`PYTHONPATH=scripts python research/linked_grid_round.py "$BASE"` and repeat
with `--enst "$ENST"`. Passed 592 engine, 86 tool and 33 player tests.

세 마이크가 있는 실제 드럼 146건에서 정답과 대응하지 않는 킥 마커 23개를
줄였다. 120 BPM 고정 시험의 기존 20,256행에서 나머지 20,233행은 일치했다.
제외된 마커는 모두 편집 불가였고 이동 제안이 없었다. 0이 아닌 이동 제안은
전체 한 건이라 음악적 선호를 검증할 수 없다. 44.1·48kHz 합성 16건에서도
정검출과 제안이 유지됐다. 엔진 592개, 도구 86개, 플레이어 33개, Node 19개,
청취 절차 7개 검사와 한국어 드럼 플레이어 실동작 시험을 통과했다.

- [Installed performance and repeated calls / 설치본 성능과 반복 호출](../research/installed_round.md)
- [Recorded guitar / 기타 녹음](../research/guitar_compare.md) · [Recorded bass / 베이스 녹음](../research/bass_compare_round.md) · [Bass pack transfer / 베이스 팩 전이](../research/pack_transfer.md)
- [Single-mic comparison / 단일 마이크 비교](../research/recorded_compare.md) · [Marker selection / 타격 선별](../research/role_profile.md)
- [Drum tempo transfer / 드럼 템포 전이](../research/tempo_octave_transfer.md) · [Tempo label disagreement / 템포 주석 차이](../research/tempo_disagreement.md)

### December 26, 2026 · Long sessions / 긴 세션

Local development after `c8f7e17`. Passed 589 engine, 86 tool, 33 player,
19 Node and 7 listening protocol tests. The native Mac probe passed live
synthetic sessions in English and Korean for drums and Korean for bass.
The listening audit verified 22 blinded synthetic trials, without human
ratings. The default package omits the duplicate source icon, retains the
Finder icon and excludes optional weights. No public release.

`c8f7e17` 이후 로컬 개발 검증이다. 엔진 589개, 도구 86개, 플레이어 33개,
Node 19개, 청취 절차 7개 검사를 통과했다. Mac 합성 세션은 드럼 한영과
베이스 한국어에서 통과했다. 블라인드 22건은 자료 검증을 마쳤고 사람의
평가는 없다. Finder 아이콘은 유지하고 중복 아이콘과 선택 팩 가중치는
기본 패키지에서 제외한다. 공개 배포 전이다.

- [Planner memory, mapped player, GPU and timing / 메모리·플레이어·GPU·타이밍](../research/round_results.md)
- [Optional decoder / 선택 디코더](../research/beat_round.md) · [Tempo comparison / 템포 비교](../research/tempo_round_compare.md) · [Octave selection / 배속 선택](../research/tempo_pair_round.md)
- [Bass onset / 베이스 검출](../research/bass_round.md) · [Optional pitch / 선택 음높이 분석](../research/bass_pack_round.md)
- [Microphone spill / 마이크 블리드](../research/drum_round.md) · [Rapid strokes / 연타](../research/rapid_round.md) · [Crossfades / 크로스페이드](../research/join_round.md)

### December 26, 2026 · Marker evidence / 마커 판단 근거

Local arm64 development build based on `f7ad1c5`. Extended CSV and tool
rows append detection, location, timing and edit evidence. The player
accepts older reports. [Paired synthetic tests](../research/location_guard.md)
removed 24 unnecessary shifts with no missed corrections in 24 larger
slips. Real errors inside the estimated uncertainty may also be held.
[Grouped calibration](../research/confidence_rework.md) covered 33,631
test markers. Presence and joint Brier improved on all three sets.
Conditional location ECE did not beat the constant. No fitted weights
shipped. Passed 586 engine, 86 tooling, 33 player and 19 desktop tests.
No live listening test or external product comparison.

`f7ad1c5` 기반 로컬 arm64 개발 빌드다. 확장 CSV와 도구 응답에 검출,
위치, 타이밍, 편집 근거를 추가했다. 기존 보고서도 읽는다. 합성 실험에서
불필요한 이동 24건을 막고 더 큰 오류 24건을 모두 보정했다. 추정 불확실성
안에 있는 실제 연주 오류도 보류될 수 있다. 평가 마커 33,631개에서 세 자료
모두 검출과 종합 브라이어 손실이 줄었다. 검출 후 위치의 보정 오차는 상수
기준을 이기지 못해 학습한 가중치는 포함하지 않았다. 엔진 586개, 도구 86개,
플레이어 33개, 데스크톱 19개 테스트를 통과했다. 실청 및 타 제품
비교는 하지 않았다.

### December 26, 2026 · Local release candidate / 로컬 배포 후보

Apple silicon, development source after `5cc1dd7`. The installed development
baseline was `02d1165`. No publication or notarization. The release-profile
frontend and native host were built offline. Python passed 580 engine tests
(including an opt-in [pack transition](../research/pack_dec26.md) with local
files), 86 tool tests and 33 player tests. Node passed 17 and Rust passed
41 host and 4 updater tests. TLC passed all 24 models including the wrong
project negative control. The [listening protocol](../research/listening.md)
passed 7 tests and a byte audit of 22 synthetic triplets. No human votes.

An isolated updater test used a temporary test key with a separate verifier,
a disposable home and a test-only build number. It rejected a changed ZIP
and replay, launched the replacement and retained the connection. No change
to the shipped key. A Claude startup window was observed in that disposable
profile and closed without signing in. A separate two-build synthetic check
covered three projects and rejected replacing a stale live runtime. The
restart path now matches the saved path digest even if the recent list is
reordered. This is a path match, not proof of file identity. Reopening an
actual recording after a public signed update remains untested.

Apple Silicon 로컬 개발본이다. 기준 소스는 `5cc1dd7`, 기존 설치본은
`02d1165`다. 공개 배포와 공증은 하지 않았다. Python 699건, Node 17건,
Rust 45건과 TLC 모델 24개를 검증했다. 별도로 청취 연구 테스트 7건과 합성
22쌍의 ABX 파일 구성을 확인했다. 사람의 선호도 자료는 없다. 임시 키와
별도 검증기를 쓴 교체 시험에서 변조·재설치 거부, 앱 재시작과 연결 보존을
확인했다. 임시 프로필에 나타난 Claude 시작 창은 로그인 없이 종료했다.
합성 프로젝트 세 개의 보존과 실행 중 불일치 런타임 교체 거부도 검사했다.
복원 시 최근 목록이 바뀌어도 저장한 경로의 해시를 대조한다. 같은 경로에서의
파일 교체까지 식별하지는 않는다. 공개 서명판에서 실제 녹음 복원은 미검증이다.

| Evidence / 실험 | Observation / 결과 |
|---|---|
| [Alignment / 타격 대응](../research/runtime_dec26.md) | Identical mappings, 3.81–9.57× component speedup / 대응 결과 동일, 함수 단위 가속 |
| [Drums / 드럼](../research/drum_dec26.md) | ENST 146 takes, close-mic review CPU −14.1%, identical events / 검토 단계 CPU 감소, 검출 동일 |
| [Groove / 그루브](../research/groove_dec26.md) | Improved injected slips 536→544, collateral 256→246, validation flat / 검증 구간 변화 없음 |
| [Bass / 베이스](../research/bass_dec26.md) | Enforce 8 ms at source rate, withhold ambiguous phase / 이동 제한 및 동률 보호 |
| [Joins / 접합](../research/joins_dec26.md) | 240-case maximum loss 10.841→10.675 dB, affected example still flagged / 개선 사례 검토 유지 |
| [Confidence / 신뢰도](../research/confidence_dec26.md) | No calibration promoted / 일괄 보정 보류 |
| [Player / 플레이어](../research/player_dec26.md) | 130 frames identical, system GPU ranges overlap / GPU 단독 개선 미확인 |

With `research/runtime_cost.py --minutes 5 --channels 12 --repetitions 3`,
alternating the installed app and an intermediate build under concurrent
development load, median initial wall time was 3567→3522 ms, CPU 6230→6018 ms
and peak RSS 157.25→154.88 MiB. Both reported 2576 events and identical
quality counts. These small changes do not establish an end-to-end speedup.

동시 개발 부하에서 설치본과 중간 빌드를 교대로 3회 측정했다. 합성 5분
12마이크의 최초 처리 중앙값은 3567→3522ms, CPU 6230→6018ms, 최대
상주 메모리는 157.25→154.88MiB였다. 양쪽 모두 2576건이며 품질 집계는
같았다. 작은 차이로 전체 앱의 속도 개선을 확정할 수 없다.

### December 20, 2026 · Player home / 플레이어 홈

Local Preview 12 development build. TypeScript, Vite and 40 native tests passed with one ignored. Tests cover the embedded home action allowlist and busy states. A signed cross-version restart with a live recording remains unverified.

Preview 12 로컬 개발본에서 TypeScript와 Vite 빌드, 네이티브 테스트 40건을 통과했습니다. 1건은 제외됐습니다. 플레이어 홈에서 허용한 작업과 중복 실행 방지를 확인했습니다. 실제 녹음을 연 상태에서 서명된 다음 버전으로의 재시작은 아직 검증하지 않았습니다.

### December 20, 2026 · Offline licenses / 오프라인 라이선스

Development source only. TypeScript, Vite and offline locked Cargo check passed. Using the installed Preview 12 runtime (f1d5161), `tools/mac/check-notices.py` verified deterministic generation, bundled license text and rejection of an altered file. The new settings dialog has not been exercised in a packaged Mac app.

개발 소스에서 TypeScript, Vite 빌드와 오프라인 Cargo 검사를 통과했습니다. 설치된 Preview 12(f1d5161)의 런타임으로 고지 재생성 결과와 라이선스 본문을 대조하고 변조된 파일이 거부됨을 확인했습니다. 새 설정 창은 패키징된 앱에서 아직 검증하지 않았습니다.

### December 20, 2026 · Automatic project link / 프로젝트 자동 연결

Local Apple silicon development build based on Preview 12 `e955d16`.
The synthetic Mac player opened a proposal from the linked song, kept
the playing take through a seek, then prepared the waiting proposal on
pause. No transport start or approval was inferred. The folder, group and
origin checks still apply. The Python suites passed 569 engine, 86 tools
and 33 player tests. Node passed 16 tests. TLC explored 104 distinct
Conversation states and detected all eight deliberately omitted guards.
No real recordings, hosted chats or public update were used for this check.

Preview 12 `e955d16` 기반 로컬 개발본에서 합성 곡으로 확인했다. 연결된
곡의 제안이 자동으로 열렸고, 재생 중 위치를 옮겨도 듣던 버전이 유지됐다.
일시정지하면 대기하던 제안이 열렸으며 재생과 승인은 자동으로 실행되지
않았다. 폴더와 동시 녹음 그룹, 원본 대조를 유지했다. Python 엔진 569개,
개발 도구 86개, 플레이어 33개와 Node 16개가 통과했다. 대화 모델은
104개 상태를 확인했고 보호 조건을 하나씩 뺀 8개 시험에서 모두 반례를
찾았다. 개인 녹음, 외부 채팅과 공개 업데이트는 이 시험 범위에 포함하지 않았다.

<a id="development-audio"></a>

### December 20, 2026 · Local audio development build / 로컬 오디오 개발 빌드

Apple silicon development work after Preview 12 `e955d16`. This entry
covers local builds only. The public download has not changed. See the
[paired results and limitations](../research/accuracy_next.md) and
[Mac benchmarks](../research/runtime_next.md) for the individual source
fingerprints and input sets. The measurements span successive builds.

The setup follow-up adds **Download packs** in the start window and the
read-only `connection_status` pack guide and status option. The native
setup probe covers both languages, both entry points, focus return and
the absence of pack writes in a fresh home. Use
`tools/mac/check-upgrade.py OLD.app NEW.app` with trusted local builds to
check a replacement offline. It creates synthetic drum, guitar and bass
projects in a disposable home. It checks three assistant configurations,
two launches of the repair path, saved comparisons, drafts, decisions,
verified exports and the original WAV bytes. This is a local bundle
replacement test. It does not exercise a public update service.

시작 화면에 **추가 팩 다운로드**를 추가했다. `connection_status`에서
팩 도움말과 읽기 전용 상태 조회를 제공한다. Mac 화면 시험은 한국어와
영어로 두 진입점, 키보드 초점 복귀, 목록 조회 후 미설치 상태를 확인한다.
위 교체 시험은 임시 홈에서 세 AI 연결 설정과 두 번의 연결 복구,
드럼·기타·베이스 합성 프로젝트의 초안·비교본·승인·검증된 내보내기 및
원본 WAV를 확인한다. 공개 업데이트 서버는 시험 범위에서 제외한다.

Preview 12 `e955d16` 이후 Apple Silicon에서 검증한 로컬 개발 소스다.
공개 다운로드는 그대로다. [정확도와 한계](../research/accuracy_next.md),
[Mac 측정](../research/runtime_next.md)에 각 실험의 입력과 소스 지문을
기록했다. 단계별로 서로 다른 개발 빌드를 측정했다.

| Check / 검증 | Observation / 결과 |
|---|---|
| [Groove](../research/pocket_next.md) | Three repeated four-bar patterns at 120 BPM, 0/8/16 → 0/0/0 unwanted moves, with and without a guide. Fewer injected slips corrected on the grid alone. / 기준 악기 유무와 관계없이 과잉 이동을 없앴지만 그리드만 사용하면 실제로 고친 주입 오류도 줄었다. |
| [Drums](../research/kit_balance.md) | ENST-Drums, 146 close-mic triplets, ±20 ms F1 66.48% → 73.62% built in → 78.43% with the separate pack. The pack also lost 293 matches. / 실제 근접 마이크 시험에서 선택 팩은 정검출 293개도 놓쳤다. |
| [Strings](../research/bass_attack.md) | FiloBass 48 stems, ±5 ms F1 40.35%. [Guitar](../research/guitar_next.md) 93.30% on 319 AG-PT-set clips. Different instruments, data and annotation limits. / 두 자료의 악기와 주석 정밀도가 달라 직접 비교할 수 없다. |
| [Tempo](../research/beat_ensemble.md) | Conflicts leave the automatic BPM blank. An expired estimate cannot authorize a save. Manual values survive. A window with multiple quarter-note rates has no single comparison tempo. / 충돌 시 자동 BPM을 비우고 만료된 추정값은 저장 전에 다시 확인한다. 수동 입력은 유지하며 템포가 여러 개인 구간은 일치 여부를 보류한다. |
| [Joins](../research/joins_next.md) | Median worst band deviation in 350 cases fell from 1.877 to 0.774 dB. [Linked microphones](../research/joins_mics.md) still include a 10.841 dB loss flagged for review. / 연결 마이크에서 검토가 필요한 큰 상쇄가 남았다. |
| [Costs](../research/runtime_next.md) | The measured archive fell from 61.64 to 40.43 MB. A fresh 15-minute 12-mic analysis fell from 10.14 to 8.29 s, process CPU from 29.15 to 15.48 s and peak RSS from 245.25 to 180.13 MiB. Same-engine report reuse and actual agent calls are reported separately. / 처리 비용은 합성 입력 기준이며 반복 보고서와 에이전트 호출은 따로 측정했다. |
| Packs / 선택 팩 | Base builds exclude the neural runtime and weights. A fresh temporary home had no active packs. [Drum Bleed](../research/drum_bleed.md) requires local import. Bass listening cues and the two-model beat mode each require explicit activation. / 신경망 파일·런타임은 기본 앱에서 제외했다. 드럼은 가져오기 전용이고 베이스와 앙상블은 따로 켜야 한다. |
| [Neighbour protection](../research/preview_neighbors.md) | Across 448 synthetic cases, 400 proposed snare moves yielded 374 → 256 playable comparisons. Comparisons altering the adjacent hat fell from 131 to 0. / 인접 하이햇을 보존한 비교는 243→256건, 제안 이후 보류는 26→144건이었다. |
| [WAV reading](../research/pcm_read.md) | 60 s stereo at 384 kHz, PCM24 to float32, peak RSS 516.97 → 211.03 MiB. The optional [channel selection](../research/channel_cost.md) check measured workspace separately. / 단일 판독 시험이며 모델 채널 선택 메모리와 합산하지 않는다. |
| Listening order / 청취 순서 | On identical 7,746-row reports, resolving CSV fields once per file cut the [ranking time](../research/runtime_next.md#listening-order) by 39%. All 384 generated reports kept the same ordered candidates. / 합성 보고서 384개의 후보와 순서가 유지됐다. |
| Automated checks / 자동 검증 | `make check` passed 80 tool and 562 engine tests. Player passed 30 with three optional decoder skips, then 33/33 with `make check-formats`. Node session tests 9/9. Rust release tests 40 desktop and four updater passed, one ignored in each. / 기본 환경에서 제외한 포맷 검사 세 개도 별도 환경에서 통과했다. |
| [Finite models](../formal/README.md) | 24 TLC models, 137 expected counterexamples with individual guards disabled. Pack lifecycle reached 5,424 states, tempo setup 166 and timing proposals 1,002. / 보호 조건을 하나씩 해제해 반례를 확인했다. |
| Local Mac / 로컬 Mac | English and Korean setup and playback probes used synthetic audio and disposable homes. Forced exit, recovery, menu saves and export checks passed. Both locales blocked a withdrawn automatic BPM until manual confirmation. Reviewing a replacement 126 BPM group preserved the confirmed 120 BPM, first downbeat and two meter rows, and required fresh group confirmation. / 저장·강제 종료 후 복구·내보내기와 추정 만료를 검증했다. 126 BPM의 새 구성을 검토해도 확정한 120 BPM과 첫 박, 두 행의 박자표를 유지하고 트랙 묶음은 다시 확인했다. |

The [setup replay](../research/tempo_setup.md) matched all 720 recorded
decisions across two environments. We ran the engine suite with a
disposable copy of the embedded interpreter and a complete source tree.
Three tests use the repository-only CLI, which starts the locked
development environment. Running tests inside the signed app had failed
those three cases and produced bytecode in a test copy. That copy was
discarded from package verification. Verify a fresh package separately.

[설정 실험](../research/tempo_setup.md)은 두 환경에서 720건의 판정이
일치했다. 내장 인터프리터 복사본과 전체 소스에서 엔진 검사를 실행했다.
세 검사는 저장소 전용 CLI가 별도 개발 환경을 호출한다. 서명 앱 안에서
직접 시험한 복사본은 이 세 검사에서 실패하고 바이트코드가 생겨 패키지
검증에서 제외했다. 실제 패키지는 새로 빌드해 따로 검증한다.

No artist approvals, publication, notarization, blind listener scores or
cross-product sound-quality ranking. [GPU readings](../research/player_gpu.md)
were system-wide with an occluded window. These checks cannot establish a
tenfold speedup throughout the app or best-in-class performance in every field.

실제 테이크 승인, 공개 배포, 공증, 사람의 블라인드 청취 평가는 하지 않았다.
[GPU](../research/player_gpu.md)는 창이 가려진 상태에서 시스템 전체를 측정했다.
앱 전체 10배 성능이나 전 분야 최고 성능은 입증하지 못했다.

### December 20, 2026 · Preview 12 source audit

At `e955d16`, reran timing, snare decay, onset holdout, IDMT style checks
and development kit and spill probes. See [groove and onset results](../research/pocket_audit.md),
[tempo probes](../research/beat_sources.md), [MDB Drums](../research/mdb_audit.md)
and [FiloBass](../research/bass_sources.md). Research only. No release
change, listening test, live multichannel validation or package rebuild.

동일 소스에서 그루브·어택·템포를 재검증하고 공개 주석을 조사했다.
연구 단계이며 배포 변경, 청취 시험, 실제 멀티마이크 검증 및 패키지 재빌드는 하지 않았다.

### Preview 12 timing and comparison proposals

December 19, 2026 · Source comparison against `2aedac1`. See the [Korean decision record](timing-decisions.ko.md).

- [Snare decay](../research/snare_decay.md) reproduced all 18 original survey cells. With long tails and 560 starts at decay 14, fixed 16 ms / 25% found 529 with 478 false positives. Adaptive detection found 531 with zero false positives. On a [separate synthetic split](../research/onset_holdout.md), F1 within 5 ms changed from 73.4% to 94.5% for snare, 18.6% to 96.3% for bass and stayed at 100% for guitar. Neither test establishes accuracy on stage.
- The [soft six-mic test](../research/kit_transfer.md) recovered 364 of 420 secondary hits compared with 219. The standard six-mic test improved pooled F1 from 76.31% to 76.80% but assigned extra tom, snare and hat hits. Four absent-voice kick markers remained eligible before planning. Extremely faint independent attacks can resemble a delayed copy. [Human MIDI with reassembled recordings](../research/groove_transfer.md) and [two-mic low drums](../research/low_drum_transfer.md) examine other conditions.
- [Held-out AG-PT-set guitar](../research/precise_guitar.md) improved native-rate F1 from 84.69% to 91.21% at ±5 ms. Misses increased from 3 to 27. The comparison includes original offline detector code from two open-source editors. Neither a commercial product nor rendered audio was ranked. [IDMT bass](../research/strings_transfer.md) at ±5 ms only changed from 19.6% to 19.8% on a uniform finger preset. [GuitarSet](../research/real_model_validation.md) shows the cost of removing all guitar hits without model support. Basic Pitch only reports supporting evidence.
- [Timing decisions](../research/timing_comparison.md) compare a constrained path against known perturbations. The experimental energy centroid is excluded from automatic timing. The [join comparison](../research/joins_benchmark.py) used 24 synthetic cases. Median worst 12 ms band loss fell from 2.02 to 1.47 dB. Median band boost increased from 0.11 to 0.64 dB and median latency increased from 32.77 to 37.72 ms. Four earlier cases and zero revised cases needed additional review. All passed independent render integrity checks.
- Two local performances at 48 and 44.1 kHz were exercised using a 72 BPM test grid. The eight-mic take with bass reference produced 2,797 markers. Of 47 moves, 10 passed at the original displacement and 14 after a smaller retry. The other 23 kept the original. The older ten-file take with twelve channels produced 4,750 markers. Its single suggestion needed a smaller retry. The tempo diagnostic returned both 143.8 and 71.9 BPM. The drum CSVs matched the frozen adaptive detector byte for byte.
- On local string takes the bass preview passed 124 proposals as given and 18 after a retry, keeping 6 unchanged. Strum passed 3 as given. Picked passed 38 as given and 1 on retry. The checks used in-memory one-second clips, independent sample verification and source digests. They never changed the source recordings or recorded a listener decision. No hand-labelled references were available for either local performance.
- `performance_events` and window pages retain their measurement columns. `matched_sample` comes from monotone assignment to eligible anchors and can differ from the original grid-slot reference. `groove_ms` is the local median offset for similar attacks, relative to the assigned reference when present or the grid otherwise. `suggested_samples` is an unverified signed shift for the linked performance. Positive means later. Zero means keep. Confidence and uncertainty are heuristics.
- Only automatic temporary previews use the smaller-move retry. A non-passing or unknown result has no automatic listening link. Manual comparisons still report warnings. Timing proposals never approve audio. The perceptual landmark remains an experiment. A synthetic 40 ms linear ramp yields a centroid near 20 ms, while an immediate step yields zero delay. This does not validate perceived timing in music.
- `make check-tla` passed, including 1,389 distinct timing states and eight expected counterexamples with guards disabled. The Preview 12 pack lifecycle model reached 140 states with four negative controls. The [source-only extension](../formal/README.md) for import-only Drum Bleed reached 1,408 states with five expected counterexamples in a separate TLC run. These finite models cover ordering, protection, eligibility and consent. They cannot verify waveform quality. Python tests independently compare small monotone assignments and minimum-cost paths to exhaustive search.

### Preview 12 processing cost

- [Nine whole-song workloads](../research/drum_cost.md) compare Preview 11 with two revisions of adaptive DSP. For 15 minutes and 12 microphones, first analysis was 5.99 / 11.72 / 9.44 s. Repeating the same request in a live process took 72 / 6,868 / 100 ms. Both adaptive versions produced identical CSV and summary bytes at two tempos on every fixture. The new features still cost time and memory compared with Preview 11.
- For 288 paired synthetic guitar and bass jobs, planning in memory preserved both report files byte for byte. Producing the rows, timing plan and CSV for 2,392 synthetic hits took a median 46.42 → 42.55 ms over ten alternating measurements. Peak Python allocations traced in that step fell from 4.73 to 3.81 MB.
- A local macOS arm64 test passed four synthetic base64 layers totalling 16,384,000 bytes through the Rust worker. Median Rust body processing was 7.34 → 3.57 ms. Including Python serialization and the pipe gave 48.64 → 43.07 ms. One of three paired runs was slower. Each process used three warmups and eleven measured responses. Median peak Rust RSS was 465 → 248 MiB on repeated large encoded frames and 10.9 → 11.9 MiB at 1,024,000 bytes. No webview or DSP work was timed here.
- A four-track, 1,280-pixel synthetic waveform navigation test retained 36 playback restarts and the same endpoint. Eliminating duplicate paints reduced redraws from 74 to 37 and canvas rectangle calls from 353,424 to 176,712. GPU frame times, power and hardware utilization were not measured. Optional inference uses the CPU provider.
- A separate Tauri WebKit probe compared the navigation and drawing code from `2aedac1` and `9f61af6` on four synthetic tracks. All 36 offscreen canvas checksums and final positions matched in an untimed pass. Across 14 pairs with alternating run order, median elapsed time for initial paint, a simulated resize, 36 selections and one final pixel readback fell from 60 ms (59–61) to 31 ms (30–32). The test stubbed audio playback and excluded screen composition. It does not measure GPU utilization or live frame rate.

### Player navigation on macOS

December 18, 2026 · Development build from `103cca7` · Native Tauri probe, synthetic Paper Lanterns session.

The probe selected C, opened Home and resumed twice in the same window. Both returns preserved the player document and the selected version. The player pauses on departure. The test does not measure sample-level playhead accuracy or cover a live agent session. Recheck child view sizing and keyboard focus when upgrading Tauri, since macOS uses its unstable child webview API.

### Resource use

December 18, 2026 · Source based on `103cca7` · Apple M4 Pro · macOS 27.2.1 · Python 3.12.12 · NumPy 2.5.5 · SciPy 1.18.1.

This comparison starts from the development version that already had the throughput improvements below. The frozen source manifest hashes start with `90f9162aab65` and `420de72ad4c9`. The synthetic WAV manifest starts with `05d23989e640`. Each pair ran in fresh processes with the order alternating. The table gives medians over six pairs on a 440-second 48 kHz PCM24 recording with a 56-second lead-in, six mono microphones and two stereo microphones. The project run covered imports, tempo estimation, creation, opening, analysis, four listening sections, choices and verified export.

| Measurement | Previous | Updated |
| --- | ---: | ---: |
| Peak Python process memory through tempo estimation | 441.9 MB | 155.0 MB |
| Peak Python process memory through analysis | 458.8 MB | 175.9 MB |
| Peak Python process memory through export | 526.1 MB | 274.1 MB |
| CPU time for tempo estimation | 384 ms | 229 ms |
| CPU time for export | 9.87 s | 8.39 s |
| CPU time for all measured project steps | 14.42 s | 12.67 s |
| Elapsed time for all measured project steps | 8.08 s | 7.36 s |
| Elapsed time for preparing four comparisons | 524 ms | 527 ms |
| CPU time to read all 81 event pages at 72 BPM | 168 ms | 30 ms |
| CPU time to read all 81 event pages at 144 BPM | 170 ms | 30 ms |

Memory is the running high-water mark from macOS `ru_maxrss` in decimal MB. CPU seconds include worker threads. Elapsed time excludes the test harness's separate file comparisons. Page reads ran separately through the registered tools with 1,928 events and a limit of 24 per page. The client and transport were outside the measurement. In four 48-second pairs, the project peak fell from 436.3 to 275.6 MB. In two single-microphone pairs the tool process peaked at 176.3 and 137.3 MB.

- The WAV files, uncompressed ZIP members, section files, event reports, pages and guidance matched across the paired runs. Separate mixed PCM24 and float32 drum, guitar and bass cases matched in 25 checks. Both tempo candidates remained available.
- With the same locked package versions on arm64 and on x86_64 under Rosetta, each build was compared with its local baseline. All 495 spectrum and onset-strength cases, 756 peak sequences, 729 unrounded polarity measurements, 162 polarity summaries, 216 WAV encodings and 2,592 decodes matched. Rosetta checks cover numerical parity only.
- The standard Python JSON codec stayed in place. In a separate four-pair test of five 20-second stereo preview layers, peak allocations traced during reading fell from 102.4 to 51.2 MB and during writing from 107.5 to 66.6 MB. The generated section file matched byte for byte. The second ZIP check in one export rehashes the whole archive and every WAV before reusing the verified member hashes. A separate inspection always reads the members again.
- The Mac player probe checked both monitor channels, pause, resume, version changes and the boosted click. Chromium matched 30 wipe positions at each of four display scales from 1× to 2×. WebKit matched the comparison and zoom images at those scales. Pausing suspended the audio clock. Seeking during playback kept it running.
- WebKit and Chromium each matched 350 WebGL frames across five palettes and ten canvas sizes. At 512 × 512 the scissor rectangle covers 234,256 of 262,144 pixels. A separate Chromium Metal timing probe over 45 groups of 40 draws measured 15.0 and 14.6 microseconds per draw at the median. The ranges overlapped. These are draw timings and pixel counts, with no measurement of total GPU utilization or battery life.

The runs used synthetic material and isolated test profiles. Machine load, storage, drivers and the source material can change the results. The source and local test build have not been published.

### Audio engine throughput and exact output

December 18, 2026 · Local development source based on `103cca7` · Apple M4 Pro · macOS 27.2.1 · CPython 3.12.12 · NumPy 2.5.5 · SciPy 1.18.1.

The comparison used two frozen source snapshots from the same development branch. The source manifest SHA-256 prefixes were `74026467ce53` and `21ce796355a3`. The local timing plan prefix was `67931160eb4c`. Five pairs alternated execution order with fresh Python processes. Values below are medians. All input and source digests matched before and after the runs.

The generated performance lasts 440 seconds with a 56-second lead-in, 48 kHz PCM24 audio, six mono microphones and two stereo microphones. The drum screen selected 1,928 events. The separate project test prepared four two-bar sections and exercised simulated choices on disposable files. ZIP creation and the two edit-map checks are included in the export time.

| Operation | Previous | Updated | Speedup |
| --- | ---: | ---: | ---: |
| Estimate tempo from the folder | 422 ms | 281 ms | 1.50× |
| First screen, eight microphones at 72 BPM | 2.926 s | 1.717 s | 1.70× |
| Second screen, same connection and microphones at 144 BPM | 1.083 s | 19.5 ms | 55.46× |
| First screen, one kick microphone | 372 ms | 183 ms | 2.03× |
| Second screen, one kick microphone at 144 BPM | 3.96 ms | 3.98 ms | 1.00× |
| First project analysis including process startup and source verification | 3.650 s | 2.390 s | 1.53× |
| Prepare the four comparisons | 579 ms | 531 ms | 1.09× |
| Create the ZIP | 17.730 s | 1.272 s | 13.94× |
| Verify the shared edit map twice against the audio | 3.737 s | 190 ms | 19.62× |
| Complete project export including verification and the final listening copy | 27.418 s | 4.187 s | 6.55× |

The same-tempo cache already returned the eight-microphone report in under 1 ms. The second tempo reused unchanged polarity measurements only when both source revisions, the channel labels, sample rate, band and exact probe times matched. Every requested grid was evaluated separately. Both versions identified 72 and 144 BPM as ambiguous.

- At each tempo, the event CSV, summary, event pages and listening suggestions matched. The four comparison layers, all eight WAVs and the uncompressed bytes of each ordered ZIP member matched across runs. The archive grew from 487,369,432 to 491,181,680 bytes (+0.78%). The compression ratio depends on the recording.
- Exact comparisons across nine rates from 22.05 to 384 kHz covered 216 WAV writes, 2,592 decoded arrays, 756 event lists with unrounded strengths, 729 sets of individual polarity values before rounding and 162 polarity summaries. Additional mixed stereo float32 and mono PCM24 drum, guitar and bass cases matched through analysis, previews, choices and final WAVs.
- The verifier compared unchanged integer PCM directly and decoded mismatches to report their locations and magnitudes. Tests covered low-bit changes on both sides of a block boundary and at the final frame, float32 bit differences, source replacement, changed probe times, ZIP64 headers, worker failures and serial fallback. The archive helper passed standard-library round trips under CPython 3.12, 3.13 and 3.14 and the macOS `unzip` integrity check.

The screen timings cover the registered local tool handlers. They exclude model latency and the chat client. These measurements reflect one Mac, local storage and synthetic performances. They do not establish musical accuracy on unseen material or a speedup for the entire app.

### Mac player, palette and project drafts

December 18, 2026 · Apple silicon, macOS 27.2.1 · Tauri 2.13.1 · local source based on `103cca7`. The ad hoc signed Mac executable had SHA-256 prefix `c23c6f7cd88e`. The native probe had prefix `c20c9c764462`. These checks used synthetic audio and temporary client profiles.

| Check | Observed result |
| --- | --- |
| Mac player | Four local MCP and WebKit sessions covered drums in Korean and English, guitar in English and bass in Korean. During playback, six palette presses produced five distinct waveform and overview images. Switching language, theme and palette and opening keyboard help kept the audio context, selection and approval count intact. |
| Waveform comparison | On the same synthetic snare moved 26 ms earlier, the final desktop view matched the selected blended overlay in both themes for all five palettes. Separate and Swipe kept their layouts. Original timing markers use dashes and edit markers use solid lines. Both label colors in each pair exceeded 4.5 to 1 against the tested player surfaces. This checks labels, not every blended pixel. |
| Appearance | Native setup covered both languages, the original monochrome header, the fixed GitHub destination, shortcut navigation, all five preferences and a WebGL fallback. AppKit icon readback confirmed a white tile for each color. A missing or invalid preference defaults to Yuja. The bundle carries the Yuja icon. The automated link test recorded the target without launching a browser. |
| Animation | Headless Chromium checked 13 statuses across four window sizes at device pixel ratios 1, 2 and 3. All 156 layouts kept the orb centered. Its shader clock measured 1.02 at rest and 1.80 during work and loading. Reduced motion, a covered orb and a hidden page stopped drawing. An interruption returns to idle speed. |
| Drafts and recovery | Native tests exercised the Save menu, shortcut, reopening a draft, cancellation, discard and pending numeric changes on close and quit. Saved approvals survived. Korean and English Preview 6 guitar and bass fixtures still exported. An altered project or player shell was refused. |
| Packaged connection | The isolated, headless installation test checked offline failure, retry, three temporary profiles, update, removal, retention and bundle integrity. The chat server advertised 16 tools and returned all nine help topics in both languages before selection. A simulated picker exercised a 440-second four-track recording with 56 seconds of silence, a single guitar and silence. It returned 72/144, 97.5 and manual BPM respectively. The drum pass located attacks in 116 bars and suggested five different bars. |
| Regression | 74 tool tests and 274 script tests passed. The default player run passed 21 with three codec-dependent skips. The format-enabled run passed all 24. Node passed 13 tests. Rust passed 17 in each configuration and Clippy passed with warnings denied. All 14 bounded models passed and 79 negative controls gave the expected counterexamples. |

Earlier local rendering measurements used 20 seconds of synthetic 48 kHz audio. Median keyboard Swipe redraw time fell from 4.50 ms to 0.375 ms in WebKit at 1× and from 7.80 ms to 0.60 ms in Chromium at 2× across five rounds. These numbers describe that drawing operation on one machine. They do not measure analysis speed, end-to-end latency or GPU power on other hardware.

The packaged test skipped player launches. The native probes ran separately. Live model turns in Claude Desktop, a musician’s real recordings, other Macs, signing for distribution and a public download remain unverified.

### Orb animation and rendering

December 18, 2026 · Apple silicon, macOS 27.2.1 · Tauri 2.13.1 · local probe based on `103cca7`, executable SHA-256 prefix `4c57a3f8ff7f`. These checks used synthetic stage markers and isolated preferences. They did not run a connected assistant or edit any recordings.

- The native setup probe covered nine statuses across five steps in Korean and English, both themes, all five palettes, selection recovery in another process and a forced WebGL fallback. The visible setup probe accepts keys 1–5 for manual inspection. These shortcuts are compiled only into the probe.
- WebKit compared the production fragment shader with the reference animation at 12 times per palette. All 60 pairs matched at 440 × 440 pixels. The alpha mask stayed fixed as the internal colour field moved.
- A separate headless Chromium check exercised 36 combinations of window size and status. Drawing stopped on reduced motion, hidden visibility, interruption and unmount. A simulated WebGL context loss showed the still fallback. Restoring the context resumed drawing.

### Song workflow

December 18, 2026 · Apple silicon, macOS 27.2.1 · Tauri 2.13.1. The local build was based on `103cca7` with the [song workflow changes](local-mcp.md#song-progress). The Mac executable's SHA-256 starts with `82820c189846`. All recordings were generated. All client setup used temporary profiles.

| Check | Result |
| --- | --- |
| Folder to analysis | The packaged MCP server received four drum WAVs lasting 7:20 through a simulated picker. The first 56 seconds were silent. It returned both 72 and 144 BPM and waited for a choice. At 72 BPM the whole-song scan found attacks in 116 bars and returned five distinct bars to hear. A single guitar returned 97.5 BPM. Silence required manual entry. |
| Timing reference | On a separate 20-bar fixture, moving the grid origin 11 ms changed the reported grid offset by 11 ms. The same attack in bar 14 remained 40 ms later than its recent local median within 2 ms. That result depends on the event assignments staying the same. |
| Sharing | A picker session returned only a status and guidance before sharing and after revocation. Proposal writes were refused. Confirmed sharing enabled passage inspection and proposals. Cancelling the picker retained the previous selection. Switching songs invalidated earlier IDs. |
| Mac windows | The setup WebKit probes exercised simulated progress in Korean and English, both themes and return to the start screen. The local MCP and native player probes covered drums in Korean and English, guitar in English and bass in Korean. They exercised editable tempo, first-beat controls, sharing and comparisons. Approval remained manual. Playback checks used a 48 kHz test context. |
| Packaging | The ad hoc signed bundle passed strict signature verification. A headless installation run checked offline failure and retry, the 16-tool chat schema, isolated profiles, runtime replacement, update and removal. It skipped window launches. The native probes above ran separately. |
| Regression | 74 tool tests, 268 script tests and 20 default player tests passed. The isolated decoder run passed all 23 player tests. TypeScript passed six tests. Rust passed 16 tests in each of the release and probe configurations. Formatting, lint and type checks passed. All 13 bounded models passed and all 76 negative controls produced the expected counterexamples. |

These checks used synthetic recordings and a simulated picker. They did not cover a live Claude Desktop model turn, manual folder selection or musical accuracy on other performances.

## Preview 6 on Mac

December 18, 2026 · Apple silicon, macOS 27.2.1 · Tauri 2.13.1 · application through `4cccf27`. All client fixtures used temporary profiles and generated audio. [Mac instructions](free-preview.md) · [한국어 설치](free-preview.ko.md) · [Native captures](../screenshots/README.md)

| Check | Result |
| --- | --- |
| First launch | Korean and English, both themes, missing apps, copy fallback, keyboard navigation and settings passed the WebKit probes. Verified each installed bundle ID and URL scheme. The probe simulated the external app launch, clipboard and native selection. |
| Live review | Four runs covered drums in both languages, guitar in English and bass in Korean. The local MCP handler and native player exchanged setup, consent, analysis, passage and proposal data. Checked the inspected waveform, a deferred proposal during playback, automatic follow when idle, B and C moves and zero automatic approvals. Reviewed 54 captures. |
| Delivery | All three instruments produced approved ZIPs. Session choices survived restart. The upgrade fixture recovered older decisions and reproduced four WAVs byte for byte. |
| Packaging | A Mac build rejected an unpaired launch and recovered from an offline setup failure. The install test checked per-client registration, unselected access denial, example launch through stdio, disconnection, runtime reuse and replacement, migration of one of three prior profiles, update and removal. The existing song and review survived. |
| Installed clients | Claude Code reported a connected stdio server for both modes. The Codex app server ran local tools for three instruments, then selected the example and disconnected after migration. No model turn or account credentials were used. |
| Regression | 74 tool tests, 256 script tests and 23 player tests. The isolated format run covered the three optional player cases. Rust passed 15 tests in each of the release and probe builds. Ruff, ty, Clippy and formatting passed. |
| [TLA+](../formal/README.md) | All 13 bounded models passed. All 76 negative controls produced the expected counterexamples. Conversation explored 124 distinct states and exercised seven controls. |

The same five-minute, 16-channel synthetic project ran once per build on this Mac. This is a local timing check. It does not measure musical preferences or model accuracy.

| Build | First analysis | Cached | 100 two-second edits | Peak worker RSS |
| --- | ---: | ---: | ---: | ---: |
| Preview 5 | 4.238 s | 2.9 ms | 10.099 s | 225.2 MiB |
| Preview 6 | 4.251 s | 2.9 ms | 10.108 s | 226.5 MiB |

The packaged app has an ad hoc signature and no Apple notarization. Account-specific prompt insertion and tool availability in ChatGPT and Claude Desktop, manual system dialogs, browser sessions, Windows and independent musician testing remain unverified in this run. See the documented link formats for [ChatGPT](https://learn.chatgpt.com/docs/app/commands#deep-links) and [Claude](https://support.claude.com/en/articles/14729294-open-claude-desktop-with-a-link).

## Preview 5 on Mac

December 18, 2026. Apple silicon, macOS 27.2.1, app code at `6c8a407`.
Both views use Tauri 2.13.1. The tests used temporary profiles and generated audio.

| Check | Result |
| --- | --- |
| Setup and player | The Korean and English setup probes tested an empty folder, retry, the WAV count, request copy UI and management. The probe used a simulated clipboard and folder picker. The player restored choices after restart and verified exports for all three instruments. |
| Installation | The packaged app rejected an unpaired player launch. After an offline failure the installer retried, set up three temporary client profiles, launched the example and a recording folder through MCP, updated and uninstalled. The song and saved review survived. |
| Clients | Claude Code stdio and the Codex app server worked locally. No live Claude Desktop account, web chat or paid model call was used. |
| Regression | 72 tool tests, 251 script tests and 23 player tests. Three optional player cases ran in the separate format suite. All 14 Rust tests and Clippy passed. The older project fixture recovered decisions and reproduced four WAVs. |
| [TLA+](../formal/README.md) | All 12 bounded models passed. All 69 negative controls produced the expected counterexamples, including four checks of the new launch sequence. |
| [Project benchmark](../desktop/benchmark.py) | One run with 16 generated tracks and 100 preparations took 11.021 s for the edit loop, with 239,173,632 bytes peak process RSS. The analysis took 4.695 s cold and 0.003 s cached. |

The release is an ad hoc signed preview without Apple notarization. These
tests do not establish installation on an unfamiliar Mac, native Windows
support, an account connection for every client or musical preference.

<a id="placement"></a>

## Drums, guitar and bass in one workflow

December 18, 2026. Runtime through `de32385` on Apple silicon,
macOS 27.2.1, Python 3.12.13, NumPy 2.5.5 and SciPy 1.18.1. [Preview 4](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.4)
uses the earlier workflow. All examples below use generated signals.

### Does moving the fades protect the notes?

For a measured note the [renderer](../scripts/prepare.py) compares a fixed
pair of fades with a [search inside the same edit](../scripts/adaptive_joins.py).
Both versions use the same recordings, requested displacement and phase-linked
map across channels. The search may keep the original placement. The selected
map is saved before listening and reused for delivery. Existing explicit maps
and grid-only moves keep their joins.

The test supplied known attacks to separate placement from detection.
For every attack, the source interval from 2 ms before to 12 ms after had to
appear intact, once and outside the fades. The requested note had to arrive
at its destination. Every other attack had to stay in place. A case fails this
measure if any interval is affected. A second screen compared energy on the
two source arms with the result over 12 and 36 ms at each join. A drop of at
least 4.5 dB on any channel with reference above −60 dBFS counted once per case.
These are engineering screens. A musician may prefer the movement of two
nearby attacks together.

We froze the generator, input hashes, baseline and scoring code before the
final comparison. The three instruments each used 56 synthetic layouts with
separately seeded audio, one to eight channels, 22.05–96 kHz, eight meters
and shifts from −96 to +95.75 ms. Waveforms included transients, ringing
strings, reflections, noise and polarity differences. Each cell shows
**fixed → selected** cases. Lower is better.

| Instrument | Affected attack window | Large energy drop | Listen again | Inconclusive |
| --- | ---: | ---: | ---: | ---: |
| Drums | 39 → 18 | 23 → 10 | 52 → 32 | 1 → 1 |
| Guitar | 38 → 17 | 18 → 8 | 51 → 32 | 2 → 2 |
| Bass | 39 → 19 | 36 → 15 | 52 → 40 | 2 → 2 |
| Total · 168 | 116 → 54 | 77 → 33 | 155 → 104 | 5 → 5 |

- The intended sample landed exactly once in all 168 cases. Placement
  changed in 104. The primary measure improved in 62 and worsened in none.
  Across all cases 344 → 209 individual attack windows were affected.
  No new full-scale contacts or boundary steps met the screen.
- Eleven already flagged cases gained a spacing warning. One guitar case
  lost another 0.009 dB. All 42 stress cases still required listening.
  An exact two-sided paired sign test gives *p* ≈ 4.34 × 10⁻¹⁹ on these
  synthetic pairs. Repeated layouts cannot establish generalization to songs.
- Placement took 34.88 ms median and 58.94 ms at the 95th percentile,
  excluding scanning, detection and playback. The serial and parallel
  checkers agreed on all 272 distinct fixed and selected renders and reports.
- The decision required no failures or new overloads or steps, fewer affected
  cases overall and for at least two instruments, no per-instrument increase
  in affected attacks, displaced or repeated neighbors, large drops,
  warnings or inconclusive cases, and p95 under 100 ms. A previous 90-case
  variant raised inconclusive results from 3 to 9. A second variant on
  120 different cases took 101.75 ms at p95. Neither qualified. The final
  manifest retained a reference to 120 in a descriptive field. Its frozen
  case list, generator assertion, hashes and scoring all cover 168.
- The table records `ca17bf6`. A subsequent check in `aaed305` tests the
  whole attack window against both fade arms after placement. It can add a
  listening warning without changing the samples. We kept the original
  results sealed. See [replay and boundary tests](../scripts/test_adaptive_joins.py).
  The research fixtures are separate from the public regression tests.

File integrity and listening evidence have different consequences. An
altered signal, invalid map or movement mismatch stops the operation.
Acoustic warnings and weak evidence stay visible for the musician. Scores
cannot approve a take, predict preference or establish an advantage over
an unassisted model.

### Local setup and client checks

- `make check check-formats check-benchmark` passed Ruff, ty, the lock
  and export checks, 72 tool tests, 251 script tests and 23 player tests.
  Three player cases need the optional formats environment. The 41 benchmark
  cases are included in the tool suite. The six desktop state tests and
  two Rust release tests passed.
- A [three-instrument test](../scripts/test_adaptive_joins.py) places an
  incoming fade arm 9 ms after a known attack and the other arm 19 ms after
  it. The attack warning survives the player, reopening and a simulated
  selection in the receipt. [Upgrade checks](../tools/check-upgrade.sh)
  restored pre-Astryx approvals and history and reproduced four WAVs byte
  for byte.
- [The Mac probe](../desktop/check-mac.sh) used an isolated profile in
  WKWebView. It exercised Korean and English, failed writes, restart after
  a forced exit, song notes, a changed selection, previous-project access,
  A/B listening, simulated approvals and verified WAV and ZIP delivery for
  all three instruments. Steady stereo monitor RMS error stayed under
  0.000011 per side outside switches. The release build still warns about
  the 638 kB main JS chunk, about 210 kB compressed.
- [The client probe](../tools/check-client-local.py) reached Claude Code
  over stdio. The Codex app server called the tools directly, including
  analysis, proposals and previews for each instrument. No model turn,
  paid API, live Claude Desktop account or hosted chat was used.
- [TLC](../formal/README.md) checked eleven bounded models and 65 deliberate
  faults. Performance and Sharing explored 1,011 and 171 distinct states.
  Symbolic file identities do not prove acoustic properties.
- Five paired local runs after one warm-up compared managed Codex skill
  setup with `10d102e`. The managed skills directory went from 4 skills,
  652 files and 5,862,410 bytes to 1 skill, 6 files and 31,105 bytes.
  Median configuration time was 150.53 → 3.96 ms. This excludes the app,
  runtime, network and client startup. The test used disposable profiles.
- We compared the optional MCP `workflow` text against `629a1ee` under
  Korean and English locale tags. Default and band responses were identical
  (806 tokens). Explicit instrument requests kept the full shared guidance
  and the chosen section, yielding 590 tokens for drums, 596 for guitar and
  578 for bass. Counts use local tiktoken 0.14.0 with `o200k_base`. The
  predeclared threshold was at least 20% fewer tokens per named request.
  Protocol costs, conversation length and answer quality were not measured.

The sections below retain earlier results and the tool names of their builds.

## Recording layouts and listening checks

December 18, 2026. Local source through `3de9feb`, Apple silicon, macOS 27.2.1,
Python 3.12.13. [Preview 4](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.4) predates these changes. No
musician approvals, model defaults or released packages changed.

Ten synthetic layouts ran twice with different filenames, folders and
selection orders. There were 1–37 files and up to 39 physical channels.
The fixtures included unknown roles, repeated kicks, ambient-only takes,
mixed stereo and mono inputs and independent backing parts. Roles and
membership were **explicit**. These tests measure preservation after mapping.

| End-to-end requirement | `b7ecf5d` | `3de9feb` |
| --- | ---: | ---: |
| Retain the selected recordings in the analysis input | 4/20 | 20/20 |
| Export the correct files and match the independent PCM24 calculation | 8/20 | 20/20 |
| Complete the dry report | 0/20 | 20/20 |

The earlier path rejected 12 layouts before rendering. The other eight
needed additional measurement groups. A completed report can still request
listening. All paired exports matched after accounting for file order.
Twelve earlier mono cases retained the same fade rankings and PCM hashes.
See [layout tests](../scripts/test_track_layout.py) and [measurement rules](../references/fill-review.md#choose-channels-and-bands).

On synthetic guitar and bass takes, the stdio client measured a target,
13 linked files and 25 separate backing parts. Desktop worker and CLI
exports of the 14 linked recordings matched byte for byte. Duplicate paths
including hard links were rejected across roles. The compiled web UI with
a simulated bridge preserved 37 selections in order, disabled three backing
tracks and reset a removed reference to grid in both languages.

### The first hi-hat after a fill

A synthetic 120 BPM, 4/4 test used eight 48 kHz WAVs. The drum group was
kick, hi-hat, snare, stereo overheads and room. Lead guitar, rhythm guitar
and bass stayed independent. The first two sixteenth-note slots of bar 2
had no hi-hat. The second kick and the first hi-hat shared the third slot.

1. A local stdio client called `inventory`, checked the IDs and ran
   `screen_drums`. In bar 2, `drum_hits` measured the kick and hat at
   +12 and +22 ms relative to the lead guitar.
2. After sharing a disposable project, the test read `current_project` and
   sent `propose_sections` a 12 ms advance at bar 2, beat 1.5. The worker
   prepared A (original), B (12 ms earlier) and C (6 ms earlier). Export
   failed before a choice was recorded.
3. The test simulated a B approval locally. Two 25 ms linear crossfades
   moved the group by −576 samples and returned it to zero delay. The
   output peaks shifted from 2,262 and 2,272 ms to 2,250 and 2,260 ms.
   The 10 ms spacing survived. Five WAVs with six channels and the ZIP
   verified against the edit map. The eight source hashes stayed unchanged.

This tests the handoff and sample positions. The musician still chooses
the reference, the linked tracks and the version to keep.

### What the checks caught

- [Source reuse](../scripts/test_join_review.py) without a detected attack
  went from 0/96 to 96/96 detections with 0/224 false alerts on synthetic
  controls. Two adjacent changing source frames must recur outside fades.
  A warning invites listening.
- [Decay checks](../scripts/test_decay_context.py) mapped the source arms
  before smoothing. A nearby untouched burst triggered 288/288 false low-band
  alerts with the old calculation and 0/288 with mapped energy. A simulated
  high-band counterpart showed the same pattern. The new calculation flagged
  24/24 cancellation controls, cleared 24/24 aligned examples and marked 24
  silent windows weak.
- [Pair measurements](../scripts/test_phase_windows.py) reproduced an
  earlier 196-join table within 0.001 dB. On 199 joins of the same development
  recording, 33,385 pair, band and window combinations were measurable and
  47 were weak. None crossed the 3 dB loss threshold at 60 or 100 ms.
  Individual-channel decay still warranted **review**. There were 72 short
  warnings at 68 joins. At 24 ms, eight still crossed the threshold when
  centered on the original warning. Searching for the lowest value again
  within each fade found 12, which we used for the sensitivity check below.
  Neither method found any at 40, 60 or 100 ms among those 72 cases.
  Simulated sums cannot establish compatibility with the actual DAW mix.

Two experimental searches revisited the same 22 unresolved move maps in
the [inspection study](#inspecting-a-passage-on-demand). Neither met the
five additional clear cases required. Both initially cleared five. Further
attack, decay and simulated monitoring tests left **three** from 9,840
trials in 9.4 s and **two** from 34,302 trials in 26.0 s. The second search
had seen an earlier validation test. No automatic repair was adopted.
A separate sensitivity check at the 12 persistent joins retained three
technical candidates for listening. No audio was published from the search.

### Cost and regression checks

Two local process runs per version on that dry report averaged 13.60 s
and 740 MiB peak RSS at `b7ecf5d`, then 10.72 s and 159 MiB after streaming
the attack detector at `72b2a61`. A final run took 11.87 s and 162 MiB.
The report matched after excluding the new channel-count and band metadata.
These are observations on one machine and one song.

- `make check` ran 277 tests with three optional skips. `make check-formats`
  passed all 23 player tests. `make check-benchmark` passed 41 tests that
  overlap the main suite.
- `make check-tla` passed nine bounded models and 39 expected counterexamples.
  The two new [models](../formal/README.md) covered 46,305 reuse states and
  2,688 layout states. They check index and ownership logic. Signal checks
  run separately.
- `desktop/check-mac.sh` and the Rust release test passed on a disposable
  build. The native WebView restored decisions across restarts, tested
  playback, guitar and bass exports, drum verification and a blocked delivery.
  Maximum steady stereo RMS error was 0.00001084 per side on the synthetic
  monitor, excluding switches. The production frontend build passed with
  a Vite warning about the size of its main JavaScript chunk.

## Response size and round trips

December 18, 2026. Source `3de9feb`. With synthetic WAVs and an actual
local stdio MCP client, we read every row in four alternating trials.
Sizes use compactly serialized UTF-8 structured responses. They exclude
request bodies, protocol overhead and model usage.

| Query | Whole response | Compact pages | Larger page |
| --- | ---: | ---: | ---: |
| One file | 100 B | 124 B | 124 B |
| 129 files | 11,364 B | 5,923 B in 5 calls | 5,608 B in 2 calls |
| One guitar note | 340 B | 354 B | — |
| 64 guitar notes | 7,102 B | 3,132 B in 3 calls | — |
| 64 bass notes | 7,082 B | 3,126 B in 3 calls | — |
| 64 drum hits | — | 4,788 B in 3 calls | 4,456 B in 1 call |

The default pages were 32 files or 24 events. Larger pages requested 128.
The inventory rows preserved order, names and formats. Hit pages matched
exactly. String pages agreed on sample positions, reference differences
and gaps. Full mode includes ranking while compact mode adds other estimates.
For local questions a single page may suffice.

### Which calculations to keep optional

We replayed 314 recorded calls from the study below with the original code.
In 79 interval queries the basic lookup returned all the same raw rows and
page boundaries. Derived fields raised their combined response size from
112,858 to 225,053 bytes. The separate move check used 6,456 bytes over
40 calls. In 29 of the 36 replies that used it, the submitted move matched
a tested move. Holding each reply and its queries fixed, all 159 replies
still had the same observable evidence IDs and expanded answers when we
omitted move checks and substituted basic lookups for interval queries.

This is a post-hoc test of data availability. A model could reason
differently without the additional calculations. The two helpers were
offered together in the experiment. The earlier study cannot attribute
a gain or loss to either one alone. Keep them experimental.

## Inspecting a passage on demand

December 17–18, 2026. Apple silicon, macOS 27.2.1, Python 3.12.13.
The [inspection study](developer.md#let-the-agent-choose-what-to-inspect)
used the scorer at `d261a15`. Each new session had to find its own
measurements. The baseline could query the take. The short instructions
were written for the study. No condition loaded the full drum skill.
We kept recordings, answer keys and prior approvals local. One model
at low reasoning effort ran two counterbalanced repetitions of 14
questions from one recording and six synthetic controls.

**BLOCK** for the planned comparison of C with A. Of 160 attempts, 159
returned a reply. The runner stopped on an unfamiliar wait event in A.
We preserved the interruption, handled the event and ran only the
remaining items. We replayed all available replies and 314 tool calls.
These descriptive results cover the 27 complete real question–repeat
sets. Tokens are mean uncached input plus output per reply. Times are
median turn durations excluding setup and offline verification.

| Condition | Diagnosis | Edit design | Musical reference | Tokens | Time |
| --- | ---: | ---: | ---: | ---: | ---: |
| A · Basic lookup | 23 | 26 | 25 | 10,078 | 13.8 s |
| B · A plus instructions | 22 | 26 | 26 | 10,567 | 14.8 s |
| C · A plus interval and move checks | 23 | 26 | 26 | 11,217 | 16.6 s |
| D · Both additions | 22 | 26 | 26 | 12,298 | 16.1 s |

C gained one diagnosis, lost one and tied 25 while using 11.3% more
tokens. Neither outcome for the missing A reply could produce the
required seven percentage point gain. All four conditions passed 12/12
synthetic diagnoses. The experiment did not specify the response language.
Of 159 explanations for Korean prompts, 33 contained no Hangul. Future
studies should specify the language and register equivalent names for the
same hit before collecting replies. No default changed.

Of 111 real replies, 63 did not qualify for rendering. Of the 48 linked
renders, 31 passed and 17 raised tom low-frequency energy warnings.
None was refused. All 16 six-stroke roll proposals reduced the variation
in the five internal intervals, yet nine raised warnings. Limiting fades
to 5, 10 or 15 ms left nine of 11 separate historical reconstructions
without a feasible placement.

An exploratory search revisited only flagged joins, keeping hit locations
and shared channel moves fixed. Across this and the two earlier studies
on the same recording, it cleared eight of 30 flagged proposals among
55 distinct move maps. No accepted candidate worsened a held-out energy
measure by more than 0.5 dB. These signal checks cannot establish listening
preference or compatibility with a particular mix.

At `ecccbec`, `make check` passed 239 tests with three optional skips.
`make check-formats` passed 23/23 and `make check-benchmark` passed 41/41.
`make check-tla` checked seven bounded models and 33 expected
counterexamples. The inspection model explored 32 distinct states and
caught all four guard removals.

## Decisions after detection

December 17, 2026. Local development study on Apple silicon, macOS 27.2.1,
Python 3.12.13. The [fixed-observation protocol](developer.md#fixed-observations)
compared the same structured request with and without the drum skill text.
The model received numeric observations and explicit constraints. The owner
kept audio, approval history and scoring keys local. Tools and automatic
skill loading were off. Each study used two counterbalanced repetitions of
14 questions from one recording and six separate synthetic controls.

| Frozen scorer | Evidence | Real diagnosis | Design | Reference | All three | Control diagnosis |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `da96961` | Requested differences | 28 → 28 | 28 → 28 | 26 → 26 | 26 → 26 | 12 → 12 |
| `40fb8c9` | Agent-selected pairs | 28 → 28 | 26 → 26 | 27 → 27 | 25 → 26 | 12 → 11 |

Counts read from baseline to added text, out of 28 real or 12 control
attempts per condition. Replaying all 160 responses with the frozen sources
reproduced both reports. **HOLD** in both studies. Diagnosis needed at least
seven percentage points of improvement with no paired regressions. Baseline
diagnosis was already perfect on these structured inputs. The second study
added a median 282 uncached-plus-output tokens per real pair. Two design
losses in each arm came from choosing review when the key required keep.
Both left the audio untouched. Original scores stand. Future trials can
predeclare equivalent cues and accepted actions.

We rendered 83 eligible real proposals including repeats. All met the
linked PCM24 map checks. Of 26 distinct renders, 17 raised listening
warnings. A denser fade search with additional energy checks cleared one
of seven flagged renders unique to the second study. No production change
followed. This study cannot establish listening preference, performance on
new recordings or end-to-end plugin behavior.

Source `f10554f` passed `make check-benchmark` (31 tests) and `make check`
(229 passed, three optional skips). `make check-formats` passed all 23
player tests including those three. `make check-tla` checked six bounded
models and 29 expected counterexamples. The evidence model explored 2,049
states and caught all nine guard removals. Its scope is the decision rule.
PCM integrity is checked separately on the rendered samples.

## Agent evidence gate

December 17, 2026. Apple silicon, macOS 27.2.1, Python 3.12.13. Local source
following `9f75e80`. The [paired evidence check](developer.md#agent-evidence)
is a developer command. CI uses synthetic fixtures. No recording, account
or model access is needed to test the decision rules.

The owner-side audit checked 111 earlier responses and 80 fresh responses
from one recording. The new trials used the pre-fix engine at `04291bd`,
the same eight development questions, Codex CLI 0.177.4, one model at low
effort and read-only MCP calls. All 80 included measured hits. Each
study ran its own control. We kept invalid answers and scored them
as zero. F1 below is the mean over questions at 15 ms, on a 0–100 scale.

| Change | Pairs | Whole-loop errors | F1 | Outcome |
| --- | ---: | ---: | ---: | --- |
| Hit lookup bounds | 8 | 3 → 2 | 91.7 → 57.5 | Hold. Three invalid replies. |
| Final response schema | 8 | 3 → 4 | 91.7 → 79.2 | Hold. No gain in completed replies. |
| Add bounds within the schema condition | 8 | 4 → 2 | 79.2 → 91.7 | Local to that condition. No reduction in hit lookup errors. |
| Add role guidance to both changes | 8 | 2 → 0 | 91.7 → 90.8 | Hold. One roll regressed. |
| Role guidance alone, order reversed on repeat | 16 | 8 → 3 | 80.8 → 70.8 | Hold. Usable answers fell from 15 to 12. |

The middle three comparisons share the same 32 responses. No new agent
default qualified. Results concern this harness and recording. They do not
measure the subsequent downbeat fix, an independent recording or perceived
sound quality. Of eight overlapping historical comparisons, four lacked
complete execution traces and four remained on hold.

The real Make targets accepted the local result only in development and
rejected a stale candidate. `make check` passed 210 tests and skipped three
optional tests. All 23 player tests passed with `make check-formats`. Ruff,
ty, lockfile and export checks passed. `make check-tla` checked the five
existing models plus 257 [evidence states](../formal/README.md#agent-development-evidence).
Disabling each of 26 guards, including six for evidence, produced the
expected counterexample. Neither a pass nor a model check approves a take.

## Counting an early first attack

December 17, 2026. Mac, Apple silicon. Against `04291bd`, the mapped first
bar lost an attack just ahead of the downbeat even with 500 ms of pre-roll.
With the change, the second kick fell within 15 ms of the known synthetic
target in 36/36 cases, up from 0/36. All 24 late controls still agreed with
the fixed grid. The [test](../tools/test_onset_context.py) crosses 44.1, 48
and 96 kHz with 60, 72, 90 and 120 BPM. The earlier pickup stays outside
bar one. A cut that removes the attack still loses the first kick.

[Boundary cases](../scripts/test_tempo_review.py) cover fractional radii,
meter changes, a reference track and an event one sample too early.
[The stdio test](../scripts/test_bridge.py) queries the same audio twice
with different grid settings. In a separate private check on one recording,
agreement with three historical time estimates within 15 ms rose from
one bar to three. The internal bar stayed unchanged. This measures indexing
of already detected attacks. It says nothing about listening preference.

## Compact inventory pagination

December 17, 2026. Local source based on `15a08ae`, Apple silicon. The MCP
`inventory` description now states the page size, default and offset bounds.
The schema, validation and audio processing are unchanged.

In six paired file queries on one private recording, both descriptions led to
six correct answers. Stating the bounds raised one-call successes from one to
six and reduced total calls from eleven to six. Each condition ran once per
query with only MCP available. These exploratory results cover file lookup.
They do not establish a general improvement in musical judgment or speed.

[The stdio test](../scripts/test_bridge.py) checks the advertised limits,
reads 129 synthetic files in pages of 128 and one, checks the default and
minimum page sizes and rejects three invalid requests. `make check` passed
196 tests and skipped three optional cases. `make check-formats` passed all
23 player tests. `make check-tla` reproduced the five state counts and 20
expected counterexamples below. TLC covers the modeled workflows only.

## Local regression checks at `80d5414`

December 16, 2026. Apple silicon, source through `80d5414`. Run `make check`,
`make check-formats` and `make check-tla`. The default run passed 195 tests and
skipped three optional cases. All 23 player tests passed with optional formats.
Ruff, formatting, lockfile consistency and ty passed. TLC explored 5,833 review,
102 project, 19 release, 17 relay and 81 export states. Disabling each of
20 guards individually produced its expected counterexample. Bounded models
assume reliable change detection and atomic publication. They cannot certify
audio quality or behavior on untested filesystems.

- [Publication tests](../scripts/test_publication.py) exercise grouped PCM,
  changed inputs and competing destinations. [Strings tests](../scripts/test_strings_export.py)
  check staged mutation, managed locks and destination races. Linux and Windows
  publication paths still need native verification.
- [Drum tests](../scripts/test_drum_audit.py) compare arbitrary excerpt offsets
  at 44.1, 48 and 96 kHz. Anchor analysis bins to the song. Share the same
  detection reference between renders. Preserve filter context and recheck
  the full song near excerpt boundaries. A changed detector count warrants
  listening and does not establish a new note or audible defect.
- For private evaluations, freeze source hashes and historical choices on the
  evaluator side. Give offline workers read-only excerpts, then send only
  de-identified questions and numeric observations to fresh tool-disabled
  sessions. Alternate condition order, compare identical input hashes, count
  extra timestamps alongside matches, and record cached input, output and elapsed
  time separately. Keep calibration and retests separate from held-out results.
  Never commit recordings, prompts, account data or answer keys.

A single-song exploratory run covered 23 sections, 14 diagnoses and 11 tail
comparisons. They overlap. Adding the compact drum instructions to the same
measurements showed no clear overall advantage. Weak onset candidates helped
both conditions recover missing strokes in a targeted retest. Keep these checks
available on demand. No automatic preference, model ranking or cross-song
quality claim follows from this run.

## Preview 4 checks

On Apple silicon, a Codex model using synthetic drums chose inventory, drum screening and one bar of hits. It estimated a 26 ms late snare at about 24 ms and left the recordings unchanged. Claude Code connected over stdio. The Codex client probe also staged drum, guitar and bass comparisons.

- The default Python run passed 182 cases and skipped three. All 23 player cases passed with optional formats. Four bounded TLC models and 13 negative controls ran, including archived relay checks. These models do not establish audio quality.
- The Mac WebView probe confirmed a song note, stopped sharing, restored it on reconnection and forgot it without changing approvals. The [first listen script](../tools/musician/first-listen.ko.md) still needs five independent musicians.
- The delivery verifier compared eight mono PCM24 tracks sample by sample after DAW import. File metadata differed, audio matched. See [independent guitar measurements](onset-research.ko.md). Independent bass and drum evaluation remains open.
- [Chrome for Testing probe](../research/check_browser_local.py) passed with a disposable extension and a synthetic demo. It tests native messaging only. It has no page access and ships outside the installer. Regular ChatGPT and Claude web sessions remain unverified. No hosted relay is included.

## Preview 3 development checks

December 2026, Apple silicon. The local client probe used isolated profiles.
Claude Code reported a connected server. Codex app-server read inventory,
measured drums, staged a proposal and produced A/B previews plus separate
guitar and bass A/B/C comparisons. No model turn or personal account was used.

- Python ran 180 cases across relay, tools, engine and player. Three optional
  cases skipped in the default player suite. All 23 player cases passed with
  optional formats. Ruff, ty, Rust tests, Clippy and the legacy upgrade passed.
- The Mac WebView tests covered two languages, restart, approvals and delivery.
  The player-ready indicator confirms an installed runtime, not each AI account.
- TLC explored 5,833 review, 102 project, 19 release and 17 relay states.
  Disabling each of 13 guards separately produced a counterexample.
- A synthetic 4-second, 96 kHz, 16-track stereo workload compared with
  e9ee29a reduced observed peak process memory from 265 to 137 MiB for guitar
  and 344 to 133 MiB for bass. One 18-note bass response reduced the measurement
  payload from 3,070 to 967 bytes. These are individual observations, not model
  token counts or estimates for a full song.
- [Relay tests](../relay/) used in-process HTTP, an ephemeral RSA key and a
  real local stdio server with a synthetic WAV. No public endpoint or linked
  ChatGPT or Claude web account was involved. Test live issuer authorization,
  revocation and client compatibility before any web launch.

Mac follow-up checks include a clean physical Mac, local client account tests,
independent performance annotations, real listening sessions and the five-person
onboarding trial. Windows is a separate platform investigation. Do not count development fixtures as musician feedback.

## Preview 2 evidence

Recorded on Apple silicon, macOS 27.2.1, December 2026. These results describe the [tagged build](https://github.com/catuscio/baktune/tree/v0.1.0-preview.2), not a guarantee for current development. [Original test notes](https://github.com/catuscio/baktune/blob/v0.1.0-preview.2/docs/compatibility.ko.md) include earlier runs and retries.

| Scope | Evidence | Still to verify |
| --- | --- | --- |
| Installation | Temporary home, English and Korean setup, offline failure and retry, three client profiles, example and folder launch through local MCP, blocked direct player launch, update, removal and retention | Clean Mac with no developer tools, Finder permissions and download warning |
| AI | Codex CLI tool calls with synthetic WAVs, Claude Code local connection, Claude Desktop configuration tested via SDK, separate ChatGPT example prototype | Real conversations, desktop permissions, plugin distribution and web pairing |
| Engine | 168 Python checks, Rust test, optional formats and upgrade from a pre-Astryx project with restored choices, history and four identical WAVs | External devices and long sessions |
| Formal | TLC checked 5,833 approval, 102 project and 19 recovery states. Removing ten guards separately produced counterexamples | Models cover their specified bounds. See [TLA+](../formal/README.md) |
| Distribution | Unnotarized Apple silicon preview. Earlier Intel development builds ran under Rosetta. Windows cases simulated on Mac | Native Windows and Intel installations, signing and notarization |

## Audio baseline

- Synthetic drum matrix across 44.1, 48, 96 and 22.05 kHz with 2, 8, 4 and 32 mics respectively. All 46 outputs matched independent PCM24 expectations. A private eight-channel legacy map reproduced 199 fades across 45 passages with zero difference outside fades and up to one PCM24 step inside. Preserve previous approvals with their original audio. Never transfer them to a new render.
- Two separate stereo float32 guitar performances and a mono PCM24 bass performance retained source hashes. Candidate hashes and unchanged samples outside the test passages matched. [Onset measurements](#onset-evaluation) use development data. [Research protocol](onset-research.ko.md) describes held-out evaluation.
- Fixed stereo WebKit checks compared solo, mono, click and return signals. Stable windows excluded the first 60 ms and final 20 ms between switches. Verify real cymbal and tom tails, polarity, guitar bends and bass releases in context.
- A five-minute 48 kHz synthetic 16-channel session took 4.30 s for the first analysis and 2.7 ms for cache reuse. Preparing 100 two-second edits took 2.98 s and added about 86 MiB. Peak worker RSS increased from about 202 MiB at 10 edits to 215 MiB at 100. These are observations on one setup.

## Before a release

Run on a clean checkout. Use temporary profiles and synthetic audio. The install check may download dependencies.

```sh
make check-p0
make check-formats
tools/check-upgrade.sh
uv run --locked --extra mcp python tools/check-client-local.py
uv run --locked --extra mcp python desktop/benchmark.py --projects --edits 100
out=$(tools/mac/free-preview.sh | tail -1)
tools/mac/check-connect.sh "$out/BakTune/BakTune.app"
tools/mac/check-install.sh "$out/BakTune/BakTune.app"
```

Use tools/mac/check-volume.sh on a disposable Mac volume, desktop/check-mac.sh --intel with Rosetta and tools/platform-windows.ps1 on Windows as separate platform checks. For signed releases use `tools/mac/release.sh /path/to/BakTune.app --notarize` with BAKTUNE_SIGN_ID and BAKTUNE_NOTARY_PROFILE. Keep credentials out of source. Check the published ZIP and checksum after download.

For each enabled client record the app version, mode, restrictions, successful tool call, open player, approval and verified export. Verify that rejection, stale proposals and disconnect preserve previous decisions. Separately test an unfamiliar Mac with five non-developer musicians. Give them only the repository link. The target is four independent completions through installation, first comparison, a requested change, approval and verified export. **No participants have been scored yet.**

## Onset evaluation

Development check on [IDMT-SMT-Bass Single Track](https://zenodo.org/records/7544099) and a subset of [IDMT-SMT-Guitar](https://zenodo.org/records/7544110). Recordings and annotations stay outside the repository. Follow each dataset's usage terms. Keep the bass archive as bass.zip in a private directory, with the first three Ibanez 2820 slow rock_blues 100 BPM WAVs and their matching onset TXT files alongside it. Run `uv run --locked scripts/evaluate_strings.py /path/to/directory`.

| Material | Annotated | Detected | Matched | Precision | Recall | Median absolute error of matches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bass, 17 tracks | 948 | 1041 | 776 | 74.5% | 81.9% | 10.5 ms |
| Guitar, 3 tracks | 131 | 135 | 108 | 80.0% | 82.4% | 4.6 ms |

The evaluator uses chronological one-to-one pairing within ±30 ms. The fixed 100 BPM parameter sets detector separation only. We tuned the bass window and thresholds on these recordings. This is a development measurement with no held-out validation. The 30 ms tolerance defines scoring, not a musical target. Bass release estimates were available on 303 matched notes with median absolute difference 34.8 ms. No guitar release annotations were used. Verify all markers, especially quiet attacks, legato, changes in tone and releases. There is no automatic correction based on these statistics.

## Browser checks

Use generated audio in a fresh browser tab. The test changes local decisions in a synthetic session and restores the old key in a finally block. It routes Web Audio through a silent gain node and closes the context at the end. Reload the tab after running it. Never run it on a musician's review.

```sh
uv run --locked scripts/demo.py ../qa-standard
uv run --locked scripts/demo.py ../qa-many --many
uv run --locked scripts/demo.py ../qa-final --mode final --locale ko
uv run --locked assets/player/serve_studio.py ../qa-standard/studio --port 18831
```

Run the server separately for the other two studios on ports 18832 and 18833. Use a browser runner with a Playwright-compatible page. Load [check_player.js](../tools/check_player.js) into the runner's JavaScript scope. Pass the page object to `checkPlayer`. The helper needs real pointer activation and an active tab for audio and animation frames.

```js
await page.setViewportSize({ width: 390, height: 680 })
await page.goto("http://127.0.0.1:18831/index.html?1")
console.log(await checkPlayer(page))
```

Check standard mode at 1440 and 768 px, many variants at 320 px and final mode at 390 and 1200 px. Inspect the screenshots for clipped labels, covered controls and waveform readability. Try keyboard navigation between sections, then verify that a canceled approval stays canceled after reload. Replace a preview in a throwaway build and check the stale-decision warning.

On the actual project, check the number of sections, current title, range and playing time, drawer alignment, version availability and the controls for the supplied tracks. Compare the preview PCM with the current dry mix separately. Keep actual user decisions intact.

### Regression checks

Run `make check` from the repository root to include the static CSS and playback checks. Run `checkPlayer(page)` separately in each fresh demo tab. Use another fresh tab on section 1 of the many-version demo for the resize and keyboard checks.

```js
console.log(await checkResponsive(page))
```

This test switches versions, resizes the viewport, scrolls the strip, then opens and dismisses nested dialogs. It leaves decisions unchanged. For the retry check, use a disposable server with only the demo index. Load it without section data, restore the numbered demo folder and press Retry. Apply the [review checklist](../assets/player/DESIGN.md#repeatable-interface-review) to screenshots and manual checks.

## Local feedback development checks

Tested with synthetic text on macOS. The native debug setup window acknowledged stdin from a test launcher. Browser checks with simulated IPC covered editing reply preferences, cancellation and retry after an unconfirmed response. The Rust transport and isolated Unix socket receiver were tested together for duplicate delivery and changed content under the same ID. The installed conversation tool was tested without song selection using a mocked launcher. No hosted delivery, production retention policy or live assistant session was tested.

## Feedback-enabled Mac candidate

Built separately with BAKTUNE_FEEDBACK_LIVE=1. Verified the ad hoc signature and temporary Codex and Claude Desktop registration, then called prepare_feedback over installed MCP stdio without granting song access. The packaged app acknowledged the draft. Tested the same macOS HTTPS transport with one synthetic message and no email. The receiver returned 201. Verified inbox access controls, status changes and deletion of that test record. A separate Python HTTP client received 403. No live AI conversations, signed distribution, or automated clicks on the native send confirmation were tested.

## Preview 8 update checks

On Apple silicon, the Rust tests cover numeric preview ordering, stable promotion, incomplete assets and malformed tags. The public GitHub list returned Preview 7 before publication. Preview 7 uses only the stable endpoint and requires a manual download. Future in-app update notifications have not been exercised against a published Preview 9.

## Preview 9 session recovery

The Mac setup probe exercised both session buttons in Korean and English with an isolated home and simulated handoff. Rust tests checked pairing with empty and selected folder markers and rejected symlinks. Legacy import tests covered mismatched sources, changes during import and reopening unapproved comparisons. Existing releases through Preview 8 still require entry through the assistant.

### Signed preview update checks

Run `make check-tla` for Update and its five negative controls. Run `cargo test --release --locked --manifest-path desktop/updater/Cargo.toml` on macOS for invalid signatures, tag validation, startup and setup rollback. Use the [local roundtrip](developer.md#macos-preview-updates) with signed assets for tampering, bundle exchange, real startup and replay rejection. Set `BAKTUNE_TEST_CONNECTED=1` for an isolated installation with synthetic WAV files and disposable Codex, Claude Code and Claude Desktop profiles. It requires network access for the locked runtime dependencies. Check that the runtime changes, the profiles remain connected and the original folder and kick recording survive. Test the published release path separately with a later signed build.

Preview 10 was tested locally on Apple silicon using a disposable copy of Preview 9 as the previous bundle and the new helper as the installer. The signed ZIP passed replacement, startup, connection refresh, folder and recording preservation, tamper and replay checks. Preview 9 itself still requires manual installation. TLC explored 39 distinct update states and found the expected counterexample for each of five disabled guards. A future GitHub-hosted upgrade from Preview 10 remains untested.

## Preview 11 package checks

December 19, 2026 · [Preview 11](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.11) · `03ffe09` · Apple M4 Pro · macOS 27.2.1

The arm64 ZIP is 61,508,661 bytes. Its SHA-256 is `4af29b428ace8e05a2275f34eafee1bb4753eb52bf5d926a1aca4d5efc173ff6`. The app uses an ad hoc signature. Its updater checks a separate Ed25519 signature. This build has no Apple notarization.

| Check | Observed result |
| --- | --- |
| Installation | The packaged app prepared its local engine offline. A fresh connection, repair, relocation, reconnect, removal and an isolated feedback draft passed in disposable profiles. Setup and the player rejected invalid handoffs. |
| Engine recovery | A forced stop during a synthetic WAV scan was followed by a successful scan in 305 ms. All 100 subsequent launches completed. Median cold scan time was 304 ms including startup. The WAV digest was unchanged. |
| Forced host exit | The worker and its deliberately blocked analyzer both exited when their test host disappeared. The worker rejected a mismatched parent and a shared process group. |
| Sustained run | The first 15-minute interval completed with 897 warm scans. The extended test was stopped after about 24 minutes. There is no eight-hour result. |
| Local clients | In temporary profiles, Claude Code 2.1.334 connected over stdio. Codex CLI 0.179.0 exercised inventory, analysis, proposals, instrument previews, chat registration and disconnect. Neither test required a model turn. |
| Player | Native and Rosetta development probes checked Korean and English setup, reopening work, approvals and WAV delivery for drums, guitar and bass. The packaged app rejected the probe switch. Older saved choices reproduced four identical WAV files. |
| Updates | The Preview 10 and 11 installers each accepted the signed ZIP, retained three client profiles and source WAVs, and rejected tampered data and replay. Simulated loss of the installer progress pipe before verification or exchange kept the prior app intact. These were local installer tests using the release assets. |
| Automated checks | The Mac run passed 396 Python tests, 28 optional format tests and 37 Rust tests. Separate integrations exercised local feedback and the signed installer. TLC checked 20 models and observed 109 expected counterexamples with individual guards disabled. |

The timing measurements use a one-second, mono 48 kHz PCM24 file. They describe an engine inventory request on one Mac. They do not measure a full song analysis. The runs did not cover every supported macOS version, a physical Intel Mac, Windows packaging or a real cloud AI session.

Set `app` to the path of the packaged BakTune.app on a Mac with a GUI.
Use a test account for release checks.

```sh
tools/mac/check-install.sh "$app"
.venv/bin/python desktop/check-owner.py "$app/Contents/MacOS/BakTune"
.venv/bin/python tools/mac/check-engine.py "$app" --restarts 100
.venv/bin/python tools/mac/check-engine.py "$app" --hours 8
```

The owner test checks launch forwarding and rejects a foreign socket client
and a mismatched folder. The engine test uses a synthetic WAV, checks its
digest and measures cold recovery after forced termination. The last command
adds a sustained load test. Record its result separately from the restart run.

## Preview 12 package checks

December 19, 2026 · [Preview 12](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.12) · [`9f61af6`](https://github.com/catuscio/baktune/commit/9f61af6f23f35a4075febff61693fbdf3a00acf6) · Apple M4 Pro · macOS 27.2.1

The Apple silicon ZIP is 61,635,470 bytes. SHA-256 is `5eabc9863cd66f826a588cfb086801739694c8981c9b34ab450e643d66ee8b2f`. The build uses an ad hoc macOS signature and a separate Ed25519 update signature. It has no Apple notarization.

| Check | Observed result |
| --- | --- |
| Native player | Korean and English development probes exercised the WebGL orb and fallback, repeated launch, display preferences, playback, save recovery, linked edits, approval and WAV delivery on synthetic sessions. The release app excludes the probe switches. |
| Relaunch | During stress testing a complete 124-byte request timed out waiting for the socket to close. The receiver now checks the declared length and reads exactly that many bytes. Eight 64-request runs passed on the test build. The signed app passed 16 and 64 consecutive launches with a closed stdout reader in separate disposable profiles. It rejected an unrelated client, a wrong folder and an attempt to replace a real session with the demo. |
| Recovery | After forced termination during a synthetic WAV scan the packaged engine recovered in 352 ms. All 100 restarts passed with median cold scan time of 324 ms and p95 of 467 ms. The source digest was unchanged. These times include startup for one second of mono audio. There was no extended soak test. |
| Update | A temporary copy of Preview 11 rejected a modified archive and accepted the signed Preview 12 ZIP. The local installer test checked replay rejection, the selected folder, connection entries for three clients and unchanged source samples. Both update helpers verified the detached signature. |
| Packs | A separate native setup probe used the packaged engine in a disposable profile. It checked explicit import with a fixture file picker, activation, mutual exclusion of beat models, independent guitar selection, a corrupted runtime, repeated DSP fallback warnings, and removal with cancel and confirm. |
| Published update | In two disposable homes, the stock Preview 11 helper downloaded the public release, verified the signature, installed Preview 12 and relaunched it. A fixed-folder session exposed 11 tools. A chat session started without a song, exposed 17 tools, returned English and Korean analysis guidance and refreshed the Codex and Claude Code skill files. Both preserved three client configurations and two WAV digests without installing packs. The helper was invoked directly. The menu click and a live model turn were not tested. |
| Published downloads | The sizes and SHA-256 digests of all eight published assets matched the local files. A native test build using the packaged engine downloaded the selected runtime and both beat models from the release and Basic Pitch from Spotify. All four passed integrity checks. On six seconds of synthetic notes at 120 BPM, Small returned 120 BPM, Full returned 230.77 BPM and the guitar model reported 11 candidates. This checks delivery and inference. It also illustrates the risk of doubling the tempo. |
| Regression tests | 493 Python tests, 29 optional format cases, 14 Node tests, 40 Rust desktop tests and 4 Rust updater tests passed. The older approval fixture reproduced four WAVs byte for byte. The [compatibility run](https://github.com/catuscio/baktune/actions/runs/50382302864) covers Linux, macOS and bounded models. |
| Formal checks | TLC completed 23 bounded models and found 126 expected counterexamples with selected safeguards disabled. The [launch frame model](../formal/LaunchFrame.tla) explored 40 states, including a complete request with the sender still waiting for a response. |

The two local recording sessions were evaluated on `a2e3ab6`. Analysis, editing and player source remained unchanged in the launch fix. File hashes and automated checks cannot establish perceived quality or the timing of unlabelled hits. Musician listening and manual annotations remain open.

### Optional analysis packs

Run the registry tests in scripts/test_model_packs.py and the adapter tests
without installed models. Check the independent [beat](../research/beat_candidates.md)
and [string](../research/string_candidates.md) probes separately. On a disposable
macOS arm64 profile, import runtime.zip and the pinned ONNX files, enable each,
check offline evidence, switch beat models, then remove the runtime. Compare
the source samples, manual tempo and approvals before and after. A mock passing
does not establish model accuracy or a packaged UI pass.
