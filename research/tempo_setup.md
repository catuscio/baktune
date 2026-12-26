# GuitarSet setup decisions / GuitarSet 템포 설정

2026-12-20 · Local development source. The [setup replay](tempo_setup.py)
calls the real `choose_recordings` and `suggest_setup` tools through
FastMCP. It substitutes a temporary installation marker and folder picker.
It does not open a player or confirm anything. We used all 360
[GuitarSet microphone recordings](real_model_validation.md) in their
[verified order](pulse_next.py). Each temporary copy was named `Guitar.wav`
and widened losslessly from 16 to 24 bits for project eligibility.
We checked decoded samples, rate and unchanged file bytes. The nominal
filename BPM was used only to score answers within 3%. No original audio
or filenames were sent to a provider. These recordings have already been
used in earlier experiments.

로컬 개발 소스의 FastMCP에서 임시 설치 표시와 폴더 선택만 대체했다.
플레이어를 열거나 연주를 승인하지 않았다. GuitarSet 마이크 녹음 360곡을
공식 순서대로 한 곡씩 `Guitar.wav`로 복사했다. 프로젝트 입력 조건에 맞게
16비트를 24비트로 넓혀 샘플 값과 주파수, 분석 전후 파일 바이트가 같은지
검사했다. 채점에만 원래 파일명의 명목 BPM을 사용했다. 허용 오차는 ±3%다.
음원과 파일명을 외부에 보내지 않았으며 이전 실험과 같은 녹음이다.

| Setup / 설정 | Suggested / 자동 | Ambiguous / 복수 | Conflicted / 충돌 | Unknown / 보류 |
|---|---:|---:|---:|---:|
| Built in / 기본 | 2 | 207 | 0 | 151 |
| Optional ensemble / 선택 앙상블 | 2 | 12 | 195 | 151 |

Both automatic BPMs were correct. All 358 other calls in each mode returned
`requires_bpm` without putting an automatic tempo in the player setup.
The [ensemble](beat_ensemble.md) pulse was correct in 278 recordings, including
104 of the 151 cases without DSP candidates. An independent model pulse is
insufficient to pick a tempo. Of the 195 conflicts, 190 involved an octave
relationship to at least one candidate and five were unrelated. There were
no worker fallbacks.

두 모드 모두 자동 입력한 두 곡은 맞았고 나머지 358곡은 BPM을 요청하며
구성에 자동 입력하지 않았다. 앙상블 자체는 278곡에서 맞았다. 기본 후보가
없던 151곡 중 104곡도 여기에 포함된다. 단독 모델 신호로는 BPM을 고르지
않는다. 충돌 중 190곡은 적어도 한 후보와 배속 관계였고 5곡은 그 밖의
불일치였다. 추론 실패로 기본 분석에 복귀한 사례는 없었다.

Of 207 pairs, 205 contained the target. The model was close to exactly one
member in 199 pairs. In this subset, choosing the first candidate for
comparison would give 139 correct. The field `matching_candidate` identified
a correct candidate 171 times (85.93%), with 28 errors. It reports proximity
to the model even if the other candidate is a half-time reading. It never
reorders the candidates, resolves the conflict, or authorizes a save.

두 후보를 제시한 207곡 중 205곡에 정답이 포함됐다. 그중 199곡에서는 한
후보만 모델과 3% 안에서 일치했다. 이 199곡에서는 첫 번째 후보가 139곡,
`matching_candidate`가 171곡(85.93%)에서 맞았다. 나머지 28곡에서는 틀렸다.
다른 쪽이 절반 속도일 때도 일치한 후보를 표시한다. 후보 순서를 바꾸거나
충돌을 해소하거나 자동으로 저장하지 않는다.

## Replay / 재현

Use fresh interpreters and a local folder of already verified add-on
files. Run from the root. Use the official microphone ZIP for all six
arguments or six ordered 60-file subsets. Store the output outside Git.
The script imports and enables the ensemble only in its disposable home.
The DSP run precedes import. The tests used `tempo_estimate.py` SHA-256
prefixes `aec67c81` and `203a6999`, first with the project environment and
then the slim Python runtime. All 720 records agreed on input digest,
candidate counts and accuracy, status, model relationship and support
indices. Only the second build exposes the matching BPM.

프로젝트 환경과 경량 런타임에서 위 두 소스를 실행했다. 720건 모두 입력
해시·후보 수와 적중 여부·상태·모델 관계·일치 인덱스가 같았다. 두 번째
빌드에서만 일치 BPM 필드를 제공한다. 공식 ZIP 하나를 여섯 번 지정하거나
검증된 60곡 묶음 여섯 개를 순서대로 쓴다. 로컬에 준비한 팩을 사용한다.
매번 일회용 홈에서 기본 분석을 먼저 실행한 뒤 앙상블만 켠다.

```sh
PYTHONPATH=scripts python research/tempo_setup.py --packs "$PACKS" \
  "$MIC" "$MIC" "$MIC" "$MIC" "$MIC" "$MIC" > "$OUT/paired.jsonl"
python research/tempo_setup.py --report "$OUT/paired.jsonl"
```
