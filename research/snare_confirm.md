# Two-kit confirmation · 스네어 두 세트 추가 검증

Use separate recordings and schedules from [Virtuosity](real_snare_next.md).
Freeze the candidate before inspecting any detector outputs. This is a
source experiment with constructed schedules and acoustic recordings.
There are no naturally performed sequence annotations or listener votes.

Virtuosity와 다른 녹음과 패턴을 사용한다. 검출 결과를 열기 전에 후보를
고정한다. 실제 타격음을 새로 배치한 소스 실험이며 자연 연주 전체의
주석이나 청취 선호 자료는 없다.

## Credits and files · 출처와 파일

Both pinned SFZ ports credit kinwie for the FLAC conversions and specify
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) in their READMEs.
Use the original samples locally. Timing, combinations, level and release
are modified only for measurement. No audio is distributed with the test.

두 SFZ 버전의 README에서 CC BY 4.0과 kinwie의 FLAC 변환을 확인했다.
원본을 로컬에서만 사용하고 평가 시 배치·조합·레벨·감쇠를 변경한다.
평가 도구에 음원을 포함하지 않는다.

- [DRSKit v1.0](https://github.com/sfzinstruments/DrumGizmo.DRSKit/tree/b01448990a31f722542f1812e56159a97a6a2a82),
  DrumGizmo, Lars Muldjord and Bent Bisballe Nyeng with Jes Eiler of
  DRSDrums. 49 head and 10 rim strokes, 118 files.
- [MuldjordKit v1.0](https://github.com/sfzinstruments/DrumGizmo.MuldjordKit/tree/fc165714974aa843125ce88597f341b31376e1d5),
  Lars Muldjord, Tama Superstar, recorded in 2010. 56 head strokes, 112 files.

Select the FLAC files at each fixed revision with these full path regular
expressions. Save by basename under a local directory S for DRSKit and
S/mul for MuldjordKit. Original blob IDs were checked on acquisition.
The harness checks per-kit SHA-256 of sorted basename, NUL and file bytes.

고정 버전별로 아래 정규식에 경로가 일치하는 파일을 고른다. DRSKit은
S, MuldjordKit은 S/mul에 원래 파일명으로 모은다. 수집 시 블롭 ID를
확인했다. 실행할 때 정렬한 파일명·널 문자·원본 바이트의 해시를 확인한다.

```text
DrumGizmo/DRSKit/Samples/(Snare|Snare_rim)/\d+-\1-Snare_(top|bottom)\.flac
DrumGizmo/MuldjordKit/Samples/(Snare)/\d+-\1-Snare_(top|bottom)\.flac
```

## Protocol · 평가 방법

Use Python 3.12 and the project dependencies with soundfile 0.14.0.
`--inputs-only` builds and checks all PCM and labels without detection.

Python 3.12와 프로젝트 의존성, soundfile 0.14.0을 사용한다.
`--inputs-only`는 검출 없이 모든 파형과 주석을 생성하고 확인한다.

```sh
d=$(mktemp -d)
git archive e955d16 scripts assets/player | tar -x -C "$d"
PYTHONPATH=scripts python research/snare_confirm.py "$S" --inputs-only
PYTHONPATH="$d/scripts" python research/snare_confirm.py "$S" > "$d/base.json"
PYTHONPATH=scripts python research/snare_confirm.py "$S" > "$d/candidate.json"
```

Run top and bottom microphones separately, preserving the source level
ratios within each phrase. The reference sample is the first absolute
10% peak crossing in each isolated microphone waveform. Keep the native
44.1 kHz rate and scale each completed clip once to a 16-bit peak of
28000. Native samples may be trimmed. A ±2 ms result depends on this
acoustic landmark. No timing shift is fitted.

상·하단 마이크를 독립 평가하며 프레이즈 안에서 녹음의 원래 레벨
비율을 유지한다. 각 마이크의 개별 파형에서 절댓값이 피크의 10%에 처음
도달한 지점을 기준으로 삼는다. 44.1kHz를 유지하고 조합한 클립마다
16비트 피크 28000으로 한 번 조정한다. 원본 앞부분이 잘려 있을 수 있어
±2ms 결과는 기준점에 민감하다. 별도 시간차 보정은 없다.

- **Ring and gate / 잔향과 절단** · Every head and rim sample alone,
  once at full length and once cut at 110 ms with a 2 ms linear fade.
  모든 타격을 전체 길이와 110ms에서 마지막 2ms를 페이드한 조건으로 검사한다.
- **Phrases / 프레이즈** · Rank head strikes by top-mic peak. Draw soft
  notes from the bottom fifth, accents from the top quarter and medium
  hits from the remainder. Seed 593410 per kit. Forty tempos from 81 to
  159 BPM in steps of two, ±3 ms timing jitter. Each tempo has a backbeat
  with ghosts, doubles, a rapid eight-hit roll and a seven-note crescendo.
  상단 마이크 피크 기준 하위 1/5은 약음, 상위 1/4은 강세, 나머지는
  중간 세기로 구성한다. 키트별 시드 593410, 81~159 BPM 2단위 40가지에
  ±3ms 변동을 준다. 고스트 포함 백비트·더블·8타 롤·7타 크레셴도를 검사한다.

Expected input SHA-256 over rendered PCM and labels is
`d9936fa91e78368997b36038b33a90becb8789ece0ce4b73fc8ea79e5e6c406b`.
1,100 clips, 4,780 targets, of which 1,440 are soft phrase notes.
Primary metric is chronological one-to-one micro F1 at ±5 ms. Check
±2/10 ms, soft matches and extra markers more than 10 ms after the
last target separately. Singles do not count toward soft recovery.
Shared schedules, microphone pairs and reused samples are dependent.

입력은 1,100개 클립, 정답 4,780타이며 이 중 프레이즈 약음은 1,440타다.
주 지표는 ±5ms 시간순 일대일 micro F1이다. ±2/10ms, 약음 검출 수,
마지막 정답보다 10ms 넘게 늦은 추가 마커를 함께 비교한다. 단타는
약음 회수율에서 제외한다. 패턴·마이크 쌍·반복 사용한 녹음은 서로 독립적이지 않다.
