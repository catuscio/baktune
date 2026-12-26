# Sparse pulse and accent probes / 희소 박동과 강세 실험

For the later subdivision and singleton audit see [tempo choices](pulse_divisions.md).
이후 세부박·단일 추천 검증은 [템포 선택과 보류](pulse_divisions.md)를 참고한다.

2026-12-20 · Preview 12 source `e955d16` versus local DSP changes.
No neural weights, personal recordings, or project writes.
공개 자료와 합성 리듬으로 소스 단계의 변경을 평가했다. 모델 가중치와 개인 녹음은 사용하지 않았다.

Use the same research scripts with each scripts tree. See
[GuitarSet 1.1.0](real_model_validation.md), [Groove MIDI](groove_transfer.md)
and the [IDMT cache layout](strings_transfer.md) for data, credits and dependencies.
각 버전의 scripts 디렉터리를 지정해 같은 평가 코드를 실행한다. 출처와 의존성은 위 문서를 참고한다.

```sh
export PYTHONPATH="$snapshot/scripts"
python research/label_tempo.py "$annotations"
python research/pulse_next.py --guitarset "$mono_mic_zip" --validation "$mono_mic_zip" --test "$mono_mic_zip" --confirm "$mono_mic_zip" --gmd "$midi_zip" --idmt "$idmt"
python research/pulse_next_stress.py
python research/pulse_next_stress.py --seed 72581
# Candidate only / 변경 버전에서만
python research/pulse_next_cost.py "$mono_mic_zip" "$mono_mic_zip" "$mono_mic_zip" "$mono_mic_zip"
```

An accepted set contains the target BPM within ±3% on at least one branch.
Pairs remain unresolved. The fallback requires prominent peaks in the same
metrical family across windows, octave support and no strong unrelated rival.
The first threshold of 0.15 admitted three random cases, so development
raised the minimum to 0.22 for one window and 0.17 across multiple windows.
The new accent path requires aligned eighths with separated dynamics and an
observed repeating accent. It only returns a listening cue.

후보 중 하나가 목표 BPM의 ±3% 안에 들면 적중으로 집계했다. 두 후보는 미결 상태다.
모든 구간의 주요 주기가 같거나 배속 관계이고 관련 없는 경쟁 주기가 약할 때만 두 후보를 추가한다.
초기 하한 0.15에서 무작위 입력 3건이 통과해 단일 구간은 0.22, 여러 구간은 0.17로 높였다.
8분음표 강약이 분명할 때 반복 강세를 청취용으로만 제안한다.

| Input / 입력 | n | Single hits/offered / 단일 | Pair hits/offered / 두 후보 | Unknown / 보류 |
| --- | ---: | ---: | ---: | ---: |
| GuitarSet note times / 주석 | 360 | 26/27 → 26/27 | 73/74 → 81/83 | 259 → 250 |
| Groove kick/snare MIDI | 40 | 6/6 → 6/6 | 26/26 → 28/28 | 8 → 6 |
| GuitarSet solo WAV | 31 | 0/0 → 0/0 | 1/1 → 15/15 | 30 → 16 |
| GuitarSet comp WAV | 29 | 0/0 → 0/0 | 0/0 → 18/18 | 29 → 11 |
| GuitarSet solo WAV 61–120 | 28 | 0/0 → 0/0 | 2/2 → 17/17 | 26 → 11 |
| GuitarSet comp WAV 61–120 | 32 | 0/0 → 0/0 | 2/2 → 17/17 | 30 → 15 |
| GuitarSet solo WAV 121–180 | 31 | 1/1 → 1/1 | 4/4 → 16/16 | 26 → 14 |
| GuitarSet comp WAV 121–180 | 29 | 0/0 → 0/0 | 0/0 → 16/17 | 29 → 12 |
| GuitarSet solo WAV 181–240 | 30 | 1/1 → 1/1 | 0/0 → 15/15 | 29 → 14 |
| GuitarSet comp WAV 181–240 | 30 | 0/0 → 0/0 | 1/1 → 18/18 | 29 → 12 |
| IDMT rock WAV | 8 | 0/0 → 0/0 | 0/0 → 8/8 | 8 → 0 |

