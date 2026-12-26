# Bass timing · 베이스 시점 검증

Local source experiment against Preview 12 e955d16. The change in
`core/bass_overlap.py` retains the existing peak list. A smooth,
predictable prior note allows a smaller energy rise. An impulsive edge
retains the stricter level and residual tests. No BPM fitting or label
shift. This applies to the waveform branch of finger bass only.

Preview 12 e955d16과 비교한 소스 실험이다. 기존 피크 목록을 유지한다.
앞 음이 매끄럽고 예측 가능할 때 작은 에너지 상승도 확인하며 급격한
단절에는 엄격한 기준을 유지한다. 박자 맞춤이나 주석 이동 없이 핑거
베이스의 파형 기반 시점 추정에만 적용한다.

## Reproduction · 재현

Use the [IDMT development cache](strings_transfer.md) and optionally
[FiloBass](bass_sources.md) with mido 1.3.3. Omit either flag for absent data.
Set F to the directory with the ZIP suffix named `tail` and two decoded WAVs.
For this follow-up, fetch ZIP bytes 2417684–23162696 inclusive (SHA-256
`6da3d75164fcf9cf26eeaef0f1934b83536fd8daff8910e429af9beed2aeb21c`).
The first two audio_bass_stems members in archive order were read locally,
CRC checked and decoded via `ffmpeg -i NAME.mp3 NAME.wav` at original rate.
This is a separate stem evaluation from the linked metadata survey.
Neither audio nor annotations ship. Verify rights before reuse.

아래 경로는 선택 사항이다. F는 ZIP 끝부분 tail과 원래 샘플레이트의
복호화 WAV 두 개를 둔 폴더다. 최초 메타데이터 조사에 이어 위 범위의
첫 스템 두 개만 CRC 확인 후 평가했다. 원자료를 배포하지 않는다.

```sh
d=$(mktemp -d)
git archive e955d16 scripts assets/player | tar -x -C "$d"
PYTHONPATH="$d/scripts" python research/bass_next.py --idmt "$IDMT_ROOT" --filo "$F" > "$d/old.json"
PYTHONPATH=scripts python research/bass_next.py --idmt "$IDMT_ROOT" --filo "$F" > "$d/new.json"
PYTHONPATH=scripts python research/bass_next.py --compare "$d/old.json" "$d/new.json"
```

Frozen bass source SHA-256
`1f00c3ed1c30cfd161d9751ecb6ac37fb6e82d9d11fd6b7e8a8128a9024b6a31`.
Development used seeds starting at 33701 before 96 fresh seed families
per generator (803711 for the six overlap variants, 930011 for holdout
styles and 916211 for inharmonic plucks). Rates rotate 24/44.1/48 kHz.
Direct synthetic detection and streaming recordings use 100 BPM finger
and chronological one-to-one matches. Treat these seeds as exposed now.

개발 시드 33701부터 탐색 후 코드를 고정하고 생성기별 새 시드 96개로
검증했다. 세 샘플레이트를 순환하고 모든 조건에서 100 BPM 핑거 설정으로
시간순 일대일 대응을 계산했다. 합성은 직접, 녹음은 스트리밍 경로다.
이제 이 시드들은 이미 관찰한 평가 자료다.

| ±5 ms micro F1 | Preview 12 | Candidate / 후보 |
| --- | ---: | ---: |
| Six overlap conditions / 합성 6조건 | .81974 | .84402 |
| Repeat / 반복 | .99306 | .99306 |
| Slide / 슬라이드 | 1 | 1 |
| Slow / 느린 어택 | .95139 | .96759 |
| Inharmonic pluck / 비정수배 부분음 | .59364 | .64782 |
| IDMT 17 takes / 948 starts | .19805 | .19908 |
| FiloBass Fried-Bananas / 1,235 | .42017 | .42017 |
| FiloBass Soon / 1,128 | .52032 | .52032 |

Primary six-condition comparison (5,184 starts) gained 1.85–3.06 percentage
points by paired 95% percentile bootstrap over seed families (4,000 draws).
Precision .8539 → .8792, recall .7882 → .8115. Of 576 takes, 120 gained
and four lost F1 (three releases and one effects case). CPU 2.99 → 3.26 s
in one run. Marker counts were identical for every take. IDMT gained one
match. Both double bass stems were unchanged across 2/5/10/30/50 ms.
Alignment and MP3 timing limit interpretation. No evidence of a reliable
real recording gain or of listener preference.

