# Paired join checks / 접합 비교

Unreleased source experiment against `e955d16`. J22 and its faster K
implementation (`adaptive_joins.py` SHA-256 prefixes `61e5e48d` and
`063daae4`) matched on every reported quality statistic across all five
sets. Input hashes matched across the three versions. The archived summaries
cannot establish sample identity or count individual regressions.
See [byte comparisons and cost](joins_cost.md) for the narrower synthetic replay.

Each case measures the largest absolute change in filtered power over
12 ms around either fade, across bands, channels and the mono sum.
The reference interpolates the dry arms. Values below compare the baseline
with K. Non-pass includes both review and insufficient evidence. All cases
passed the separate integrity, unchanged delay, finite and range checks.

| Set / 입력 SHA-256 | n | Median dB / 중앙값 | Worst loss dB / 최대 손실 | Worst boost dB / 최대 증폭 | >3 dB | Non-pass / 비통과 |
|---|---:|---:|---:|---:|---:|---:|
| dev 222d57e |72|2.256→1.609|9.282→4.016|9.145→2.080|26→6|5→1|
| test 1b07370 |288|2.185→1.364|15.188→4.643|13.161→2.845|91→30|23→5|
| confirm d5085c6 |288|2.004→1.350|11.688→4.871|13.244→2.967|86→21|15→6|
| reserve aeff54f |288|2.195→1.312|12.692→6.849|13.859→2.561|84→22|20→6|
| recordings 04da201 |350|1.877→0.774|8.011→6.862|6.604→1.878|111→34|124→66|

The recording median boost rose slightly, 0.184→0.187 dB. The 350 cases
are one-second windows with at most eight shifts per file (±6/11/15/19 ms),
at annotated events with 80 ms clear on either side. Dense passages and
file ends are excluded. These repeated engineering tests measure neither
onset detection nor listener preference. For the harder linked-mic cases
see [the separate audit](joins_mics.md).

미출시 소스를 `e955d16`과 비교했다. 세 버전의 입력 해시가 일치하고 J22와 K는
표의 다섯 세트에서 모든 품질 집계값이 같았다. 집계만으로 개별 악화 건수나
샘플 일치 여부는 알 수 없다. 별도 [합성 재검증](joins_cost.md)에서 바이트와
비용을 확인했다. 각 접합 중심 12ms의 대역·채널·모노 합산 전력을 두 원음의
보간값과 비교해 가장 큰 절대 편차를 구했다. 비통과는 검토 필요와 근거
부족을 포함한다. 별도 무결성·이동량 유지·유한값·출력 범위 검사는 모두 통과했다.

녹음의 증폭 중앙값은 0.184→0.187dB로 소폭 증가했다. 녹음 350건은 주석 앞뒤
80ms가 비어 있는 1초 구간에 파일당 최대 8회 이동을 적용했다. 밀집 구간과
파일 양끝은 제외했다. 반복한 엔지니어링 시험으로 검출 정확도와 청취 선호는
판단할 수 없다. 다중 마이크 난례는 [별도 기록](joins_mics.md)에 있다.

## Local replay / 로컬 재현

Use the [AG-PT-set](precise_guitar.md), [MDB Drums](mdb_audit.md) and
[FiloBass](bass_sources.md) layouts and credits. Place 23 `*_Drum.wav`
and matching `*_subclass.txt` files together. Keep restricted data in local
noncommercial research. Use trusted source trees and the same environment.
위 자료별 출처와 사용 조건을 따른다. MDB의 WAV 23개와 대응 주석을 한 폴더에
두고 제한 자료는 비영리 로컬 검증에만 사용한다. 같은 환경에서 실행한다.

```sh
d=$(mktemp -d)
git archive e955d16 scripts assets/player | tar -x -C "$d"
for src in "$d/scripts" "$PWD/scripts"; do
  for split in dev test confirm reserve; do
    PYTHONPATH="$src" python -B research/joins_transfer.py --split "$split"
  done
  PYTHONPATH="$src" python -B research/joins_recordings.py "$AG" "$MDB" "$FILO"
done
```