Across 240 GuitarSet WAVs, 12/240 → 134/240 included a correct choice.
One new pair missed the 84 BPM target by choosing 125.7 and 62.85.
This 3:2 alias came from the sparse path. No new singleton was introduced. For GuitarSet note times, overall candidate precision moved from 99/101 to
107/110. Single suggestions remain unchanged, including one miss.
Groove uses 2–18 seconds of each eval_session performance with velocities.
The IDMT and GuitarSet audio probes run guitar onset detection in up to three
centered 16-second windows. GuitarSet uses members 1–180 for development and 181–240 for a fresh audio check
in official mono mic ZIP order, CRC checked. Labels for audio use nominal BPM in filenames.
The audio and note evaluations overlap. Source selection and past work on
these collections prevent a generalization claim.

GuitarSet 녹음 240곡에서 정답을 포함한 후보 제안은 12건에서 134건으로 늘었다.
희소 방식은 84 BPM을 125.7과 62.85로 오인한 3대2 오류가 한 건 있었다. 단일 추천 수는 그대로였다. GuitarSet 주석의 전체 후보 적중률은 99/101에서 107/110으로 소폭 하락했다.
단일 추천은 오답 1건을 포함해 동일했다. Groove는 평가 연주 2~18초의 강도를 사용했다.
실제 기타는 16초 이내 구간 최대 3개를 검출했다. GuitarSet은 공식 마이크 ZIP 순서상
1~180번은 개발에, 181~240번은 추가 확인에 사용했고 CRC를 검사했다. 파일명 BPM과 비교했다. 음원과 주석이 중복되고
이전 개발에도 쓰인 자료이므로 새 연주에 대한 일반화 근거는 제한적이다.

Both versions abstained on 3,000 development and 9,000 additional random
schedules, 100 equal-weight random schedules, 100 ramps and 100 switching
tempos. With known pulse, synthetic 3/4 and 4/4 eighth-note tests recovered
the first accented beat within 10 ms and the correct period in 0/24 → 24/24
cases. A strong syncopation can still fool this cue. No real downbeat accuracy
or state-of-the-art ranking is established.

두 버전 모두 개발용 3천 개와 추가 9천 개 무작위 입력, 동일 강도 무작위 입력 100개,
점진적 템포 변화 100개, 급격한 변화 100개에서 보류했다. BPM이 주어진 합성 3박·4박
8분음표에서 첫 강세 오차 10ms 이내와 주기 일치가 0/24에서 24/24로 늘었다.
강한 당김음은 여전히 위험하다. 실제 첫 박 정확도나 경쟁 성능 순위는 검증하지 않았다.


## String fallback and competing pulses / 현악기 대안과 중첩 박동

For a single guitar, rhythm or bass track at up to 96 kHz, a missing pulse
can trigger another read of the same passages (at most 48 seconds total).
The fallback looks for prominent changes in log-compressed spectra, checks
phase concentration and competing pulses, and only returns pairs. Before
this extra pass the new sparse method offered correct pairs for 7/60
GuitarSet development recordings and 3/8 IDMT recordings. Bass accuracy
on real recordings is untested here.

96kHz 이하 기타·리듬·베이스 단일 트랙에서 후보가 없을 때 같은 구간을 총 48초 이내로
다시 읽을 수 있다. 로그 스펙트럼의 변화와 위상 집중도, 경쟁 박동을 검사한 뒤 두 후보만
제시한다. 추가 분석 전 희소 방식은 GuitarSet 개발 녹음 7/60과 IDMT 3/8에서 맞는
후보를 포함했다. 실제 베이스 템포 정확도는 이번 시험에서 측정하지 않았다.

The WAV stress probe uses 60 cases per family per seed. At seed 9726 both
versions withheld suggestions on tones, noise, five-note phrases, random
attacks and accelerating phrases. All 60 regular pulses produced candidates.
Two independent clocks in one passage caused 60 single suggestions before
the off-pulse test and one after. The extra seed 72581 had zero candidate
suggestions for mixed clocks with the veto. This checks the full estimator.
Use `--direct` on the candidate tree to test only the spectral fallback.

WAV 스트레스 시험에서 시드마다 유형별 60건을 생성했다. 시드 9726에서 두 버전 모두
일정한 음, 잡음, 다섯 음, 무작위 타격, 가속 구간에서 보류했고 고른 박동 60건 모두 후보를
제시했다. 서로 다른 박동을 겹치면 단일 추천이 60건에서 1건으로 줄었다. 추가 시드
72581에서는 변경 후 중첩 박동에 모두 보류했다. 전체 추정기를 검사했으며 변경 버전에서
`--direct`로 스펙트럼 분석만 별도 검사할 수 있다.


