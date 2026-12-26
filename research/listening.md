# Local paired preference and ABX / 로컬 쌍대 선호·ABX 청취

**No human results.** The offline [CLI](listening.py) compares e955d16 and
the December 26 candidate on the same timing move. It never opens musician recordings or changes
approval. One run per consenting listener. The preparer holds the private
key and stays out of the listening session. Neither the facilitator nor
the listener sees version identities or the key. Use separate local
accounts or a supervised playback terminal with only the prompts visible.
Do not inspect files, checksums or process output while listening. This is
procedural blinding. A person with file access can recognize X by bytes.

**사람의 청취 결과는 없다.** 같은 이동을 적용한 e955d16과 12월 26일 개발본의 로컬
연구용 비교다. 사용자 음원과 승인은 건드리지 않는다. 동의한 청취자당
한 번만 진행한다. 준비자는 키를 보관하고 청취에 참여하지 않는다.
진행자와 청취자 모두 버전과 정답을 모르게 계정을 분리하거나 안내문만
보이는 감독하의 단말을 쓴다. 파일·해시·프로세스를 살펴보면 X의 답을
알 수 있으므로 청취 중 접근을 금한다. 맹검은 운영 절차에 의존한다.

The December 26 revision pins the current renderer and fixture after
reproducing both earlier 24-case stimulus digests exactly. These mono
cases do not test the new multichannel fallback. Use the original
protocol from commit `5cc1dd7` to audit older manifests.

12월 26일에는 양쪽 24건씩의 자극 해시가 이전과 정확히 일치한 것을
확인한 뒤 렌더러와 생성기 버전을 고정했다. 단일 채널이라 다중 마이크
복구 경로는 평가하지 않는다. 이전 실험 기록은 `5cc1dd7`에 있는
기존 프로토콜로 검증한다.

## Prepare and verify / 준비와 검증

macOS, Python 3.12.13, NumPy 2.5.5, SciPy 1.18.1. From the repository
root, with a fresh ignored directory. Use trusted local source only.
Keep the printed commitment separately. Never share the private folder.
For another listener repeat pack with a new directory. Each pack stores
the random seed, source module hashes, inputs, maps, warnings and SHA-256
of each WAV privately. Different software or numerical rounding can fail
the frozen hashes. Investigate before comparing.

저장소 루트에서 위 환경과 신뢰하는 로컬 소스만 사용한다. 출력한 세션
해시는 따로 보관한다. 개인 폴더는 공유하지 않는다. 다른 청취자는 새
폴더로 pack부터 반복한다. 난수 시드, 모듈 해시, 입력 식별값, 이동 지도,
경고, WAV별 SHA-256은 준비자만 보관한다. 버전·반올림 차이로 고정
해시와 다르면 먼저 원인을 조사한다.

```sh
P=.venv/bin/python
L=research/listening.py
D=.venv/listening-01
mkdir -m 700 "$D" && mkdir "$D/base"
git archive e955d163770bf3f9d3f17b94339b0eb01e4749ee scripts assets/player | tar xf - -C "$D/base"
PYTHONPATH="$D/base/scripts" "$P" "$L" render "$D/old"
PYTHONPATH=scripts "$P" "$L" render "$D/new"
"$P" "$L" pack "$D/old" "$D/new" "$D/run"
"$P" "$L" audit "$D/run"
"$P" -m unittest discover -s research -p listening_test.py
```

[Reserve generator](joins_transfer.py), all 24 mono 48 kHz cases,
one second each, −6.02 dB common gain, PCM16, no per-arm normalization.
Reject integrity or clipping errors. Exclude any pair with a non-PASS,
warning or byte-identical A/B before randomizing. Bass indices 28 and
172 had decay reviews in at least one arm. 22 remained (8 drum, 6 bass,
8 guitar). The synthetic byte comparator verified all 22 triplets in
memory without playback or answer files. Seven automated tests cover
masking, tampering, incomplete answers and scoring. No stereo,
room, physical playback or real-listener validation.

합성 reserve 중 48kHz 모노 24개 전부에 같은 −6.02dB를 적용했다.
1초 PCM16이며 버전별 음량 평준화는 없다. 무결성 오류나 클리핑은
중단한다. 양쪽 PASS가 아니거나 경고 또는 A/B 바이트 일치 시 무작위
배정 전에 제외한다. 베이스 28·172번은 잔향 검토 대상으로 빠져 드럼
8, 베이스 6, 기타 8쌍이 남았다. 모의 바이트 비교로 22세트를 메모리에서
검증했다. 재생·응답 파일 생성 없이 맹검·변조·부분 응답·채점 등 7개
자동 검사를 통과했다. 스테레오·공간·실제 재생과 사람 평가는 미검증이다.

