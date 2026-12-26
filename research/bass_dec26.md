# Bass contact clocks · 베이스 어택 시각

Local DSP source check, 2026-12-26. SHA-256 prefixes for
`scripts/core/bass_contact.py` are `7f850d3390ba` before and `b831b21ee9e0` after.
A rounded decimation step let prediction advance markers by 8.707 ms at
11,025 and 22,050 Hz. Apply the 8 ms cap in source samples. Equal counts
at two spectral phases formerly selected whichever phase had the smaller
residue. Padding by one millisecond could reverse this choice. Keep existing
markers on ties. The 20 bass tests including both regressions passed.

2026년 12월 26일 로컬 DSP 소스 실험이다. 11,025·22,050 Hz에서 반올림으로
최대 8.707 ms 앞당기던 문제를 원본 샘플 기준 8 ms로 제한했다. 두 위상에
같은 수의 표식이 있으면 앞쪽 무음 길이에 따라 선택이 뒤바뀌어 기존 시각을
유지하도록 했다. 두 회귀 시험을 포함한 베이스 시험 20건이 통과했다.

## Paired checks · 동일 입력 대조

Use [the same inputs](bass_attack.md), 100 BPM, finger preset, no grid,
`performance_analysis._measure`, chronological one-to-one `evaluate_onsets.pair`
at ±5 ms. Compare both contact functions on each streaming block of the
same detector pass. All proposed samples agreed on 48 FiloBass stems
(`bass_change.SPLITS`) and 900 Fashionbass phrases (`bass_attack.fashion`,
RR1–3). These checks measure regressions on existing data.

기존 자료를 핑거 설정, 100 BPM, 그리드 없이 분석했다. 각 블록의 검출 표식에
변경 전후 함수를 적용했다. FiloBass 48곡과 Fashionbass 900구절에서
정밀화 결과가 모두 동일했다. 기존 자료에 대한 회귀 검사다.

An independent trial replaced the late gap correction `0.75 * t` with
`0.875 * (t + 0.5)` in millisecond bins, retaining the 8 ms cap and
the downstream guard. We rejected this change. The small gain on FiloBass
reversed on scheduled electric bass samples.

별도 실험에서 무음 뒤 지연량을 위 식으로 바꾸고 8 ms 상한과 후단 검사를
유지했다. FiloBass의 작은 이득이 일렉트릭 베이스 샘플에서 하락으로 이어져
적용하지 않았다.

| ±5 ms F1 | Baseline / 기존 | Trial / 실험 | Change in matches / 정검출 증감 |
|---|---:|---:|---:|
| FiloBass 48 | 40.347% | 40.364% | +9 |
| Fashionbass RR2+3 | 73.484% | 72.483% | −72 |
