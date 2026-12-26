# Periodic bass attacks · 주기성을 이용한 베이스 어택

Follow-up to [the release experiments](bass_release.md). Same source hashes,
finger settings, mono or stereo files and pre-planner scoring. Both sets of
new performances were already counted for the earlier experiment. This
pass is exploratory. There is no unseen split here.

[릴리스 실험](bass_release.md)의 소스 해시, 핑거 설정, 모노·스테레오 파일과
계획 전 채점 방식을 유지했다. 앞 실험에서 이미 새 두 묶음을 평가했으므로
이번 실험은 미노출 검증이 아닌 탐색이다.

## Method · 방법

The body detector operates independently of spectral peaks. Average blocks
to about 2 kHz, then test integer cycle delays spanning roughly 36–250 Hz
every 2 ms. Score a 40 ms segment against a delayed copy using twice the
inner product divided by summed energies. Select the strongest delay over
the post-attack segment starting 15 ms later and check that same period
in the preceding sound. Require correlation of at least .8, a rise of at
least .5, fourfold energy growth and at least 10% of local peak RMS.
Keep local novelty peaks at least 120 ms apart. Find the first sustained
5 ms energy rise and verify that a following cycle predicts the new body.
The simple block average is an approximate low-pass. The search skips
100 ms margins at recording ends. The streaming engine overlaps chunks.

독립 검출기는 스펙트럼 피크 없이 블록 평균으로 약 2kHz로 낮춘 파형에서
2ms마다 약 36~250Hz에 해당하는 정수 주기를 검사한다. 40ms 구간과
지연 복사본 내적의 두 배를 두 에너지 합으로 나눈다. 15ms 뒤부터의
구간에서 최적 주기를 찾고 이전 구간의 같은 주기와 비교한다. 상관 .8 이상,
상승 .5 이상, 에너지 4배 이상, 국소 최대 RMS의 10% 이상을 요구한다.
변화량 피크 사이에 120ms 이상 간격을 두고 5ms 에너지 상승이 지속되는
첫 위치와 다음 주기의 일치도를 검사한다. 블록 평균은 근사 저역 통과
필터이며 녹음 양 끝 100ms는 탐색에서 빠진다. 스트리밍 블록은 겹친다.

- **body** uses only that signal. 주기 검출만 사용한다.
- **blend** averages a current landmark with a unique body landmark
  within 12 ms. 기존 위치와 12ms 이내 단일 주기 위치를 평균한다.
- **extra** adds body landmarks farther than 150 ms from any current one.
  기존 위치와 150ms 넘게 떨어진 주기 마커만 추가한다.
- **edge** also requires the shared attack check and local prediction
  backtracking within 30 ms of the body estimate. Screened on the first five
  stems, IDMT and synthetic cases. 추가 위치에 공통 어택 검증과 역추적을
  적용하고 30ms 이내일 때만 남긴다. 기존 첫 5곡과 IDMT, 합성으로 선별했다.

## Replay · 재현

Set the [local directories](bass_release.md) as below. Each process
temporarily patches two Python references. There is no change to the
installed detector. The report uses the same row layout and comparator
as the release experiments. To pool the 34 stems, sum first, fresh,
confirm, holdout and retest before computing ratios.

[로컬 입력](bass_release.md) 경로를 설정한다. 각 프로세스 안에서만 함수 참조
두 곳을 임시 교체한다. 설치된 검출기는 변경하지 않는다. 릴리스 실험의
행 형식과 비교 도구를 쓴다. 34곡 합산은 first, fresh, confirm, holdout,
retest의 수를 먼저 더하고 비율을 구한다.

```sh
export PYTHONPATH=scripts
d=$(mktemp -d)
for v in body blend extra; do
  python research/bass_period.py --variant "$v" --idmt "$IDMT_ROOT" --first "$F" \
    --fresh "$F6" --confirm "$F4" --holdout "$F8" --retest "$F11" > "$d/$v"
  python research/bass_period.py --variant "$v" --synthetic --yr "$YR" > "$d/$v-controls"
done
python research/bass_period.py --variant edge --idmt "$IDMT_ROOT" --first "$F" --synthetic > "$d/edge"
```