## Listen once / 1회 청취

```sh
"$P" "$L" listen "$D/run/desk"
```

Use fixed headphones, quiet room, low comfortable level, no effects.
Replay A and B equally. R is the unmoved dry reference for timbre only.
Which edit has a more natural attack and tail, with less clicking,
hollowness or swell? Enter 1 for A, 2 for B or 0 for no preference.
Preference locks before X. Replay X and the pair. Identify X as A or B,
guess if uncertain. Take breaks. Stop for discomfort or playback faults.
Incomplete sessions cannot be scored or overwritten. Keep anonymous
answers and the printed receipt private. Do not retry to improve results.

조용한 곳에서 같은 헤드폰으로 효과를 끄고 낮은 음량을 유지한다.
A·B를 같은 횟수로 재생한다. R은 음색 참고용 이동 전 원본이다. 어택과
잔향이 자연스럽고 클릭·꺼짐·부풀음이 적은 쪽을 고른다. 1은 A, 2는 B,
0은 선호 없음이다. 선택을 기록한 뒤 X가 열린다. X와 A·B를 다시 듣고
같은 소리를 1·2 중 고른다. 모르겠으면 추측한다. 쉬어 가고 불편하거나
재생에 이상이 있으면 멈춘다. 미완료 시 채점·덮어쓰기는 불가하다.
익명 응답과 출력된 응답 해시는 비공개로 보관한다. 결과를 보고 재시도하지 않는다.

## Unblind only after completion / 완료 후 공개

```sh
"$P" "$L" score "$D/run" --receipt "$RECEIPT"
```

Set RECEIPT to the independently recorded answer hash. Verify the original
session commitment first with audit. Hashes detect changes relative to
retained records, without authenticating participants. Order is shuffled.
New-arm position and X identity are independent fair choices per pair.
For this one listener and fixed items, test correct X above chance (one-sided)
and preference either way among decisive choices (two-sided exact sign test).
Retain ABX misses in preference. Report ties and both Holm-adjusted p-values
at family α=.05. No interim testing, subgroup selection or pooling across
listeners. A null result cannot establish equivalence.

RECEIPT에 따로 기록한 응답 해시를 넣는다. audit으로 원래 세션 해시와
대조한다. 해시는 보관 기록 대비 변경을 검출하며 본인 인증은 하지 않는다.
순서를 섞고 각 쌍의 새 버전 위치와 X를 독립적으로 반반 배정한다. 한 명과
고정 문항에 한해 ABX 정답률이 우연보다 높은지 단측 검정하고, 선호는
동률만 제외한 양측 정확 부호검정으로 본다. ABX 오답도 선호 분석에 남긴다.
동률 수와 두 Holm 보정 p값을 모두 보고한다(가족 오류율 .05).
중간 검정·사후 하위집단 선택·여러 사람의 단순 합산을 피한다.
유의하지 않아도 동등성을 입증하지 않는다.

## Separate signal check / 별도 신호 검사

On [linked mics](joins_mics.md) a shadow trial revisited REVIEW seams
with ≥6 dB decay loss. It tried existing placements and fade curves on
that seam only, retaining phase/decay guards and the first 12 ms of each
attack. A separate 10/20 ms band screen selected 9/240 and 10/160 changes.
All 19 improved worst 12 ms departure, but all remained REVIEW. The >3 dB
count stayed 80 + 52. Peak gain rose on 15/19 by up to 1.95 dB.
Worst high/low tilt among the ten transfer changes rose 7.27→7.91 dB.
Rejected. These cases are outside the listening packet.

별도 다중 마이크 실험은 잔향 손실 6dB 이상 REVIEW 접합만 기존 위치·곡선
후보로 재검토했다. 위상·잔향 보호와 타격 첫 12ms를 유지했다. 10/20ms
대역 검사로 240개 중 9개, 추가 160개 중 10개가 바뀌었다. 19개 모두
12ms 최대 편차가 줄었지만 여전히 REVIEW였고 3dB 초과는 80+52개 그대로였다.
15개에서 증폭이 최대 1.95dB 커졌고, 추가 10개 중 최악의 고·저역 편차도
7.27→7.91dB로 커져 채택하지 않았다. 청취용 묶음에는 포함되지 않는다.