주요 6조건 5,184타의 시드별 대응 부트스트랩 95% 구간은 +1.85~3.06%p다.
정밀도 .8539→.8792, 재현율 .7882→.8115였다. 576개 중 120개가 개선됐고
4개(단절 3개, 이펙트 1개)가 악화됐다. CPU 시간은 한 차례 측정에서
2.99→3.26초였다. 모든 테이크의 마커 수는 같았다. IDMT는 한 건 늘었고
더블베이스 두 곡은 모든 허용 오차에서 같았다. MIDI 정렬과 MP3 시점의
한계가 있다. 실녹음 개선과 청취 선호는 입증하지 못했다.

## Release rejection study · 잔향 오검출 제거 실험

Run `PYTHONPATH=scripts python research/bass_next_decay.py --idmt "$IDMT_ROOT" --filo "$F"`
and repeat with the archived scripts. The FiloBass flag now requires all
five decoded WAVs. For the three additional stems use ZIP range
66372018–83628666 inclusive, SHA-256
`2ae2655beb09036ccae790e8a76b0cb7f2e3192c4412cda4708a81335ddd17df`.
These three members were CRC checked before decoding. Both flags are optional.

위 명령을 현재와 보관한 버전에서 각각 실행한다. FiloBass 옵션을 쓰면
위 두 곡에 추가 범위에서 CRC를 확인한 세 곡까지 총 다섯 WAV가 필요하다.

With the timing change, 431/474 second-half IDMT labels and 15/496 detections
fell within 1 ms of a lattice fit only to first-half annotations using
[the existing protocol](bass_transfer.md). This is consistent with
quantization but does not establish how the labels were made.
With 948 labels and 1,001 markers, one-to-one matches at ±5/30/50/65 ms
were 194/770/901/918. At ±50 ms that leaves 47 unmatched labels and
100 unmatched markers. All 17 first labels are zero. A censored first
attack or annotation discrepancy can also cause mismatches.

앞 절반의 주석으로만 추정한 격자와 1ms 이내인 뒷부분은 주석 431/474,
검출 15/496건이었다. 격자 규칙성과 주석 생성 방식은 구분해야 한다.
±5/30/50/65ms 일대일 대응 수는 194/770/901/918건이다. ±50ms에서
주석 47개와 검출 100개가 짝을 찾지 못했다. 17곡 첫 주석이 모두 0이므로
첫 어택이 잘렸거나 주석이 다른 경우도 고려해야 한다.

We explored suppressing markers when a fading envelope, weak transient
and low harmonic and periodicity gain agreed. The second variant preserved
local dips and spectral novelty. A missing pitch estimate can also yield
zero harmonic evidence. The table gives ±50 ms micro F1. The last three
stems were first scored after the two vetoes were fixed. Both vetoes used
post-processing of the first channel on this material only.

감쇠 중이고 어택과 배음·주기성 상승이 약한 마커를 제거했다. 두 번째
방법은 직전 레벨 하락과 새 주파수 성분을 보호했다. 음높이 추정 실패도
배음 근거 0을 줄 수 있다. 아래는 첫 채널 후처리의 ±50ms F1이다.
마지막 세 곡은 두 후보를 고정한 뒤 처음 평가했다.

| Case / 조건 | Timing / 시점 개선 | Decay / 감쇠 제거 | Protected / 보호 추가 |
| --- | ---: | ---: | ---: |
| IDMT | .92458 | .93597 | .92791 |
| Alternating loud/soft, 96 takes / 강약 교대 | .78012 | .76491 | .76583 |
| Fried-Bananas | .90627 | .90880 | .90736 |
| Soon | .92403 | .92566 | .92444 |
| Montmartre | .93101 | .93399 | .93209 |
| Namely-You | .84494 | .86175 | .85486 |
| I-ll-Remember-April | .91034 | .90839 | .90930 |

Neither veto was adopted. The variants lost 43 and 34 of 832 matches on
alternating dynamics and 13 and 10 of 1,193 on the final stem. The accepted
timing change alone gave identical counts to Preview 12 on all five stems
(5,863 labels) at all four tolerances. On alternating dynamics, matches
changed from 568 to 572 at ±5 ms and 812 to 811 at ±30 ms.

강약 교대 832건 중 43·34건, 마지막 곡 1,193건 중 13·10건을 잃어
두 제거 방법은 채택하지 않았다. 시점 개선만 적용하면 다섯 곡 5,863개
주석의 네 허용 범위 대응 수가 Preview 12와 모두 같았다. 강약 교대에서는
±5ms 대응이 568→572건, ±30ms는 812→811건이었다.

