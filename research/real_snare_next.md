# Acoustic snare transfer · 실제 스네어 샘플 전이 시험

## Provenance · 출처

[Versilian Studios and Karoryfer, Virtuosity Drums](https://versilian-studios.com/virtuosity-drums/),
performed by Austin McMahon at Virtuosity Musical Instruments in Boston.
Upstream [README](https://github.com/sfzinstruments/virtuosity_drums/blob/9f04cf9a734527edfbb0a4eee1f674e45bbf71bc/README.md)
and [CC0 1.0 Universal dedication](https://github.com/sfzinstruments/virtuosity_drums/blob/9f04cf9a734527edfbb0a4eee1f674e45bbf71bc/LICENSE)
verified at revision `9f04cf9a734527edfbb0a4eee1f674e45bbf71bc`.
These are individual recorded strokes. Timings, combinations and gain
ratios are constructed here. No samples, stems or songs are redistributed.

보스턴 Virtuosity Musical Instruments에서 Austin McMahon이 연주한
Virtuosity Drums의 개별 녹음이다. 위 고정 버전에서 제작사 설명과
CC0 1.0 원문을 확인했다. 타격 간격·조합·레벨은 평가용으로 구성했다.
자연 연주 전체에 대한 수동 주석이 아니며 원자료는 배포하지 않는다.

## Reproduction · 재현

Obtain the recursive Git tree for the revision above. Select the following
full paths with a Python regular expression and save the corresponding
raw blobs in a flat local directory S using their original basenames.

위 버전의 재귀 Git 파일 목록에서 아래 정규식에 전체 경로가 일치하는
파일만 골라 S 디렉터리에 원래 파일명으로 모은다.

```text
Samples/(snaremic|room)/\w+/\1_(snare_center|snare_offcenter|snare_rimshot|snare_muted|kick_snon|hh_closed|htom_center)_vl\d+(_rr\d+)?\.flac
```

The local audit checked each Git blob ID. The harness checks a second
SHA-256 of the 296 sorted filename + NUL + original file byte sequences.
The CC0 collection includes 36 center, 36 off-center, 12 rimshot and 16
muted snare strikes, plus 16 each of kick, closed hat and high tom captured
on the snare microphone, all with corresponding stereo room recordings.
Use the project's Python environment with soundfile 0.14.0 for FLAC.

각 Git 블롭 ID를 확인했다. 평가 도구는 정렬한 파일명·널 문자·파일
바이트를 이어 SHA-256도 확인한다. 센터 36개, 오프센터 36개, 림샷 12개,
뮤트 16개와 킥·닫힌 하이햇·하이탐 각 16개의 스네어 마이크 유입음에
스테레오 룸 녹음을 짝지었다. FLAC은 soundfile 0.14.0으로 읽었다.

```sh
d=$(mktemp -d)
git archive e955d16 scripts assets/player | tar -x -C "$d"
PYTHONPATH="$d/scripts" python research/real_snare_next.py "$S" > "$d/base.json"
PYTHONPATH=scripts python research/real_snare_next.py "$S" > "$d/candidate.json"
```

## Protocol · 방법

Freeze the candidate before comparing to this set. With seed 603947, use
the first direct-channel absolute excursion at 10% of each sample's peak
as its alignment point. Vary first placement over a 2 ms hop. Preserve
the full recorded tail and room delay. Normalize each pair by the direct
peak. Mix once with direct only, once with 0.5 times the mean of the two
room channels added. Scale the final waveform to peak 28000 in 48 kHz
mono 16-bit PCM. Run normal `analyze.events` independently on each
temporary WAV. Primary metric is chronological one-to-one micro F1 at
±5 ms. No alignment fitting. Quiet means gain ≤0.30. Late FP counts
unmatched markers over 10 ms beyond the last source including spill.
Spill FP counts unmatched markers near an injected non-snare attack.
Subgroups reuse samples, so avoid independent-trial confidence claims.

비교 전 후보를 고정한다. 시드 603947로 직접음 절댓값이 피크의 10%에
처음 도달한 지점을 정렬하고 첫 타격 위치를 2ms 홉 안에서 변화시켰다.
직접음 피크로 짝을 정규화하고 잔향과 룸 지연을 보존했다. 직접음과
룸 평균을 0.5배 더한 조건을 각각 48kHz 모노 16비트 피크 28000으로
렌더링해 임시 WAV별로 검사했다. 주 지표는 시차 보정 없는 ±5ms 시간순
일대일 micro F1이다. 약한 음은 게인 0.30 이하, 지연 오검출은 유입음을
포함한 마지막 소스 시작보다 10ms 넘게 늦은 추가 마커다. 유입음 근처
추가 마커도 별도 집계한다. 조건들이 같은 녹음을 재사용한다.

| Case / 조건 | Clips per mix / 조건별 수 | Schedule / 타격 순서 |
| --- | ---: | --- |
| Single / 단타 | 100 | One full tail |
| Close / 근접 | 100 | 1 → .70 after 14/20/26/32/38 ms |
| Grace / 앞꾸밈 | 100 | .20 → 1 after 18/24/30/36 ms |
| Quiet / 약한 후속타 | 100 | 1 → .10/.18/.30 after 26/42/58/74/90 ms |
| Spill / 유입 | 48 | 1 → non-snare .06/.16/.28 after 36/60/84/108 ms |
| Spill + quiet / 유입과 약한 타격 | 48 | Same plus .20 snare at 147 ms |

## Preview 12 source baseline · 기준값

Two e955d16 runs gave the same scores and concatenated PCM SHA-256
`8e1b95d5dd9944b9b517a36fd674eff2e3666f0429904d1d25ef7ca7fc922a6b`.
두 차례 실행에서 점수와 PCM 해시가 일치했다.

| Mix / 조건 | F1 ±2 ms | F1 ±5 ms | F1 ±10 ms | Quiet matches / 약음 ±5 | FP ±5 | Late FP / 지연 ±5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct / 근접 | .5905 | .7002 | .7002 | 164/248 | 448 | 421 |
| Room blend / 룸 혼합 | .6476 | .7803 | .7839 | 126/248 | 158 | 136 |
| All / 전체 | .6164 | .7364 | .7381 | 290/496 | 606 | 557 |

At ±5 ms, 1,337 matches out of 1,688 targets and 1,943 predictions.
All 200 single strikes matched, with 54 late extras. Of 200 quiet
followers without spill, 36 matched. All 200 quiet leading grace notes
matched. 28 extra markers were within 5 ms of spill. These are marker
counts before any multichannel fusion, editing or approval. An extra
marker may represent a genuine noise in the recorded sample.

±5ms에서 정답 1,688건, 예측 1,943건 중 1,337건이 대응했다. 단타 200개를
모두 찾았고 늦은 추가 마커가 54개였다. 유입 없는 약한 후속타는
36/200개, 약한 앞꾸밈음은 200/200개를 찾았다. 유입음 5ms 이내 추가
마커는 28개였다. 다중 마이크 통합·편집·승인 전 수치다. 개별 녹음에
실제로 들어 있는 다른 소리가 추가 마커의 원인일 수도 있다.