## Three-band check / 세 대역 확인

In an earlier experiment before the final comb, the first fallback reached 45/120 correct sets on the initial sample and
4/8 on IDMT. The second uses the same spectral frames and clips each
band's rises independently. A weaker autocorrelation peak can qualify when
all bands support a shared Fourier peak in every usable window. Strong
rivals, conflicting clocks and missing octave support still veto that route.
After fixing the algorithm, we checked the next 60 recordings. The first
fallback produced 18 correct sets and one miss. The second produced 27
correct sets and the same miss. These are new recordings for this experiment
but share players and repertoire with development. No new audio pass is
needed for this check.

최종 빗살 필터 적용 전 실험에서 첫 대안은 초기 120곡에서 45곡과 IDMT 8곡 중 4곡에 정답을 포함했다. 두 번째는
같은 스펙트럼에서 세 대역의 상승량을 각각 제한한다. 모든 유효 구간에서 세 대역이 같은
주기를 뒷받침해야 약한 자기상관 후보를 허용한다. 경쟁 주기, 중첩 박동, 배속 근거 부족은
계속 보류한다. 알고리즘을 고정하고 다음 60곡에서 첫 대안은 18건 적중과 1건 오답,
두 번째는 27건 적중과 같은 오답 1건을 기록했다. 새로 검사한 녹음도 개발 자료와 연주자와
곡이 겹친다. 이 확인에는 추가 오디오 읽기가 필요 없다.


## Harmonic comb / 고조파 결합

The final fallback combines onset recurrence with the first four harmonics of
the three-band modulation spectrum. It checks phase concentration in both
halves and across the whole event train. A third harmonic alone cannot
select a tempo. It reuses the existing windows and supplies only a pair.
Candidate SHA-256 for scripts/core/pulse.py before checking the next 60 WAVs
was `09d7c2b9c84ff77a39c56fa11997a2be5fce9b21d1f0fa30ddb8fd9aab9948e1`.

마지막 단계는 어택 반복성과 세 대역의 변조 스펙트럼에서 얻은 네 개의 고조파를 결합한다.
전체와 전후 절반의 위상 집중도를 확인한다. 세 번째 고조파만으로 템포를 고르지 않으며
기존 구간을 재사용해 두 후보만 반환한다. 추가 60곡을 확인하기 전의 코드 해시는 위와 같다.

On normal whole-file inputs this added 9 correct sets on the first 180 (91
to 100) and four on the next 60 (30 to 34), with no new wrong answers.
IDMT rock rose from 5/8 to 8/8. On separately cropped central clips the
first 180 gained 12 correct and one incorrect proposal, a 3:2 error.
See the [independent DSP comparison](tempo_reference.md). The 60 new WAVs
still share players and material with development.

원본 파일에서 처음 180곡은 91건에서 100건, 추가 60곡은 30건에서 34건으로
늘었고 새 오답은 없었다. IDMT는 5/8에서 8/8로 늘었다. 처음 180곡의 중앙을 따로
잘라 입력하면 적중 12건과 3대2 오답 1건이 추가됐다. 추가 60곡에도 앞선 자료와
같은 연주자와 곡이 있다.

Run `pulse_next_stress.py --direct --seed N` for 9726, 72581, 108103,
311931 and 58335. The direct flux fallback abstained on all 1,800 adverse
synthetic cases (60 per seed for tones, noise, five-note phrases, random
attacks, ramps and overlapping pulses). This does not cover errors in the
earlier single-tempo path. The preliminary comb admitted random and ramp
cases before adding the phase checks. Two instrumented runs on 240 files
called the comb 118 times each. Incremental median 1.22–1.23 ms, p95
1.62–1.80 ms per call, 0.58–0.60 ms per file amortized. These are local
wall-clock function timings during concurrent work.

위 시드 다섯 개로 검사한 스펙트럼 대안은 불리한 합성 입력 1,800건에서 모두 보류했다.
앞 단계 단일 추천의 오류는 이 수치에 포함되지 않는다. 초기 결합 실험은 무작위 입력과
가속 리듬에서도 후보가 나와 위상 검사를 추가했다. 240곡을 두 번 실행할 때마다
118번 호출됐다. 추가 시간은 호출당 중앙값 1.22~1.23ms, 95백분위 1.62~1.80ms,
전체 파일당 평균 0.58~0.60ms였다. 다른 작업과 함께 실행하며 함수 내부 시간을 쟀다.
