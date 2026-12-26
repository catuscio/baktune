# Bass releases and short notes · 베이스 릴리스와 짧은 음

Source experiment on [the previous timing change](bass_next.md).
SHA-256 prefixes are bass_overlap 1f00c3ed, core/events 42d9f237 and
performance_analysis 608744a2. Use the same offline finger path, 100 BPM
and no reference or fitted time shift. No models or listening edits.

[기존 시점 개선](bass_next.md)에 이어 위 소스에서 로컬 핑거 검출을 시험했다.
100 BPM, 기준 악기와 시차 보정 없이 실행했다. 모델이나 청취 편집은 없다.

## Evidence and inputs · 근거와 입력

Use [the bass controls](bass_next.md) and [reference protocol](bass_reference.md).
The 17 IDMT electric takes have highly regular annotations. The 15 development
stems and two new groups below are separated jazz double bass from
[Riley & Dixon, FiloBass](https://zenodo.org/records/10069709). The new
performances had not been scored here before the release candidates were
defined. They share the collection and annotation process. Only the final
11 remained unseen through the additional tests of slope and timbre.
Keep audio and MIDI local. No material ships.

[기존 대조군](bass_next.md)과 [주석 특성](bass_reference.md)을 참고한다.
IDMT 일렉트릭 베이스 17곡의 주석은 규칙성이 강하다. 기존 15곡과 신규
두 그룹은 모두 같은 FiloBass 재즈 더블베이스 분리 음원이다. 새 녹음은
릴리스 후보 정의 전에 평가하지 않았다. 기울기와 음색의 추가 실험까지
미노출로 유지한 자료는 마지막 11곡이다. 주석 방식과 출처를 공유한다.
음원과 MIDI는 로컬에만 둔다.

| ZIP range inclusive / 포함 범위 | Flag | SHA-256 |
| --- | --- | --- |
| 285977069–366389509 | --holdout | `33a226cf5eae45b3ba3ff4d1e5fb43b8a3c20f618983b0d4323231f694e6ef68` |
| 148232236–247087375 | --retest | `a47b8e514fa641faee59d70a7766a80c390be962bf9fadf1bec3dfa383a5e670` |

Each directory uses the [same ZIP tail](bass_sources.md), with member CRC
checked before decoding each MP3 using ffmpeg to native WAV. Names follow
HOLDOUT and RETEST. Score labels independently against all detections and
against only editable markers with chronological one-to-one matching. The
editable flag is computed again after each candidate. Removing one marker
can expose another for editing or change group assignments. A missed match
need not imply an incorrect physical onset or an unwanted edit.

각 폴더에 [같은 ZIP 끝부분](bass_sources.md)과 HOLDOUT 또는 RETEST 목록의
WAV를 둔다. MP3마다 CRC를 확인하고 ffmpeg로 원래 표본율에서 복호화했다.
전체와 편집 가능 마커를 각각 주석에 시간순 일대일 대응했다. 매번 편집 가능
여부를 다시 계산하므로 한 마커가 사라지면 다른 마커가 후보에 들어가거나
묶음이 바뀔 수 있다. 미대응 수만으로 물리적 어택 오류나 편집 의사를
판단할 수 없다.

## Why the earlier changes failed · 이전 후보의 실패 원인

All four-count vectors are ordered ±5/10/30/50 ms. Counts below are
changes on the 15 stems relative to 17,128 detections and 7,698 eligible.
모든 네 수는 ±5/10/30/50ms 순서다. 아래는 기존 15곡의 검출 17,128개,
편집 가능 7,698개에 대한 변화량이다.

| Variant / 후보 | Δ detections | Δ matches / 대응 | Δ eligible | Δ eligible matches / 편집 대응 |
| --- | ---: | --- | ---: | --- |
| contact | 0 | +239/+207/+17/+8 | −233 | −4/−60/−204/−213 |
| recover | +41 | +13/+19/+29/+32 | +4 | 0/0/+1/+3 |
| consensus | +15 | +3/+5/+10/+11 | +2 | 0/0/+1/+2 |
| contrast | +4 | +1/+2/+4/+4 | +1 | 0/0/+1/+1 |
| floor | +14 | +5/+7/+12/+12 | +1 | 0/0/+1/+1 |
| fade | −44 | 0/0/0/−1 | −14 | +5/+5/+9/+9 |
| novelty | −19 | 0/0/0/0 | −3 | +2/+2/+6/+6 |
| steady | −2 | 0/0/0/0 | −1 | 0/0/0/0 |
| same | 0 | 0/0/0/0 | 0 | 0/0/0/0 |

1. Earlier contact timing improved pooled ±5 ms agreement but lost matches
   on 7 of 15 stems and lost eligible ±50 ms matches on all 15. It also
   lost one eligible IDMT match. Marker placement affects whether the
   envelope peak arrives within the eligibility window.
   접촉 시점을 앞당기면 합산 ±5ms는 좋아지지만 15곡 중 7곡에서는 감소했다.
   편집 가능 ±50ms 대응은 15곡 모두 줄고 IDMT도 1개 줄었다. 시점에 따라
   엔벨로프 정점이 편집 허용 범위에 들어오는지가 달라진다.
2. Recovery increases recall, but all four extra eligible detections were
   unmatched at ±10 ms in aggregate. Requiring a fast initial rise
   (contrast) or stable preceding floor (floor) still added one unmatched
   eligible marker at ±10 ms. On synthetic noise plus effects, recover
   and floor added 7 and 3 eligible markers respectively with no additional
   ±10 ms matches. These tests isolate weak peak recovery from retiming.
   약한 피크를 복구하면 재현율이 높아지지만 ±10ms 기준으로 편집 미대응이
   4개 늘었다. 초기 상승이나 직전 바닥 안정성을 요구해도 각각 1개 늘었다.
   합성 잡음과 효과를 더한 경우 recover와 floor는 ±10ms 정답 증가 없이
   각각 편집 후보가 7개와 3개 늘었다. 기존 검출의 시점 변경과 분리해 평가했다.

## Release ablation · 릴리스 조건 분리

Compare energy sums over −60…−10 ms, −10…+20 ms and +20…+70 ms.
The strict collapse and dual tests require a 16-fold drop relative to both
earlier windows and changed no development counts. Fade relaxes the factor
to four. Novelty protects preceding dips, new spectral components in the
tail and sharp edges. Steady also preserves peaks above the previous
maximum. Same adds short-window spectral protection around the candidate.

−60…−10ms, −10…+20ms, +20…+70ms 구간의 에너지 합을 비교한다.
직전 두 구간 대비 1/16 미만을 요구한 collapse와 dual은 개발 자료의
집계값을 바꾸지 못했다. fade는 1/4로 완화한다. novelty는 직전 레벨 하락,
뒤쪽의 새 스펙트럼 성분과 가파른 어택을 보호한다. steady는 이전 최대
진폭을 넘는 어택도 보존한다. same은 후보 주변의 짧은 구간에도 스펙트럼
보호를 적용한다.

The stop test includes 960 cases with either a release alone or a second
15/25/45/80 ms note across two dynamic regimes. Fade lost 217 and novelty
24 matches at ±50 ms. Steady and same preserved the counts. An additional
1,200 variable damping trials exposed losses of 17, 16 and 9 matches for
short-window spectral protection alone (timbre), derivative energy (slope)
and protection of very low tails and edges (damped) added to novelty.
Steady and same preserved all 1,431 observed matches out of 2,400 labels.
The many misses limit the test. The alternating soft control gained one
eligible match for both conservative variants. FreePats and the original
synthetic groups showed no count change.

정지 대조군 960개는 릴리스만 있거나 두 번째 15/25/45/80ms 음을 두 강도
조건으로 넣었다. ±50ms에서 fade는 217개, novelty는 24개 정답을 잃었다.
steady와 same은 유지했다. 감쇠를 무작위로 바꾼 추가 1,200개에서 novelty에
짧은 구간의 음색 보호(timbre), 차분 에너지(slope), 매우 낮은 잔향과 에지
보호(damped)를 각각 적용하면 17개, 16개, 9개를 잃었다. steady와 same은
2,400음 중 검출된 1,431개를 유지했다. 미검출이 많아 해석에 한계가 있다.
두 보수적 후보는 강약 교대에서 편집 정답이 하나 늘었고 FreePats와 기존
합성 조건은 집계가 같았다.

## Decision · 결정

**Keep the current engine.** Both conservative variants improved the first
eight tracks by four unmatched detections and two unmatched eligible
markers, confined to two tracks. On the last eleven, removing a single
unmatched detection exposed an additional eligible marker outside ±5 ms,
within ±10 ms. This is too little evidence to introduce a new rejection
rule. The experiment adds 19 performances and 21,080 annotations to the
earlier 15, for a total of 34 stems and 37,186 aligned starts.

**현재 엔진을 유지한다.** 두 보수적 후보는 새 8곡 중 2곡에서만 차이가
있었다. 미대응 검출 4개와 미대응 편집 후보 2개가 줄었다. 마지막 11곡은
미대응 검출이 1개 줄면서 ±5ms 밖, ±10ms 안의 편집 후보가 1개 늘었다.
새 제거 규칙을 도입할 근거가 부족하다. 기존 15곡에 19곡 21,080음을
추가해 총 34곡의 정렬 주석 37,186음을 평가했다.

| Input / 입력 | Detections / 검출 | Matches / 대응 ±5/10/30/50 | Eligible / 후보 | Eligible matches / 편집 대응 | Eligible unmatched / 편집 미대응 |
| --- | ---: | --- | ---: | --- | --- |
| IDMT current, steady, same | 1001 | 194/386/770/901 | 493 | 107/209/410/471 | 386/284/83/22 |
| Filo 15 current, same | 17128 | 6223/10246/14129/14719 | 7698 | 2927/4728/6424/6691 | 4771/2970/1274/1007 |
| Filo 15 steady | 17126 | 6223/10246/14129/14719 | 7697 | 2927/4728/6424/6691 | 4770/2969/1273/1006 |
| Filo 8 current | 10011 | 4122/6496/8428/8723 | 4157 | 1718/2676/3510/3651 | 2439/1481/647/506 |
| Filo 8 steady, same | 10007 | 4122/6496/8428/8723 | 4155 | 1718/2676/3510/3651 | 2437/1479/645/504 |
| Filo 11 current | 12306 | 4783/7889/10406/10709 | 5833 | 2256/3806/4975/5111 | 3577/2027/858/722 |
| Filo 11 steady, same | 12305 | 4783/7889/10406/10709 | 5834 | 2256/3807/4976/5112 | 3578/2027/858/722 |

| Input / 입력 | Micro F1 % ±5/10/30/50 | Δ50 paired 95% pp / 대응 구간 | CPU s |
| --- | --- | --- | ---: |
| 8 current | 42.1947/66.4961/86.2729/89.2927 | — | 26.52 |
| 8 steady | 42.2033/66.5097/86.2906/89.3109 | 0…+.0479 | 27.21 |
| 11 current | 40.0939/66.1302/87.2291/89.7691 | — | 35.81 |
| 11 steady | 40.0956/66.1330/87.2328/89.7728 | 0…+.0116 | 36.89 |

Paired percentile bootstrap over stems, 4,000 draws with seed 59183.
CPU times cover detection, eligibility and scoring during parallel local
runs. The harness also repeats channel selection. Neither cost difference
is an isolated runtime estimate.
시드 59183으로 곡별 대응 부트스트랩 4,000회의 백분위 구간을 구했다.
CPU 시간은 병렬 실험 중 검출과 편집 가능 판정, 채점 및 후보의 채널
재선택까지 포함한다. 실행 엔진 자체의 추가 비용은 분리하지 않았다.

## Replay · 재현

Use the [local research dependencies](bass_next.md) and input folders.
Run each variant in its own process. Compare only identical ordered cases.
[로컬 실험 의존성](bass_next.md)과 해당 폴더를 준비한다. 후보마다 별도
프로세스를 쓰고 동일한 순서의 실험끼리 비교한다.

```sh
export PYTHONPATH=scripts
d=$(mktemp -d)
for v in current contact recover consensus contrast floor collapse dual fade novelty steady same; do
  python research/bass_release.py --variant "$v" --synthetic --yr "$YR" --idmt "$IDMT_ROOT" \
    --first "$F" --fresh "$F6" --confirm "$F4" > "$d/$v"
done
for v in current steady same; do
  python research/bass_release.py --variant "$v" --holdout "$F8" --retest "$F11" > "$d/$v-new"
done
for v in current fade novelty steady same timbre slope damped; do
  python research/bass_release.py --variant "$v" --stops --damped > "$d/$v-stress"
done
python research/bass_release.py --compare "$d/current-new" "$d/steady-new"
```