## Follow-up on recorded bass · 실녹음 후속 비교

**Decision / 결정** · Both changes below remain research-only. The baseline
is the timing refinement above, not the released Preview 12. The follow-up
did not further change the engine. The first experiment lost tight matches
on new stems. The second added edit-eligible markers far from known attacks.
아래 두 후보 모두 연구용으로 남겼다. 위 시점 개선을 기준으로 비교했다.
첫 후보는 새 녹음에서 정밀 대응이 줄었고 두 번째는 정답에서 벗어난
편집 가능 마커가 늘었다. 엔진에 추가 적용하지 않았다.

### Data and protocol · 자료와 방법

- [FreePats Bass Guitar YR](https://freepats.zenvoid.org/ElectricGuitar/clean-electric-bass.html),
  [Andrea Biasior, Yamaha RBX, CC0 1.0](https://github.com/freepats/electric-bass-YR/tree/8dcb7ea9116f417273ef8c030d15e7b3aa654301).
  Keep the 25 FLACs in their original samples/finger and samples/pick
  paths. WAV placement time is known in the reconstructed schedules.
  Sample trimming and editing limit its use as contact ground truth.
  25개 원본 FLAC의 두 하위 경로를 유지한다. 재배치 시점은 알려져 있지만
  원본에 편집이 있어 손가락 접촉의 절대 정답으로 간주할 수 없다.
- The two additional [FiloBass](bass_sources.md) ranges, inclusive,
  use the same suffix and CRC/decode method described above. Keep the
  suffix and WAVs in each evaluation root. The MIDI provides transcription
  landmarks. Alignment and MP3 timing remain limitations. No tracks ship.
  새 두 구간에도 앞에서 설명한 ZIP 끝부분과 CRC 확인·복호화 방식을 쓴다.
  폴더마다 tail과 WAV를 둔다. MIDI 정렬과 MP3 시점 한계가 남는다.
  음원을 배포하지 않는다.

| Flag / 옵션 | ZIP bytes / 범위 | SHA-256 |
| --- | --- | --- |
| --fresh | 89570113–148232235 | `4ce29cf2b94aa039a26533baa67ff9c7d49534e8899bed579bb0e081ec327ae1` |
| --confirm | 247087376–271317887 | `fe8eae0024dd5aa3cce477179f52ed31a9cdb7a0b4b8ba2f3fe0145b4cf33246` |

Run in a separate process per variant with the same PYTHONPATH. One can
omit a data flag when that directory is unavailable. The reports contain
per-take counts of targets, predictions and chronological matches at
±2/5/10/20/50 ms followed by CPU seconds. Scoring uses no latency adjustment. All trials retain 100 BPM finger settings including
the picked control. These are evaluations of DSP with one preset.

조건별로 동일한 PYTHONPATH에서 별도 프로세스를 실행한다. 없는 데이터
경로 옵션은 생략 가능하다. 테이크별 정답·예측 수, ±2/5/10/20/50ms
시간순 일대일 대응 수와 CPU 시간을 남긴다. 시차 보정 없이 피크 대조군을
포함해 100 BPM 핑거 프리셋으로 검사한다.

```sh
export PYTHONPATH=scripts
d=$(mktemp -d)
for v in current contact recover; do
  python research/bass_next_contact.py --variant "$v" --filo "$F" --idmt "$IDMT_ROOT" --yr "$YR" --synthetic > "$d/$v.json"
  python research/bass_next_contact.py --variant "$v" --filo "$F6" --fresh > "$d/$v-6.json"
done
for v in current recover; do
  python research/bass_next_contact.py --variant "$v" --filo "$F4" --confirm > "$d/$v-4.json"
done
python research/bass_next_contact.py --compare "$d/current.json" "$d/contact.json"
for v in current recover consensus; do
  python research/bass_next_eligible.py --variant "$v"
done
```

### Results · 결과

Contact checks for an earlier rise in 12 ms second-difference energy
within 10 ms of accepted spectral centers. It requires doubled energy,
a sustained rise and no dominant impulse. Recovery revisits lower prominence
flux maxima at least 180 ms from existing centers. It requires doubling
of sustained RMS, harmonic and periodicity growth and waveform support.
Consensus also requires spectral and waveform landmarks within 5 ms.
The prototypes were tested in isolated code. The replay harness scopes
temporary function replacements to one single-thread comparison.

접촉 후보는 스펙트럼 중심 10ms 이내에서 앞선 12ms 이차 차분 에너지
상승을 찾는다. 에너지 두 배, 지속성, 단일 임펄스 제외를 요구한다.
복구 후보는 기존 중심에서 180ms 이상 떨어진 낮은 돌출도의 피크를
다시 검사한다. 지속 RMS 두 배, 배음·주기성 개선과 파형 근거를 요구한다.
합의 후보는 두 기준 간 5ms 이내 일치도 요구한다. 재현 도구는 별도
프로세스의 단일 스레드 실험 동안에만 함수를 임시 교체한다.

| Micro F1 / 조건 | ±2 | ±5 | ±10 | ±20 | ±50 |
| --- | ---: | ---: | ---: | ---: | ---: |
| IDMT, all three / 세 방식 | .07183 | .19908 | .39610 | .64649 | .92458 |
| YR, current and recovery / 기준·복구 | .21400 | .37539 | .75792 | .87503 | .88860 |
| YR, contact / 접촉 | .22661 | .38324 | .76172 | .87503 | .88860 |
| FiloBass 5, current | .16934 | .38562 | .62994 | .80541 | .90589 |
| FiloBass 5, contact | .18210 | .40432 | .64898 | .80864 | .90589 |
| FiloBass 5, recovery | .16989 | .38629 | .63120 | .80686 | .90750 |
| FiloBass 6, current | .14413 | .34805 | .58170 | .78688 | .88034 |
| FiloBass 6, contact | .14460 | .34348 | .58217 | .78798 | .88097 |
| FiloBass 6, recovery | .14404 | .34798 | .58149 | .78670 | .88042 |
| FiloBass 4, current | .16073 | .39795 | .64932 | .79954 | .86667 |
| FiloBass 4, recovery | .16097 | .39831 | .64934 | .79959 | .86753 |

Contact gained 110 matches at ±5 ms on five exposed stems and 33 on
4,345 YR targets, but lost 29 on the next six, including regressions on
five of them. Recovery gained 121 at ±5 ms on 9,888 synthetic starts but
added 41 markers on 15 double bass tracks for 13 more matches. The final
four were first examined with the recovery parameters fixed. Those four
had 12 extra markers and four more matches at ±5 ms. CPU for recovery on
the three stem groups was 17.19/19.70/13.08 s vs 14.60/17.80/13.36 s in
single runs. Results have now informed development.

접촉 후보는 기존 다섯 곡의 ±5ms 대응을 110건, YR 정답 4,345개의 대응을
33건 늘렸지만 새 여섯 곡에서는 다섯 곡이 악화돼 총 29건 줄었다.
복구 후보는 합성 9,888타에서 121건을 더 맞췄으나 실제 15곡에서는
41개 마커를 더해 13건을 더 맞췄다. 복구 조건 고정 후 처음 평가한 마지막
네 곡에서는 마커 12개, ±5ms 대응 4건이 늘었다. 세 평가 묶음별 CPU 시간은
단일 측정 기준 14.60/17.80/13.36초에서 17.19/19.70/13.08초로 바뀌었다.
이제 모든 자료를 개발에서 관찰했다.

The eligibility audit uses the production measurement flags before planning.
Count each editable marker farther from **every** injected target than the
specified tolerance. This is a proximity check, separate from one-to-one
F1. Across 192 noisy takes, eligible markers increased from 793 to 826.
Those outside ±5 ms went from 95 to 117 with recovery and 107 with consensus.
Outside ±20 ms counts were 2/3/3, with none outside ±50 ms. On 96 release
takes the ±5 ms counts were 66/71/67. On 96 alternating-dynamics takes,
all three gave 196. No approval, render or transfer of musician audio.

계획 전 실제 측정 단계의 편집 가능 표시를 확인했다. 모든 정답에서
허용 범위보다 먼 마커를 세며 일대일 F1과 따로 본다. 잡음 192개에서
편집 가능 마커는 기준 793→복구 826개였다. 기준·복구·합의 순으로
±5ms 밖은 95/117/107개, ±20ms 밖은 2/3/3개, ±50ms 밖은 모두 0개였다.
감쇠 단절 96개에서 ±5ms 밖은 66/71/67개, 강약 교대 96개에서는 세 방식
모두 196개였다. 승인·렌더링·개인 음원 전송은 없었다.