## Results · 결과

All vectors follow ±5/10/30/50 ms. Micro F1 uses every marker. Editable
matches and unmatched counts use fresh one-to-one assignments. CPU is one
local run including selection and scoring with other jobs running.
모든 벡터는 ±5/10/30/50ms 순서다. 전체 마커로 합산 F1을 구하고 편집
가능 마커는 일대일 재대응했다. CPU는 다른 작업을 병행하면서 선택과
채점을 포함해 한 번 측정했다.

| Data / 자료 | Markers | F1 % | Editable matches / 편집 대응 | Editable unmatched / 편집 미대응 | CPU s |
| --- | ---: | --- | --- | --- | ---: |
| IDMT current | 1001 | 19.908/39.610/79.015/92.458 | 107/209/410/471 | 386/284/83/22 | .78 |
| IDMT body | 544 | 16.354/28.418/60.724/70.912 | 65/122/249/282 | 226/169/42/9 | .31 |
| IDMT blend | 1001 | 19.497/38.892/78.707/92.150 | 108/218/424/485 | 402/292/86/25 | 1.11 |
| IDMT extra | 1002 | 19.897/39.590/79.077/92.513 | 107/209/410/471 | 386/284/83/22 | 1.11 |
| Filo 34 current | 39445 | 39.483/64.285/86.030/89.131 | 6901/11210/14909/15453 | 10787/6478/2779/2235 | 112.09 |
| Filo 34 body | 22036 | 24.227/43.156/68.056/71.808 | 3680/6526/10087/10646 | 7295/4449/888/329 | 13.80 |
| Filo 34 blend | 39445 | 38.105/62.687/85.803/89.100 | 6987/11364/15381/15966 | 11248/6871/2854/2269 | 125.98 |
| Filo 34 extra | 39605 | 39.421/64.192/86.078/89.281 | 6901/11211/14921/15482 | 10824/6514/2804/2243 | 126.16 |

**Keep the existing path.** At ±50 ms body matched 529/544 on IDMT and
21,263/22,036 on FiloBass. That high precision comes with low recall
against 948 and 37,186 labels. Blending lost 528 FiloBass matches at
±5 ms. Adding 160 markers recovered 129 matches at ±50 ms but only eight
at ±5 ms. Of 37 net additional eligible markers there was no net gain in
±5 ms matches. The edge refinement gained one IDMT match at every tolerance
and 7/14/24/31 matches from 36 extra markers in the first five stems.
It still added ten eligible markers without a single additional ±10 ms
match in the synthetic noise-plus-effects control. The [reference
comparison](bass_reference.md) also shows substantial disagreement at tight
tolerances. A reliable contact-time ceiling cannot be inferred.

**기존 경로를 유지한다.** 주기 단독으로 ±50ms에서 IDMT 529/544,
FiloBass 21,263/22,036을 맞혔다. 정밀도는 높아도 각각 정답 948개,
37,186개 대비 재현율이 낮다. 혼합은 ±5ms FiloBass 정답 528개를 잃었다.
160개를 추가하면 ±50ms 정답은 129개 늘고 ±5ms는 8개 늘었다. 편집
가능 후보는 37개 늘었지만 ±5ms 편집 정답 수는 같았다. 에지 역추적은
IDMT에서 모든 기준 1개씩, 첫 다섯 곡에서는 추가 검출 36개에 대해
7/14/24/31개씩 대응이 늘었다. 그러나 합성 잡음과 효과 조건에서 편집
후보가 10개 늘고 ±10ms 정답은 늘지 않았다. [비교기 실험](bass_reference.md)도
좁은 허용 범위에서 상당한 불일치를 보였다. 접촉 시점의 검출 성능 한계를
확정할 수 없다.
