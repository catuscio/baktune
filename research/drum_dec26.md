# Close-mic read coalescing / 근접 마이크 읽기 병합

2026-12-26 · Development source / 개발 소스

[ENST protocol](kit_enst.md), 146 mono kick, snare and hi-hat triplets.
All three performer digests in [kit_enst.py](kit_enst.py) matched.
Local Apple silicon, isolated home, DSP only. The input set has been
used during development. No new holdout, listening test or user edits.

ENST 드럼 녹음 146개에서 세 연주자의 입력 해시를 대조했다. 격리된 홈에서
기본 DSP만 실행했다. 이전 개발 단계에서도 사용한 자료이며 독립 평가나
청취 시험에 해당하지 않는다.

## Fixed-output replay / 출력 동일성 검사

Compare SHA-256 prefixes of scripts/core/mic_balance.py
`a7c338976f70` → `f68791083f33`. Capture each call to
`mic_balance.review` from kit_enst.run in drummer order 1, 2, 3.
Copy its pre-review event list. For each replay reopen all three paths
with studio.audio_io.reader, pass a fresh copy of that list, then
close the readers. Compare every tag and event field with the original
post-review list. Measure the whole replay with time.process_time,
single-threaded BLAS. Alternate AB and BA for six pairs and omit
the first pair. This isolates the last review stage with reader setup.
It does not measure all fusion, analysis, peak RSS or end-to-end latency.

| Version / 버전 | CPU ms for 146 takes / 전체 CPU 시간 | Median / 중앙값 |
|---|---|---|
| Before / 이전 | 1195.0, 1215.6, 1177.6, 1212.2, 1190.9 | 1195.0 |
| Coalesced / 병합 | 1026.9, 1018.2, 1010.0, 1057.4, 1054.1 | 1026.9 |

Every event matched in every replay. Reads share at most 18 window lengths.
The temporary buffer can grow and include unused frames. The FFT receives
the same windows in the same order. Run scripts/test_mic_balance_blocks.py
for isolated-window comparisons at 44.1, 48 and 96 kHz.

각 녹음의 마지막 판정 직전 이벤트를 복사하고 매번 세 파일을 열어
판정한 후 닫았다. 순서를 번갈아 여섯 번 비교해 첫 쌍을 제외했다.
모든 이벤트가 일치했고 이 단계의 CPU 시간 중앙값은 14.1% 감소했다.
최대 18개 창 길이까지 같이 읽으므로 임시 버퍼와 읽는 프레임 수는
증가할 수 있다. 전체 분석 시간이나 최대 메모리 측정값은 아니다.

## Rejected alternative / 미채택 후보

In a separate exploratory replay, extend _off_axis for eligible snare
and hat rows. Sum power in bins [1,3) or [4,7) respectively. Let R be
band dB minus the per-mic 94th percentile and C be band dB minus
broadband dB. Require six same-role reference rows with R ≥ −6.
Flag the target when R < −14, C is more than 9 dB below reference
median, and a single peer exceeds it by >9 dB in R and >6 dB in
both band and broadband level.

| ±20 ms | TP | FP | Quiet TP | Simultaneous TP | F1 |
|---|---:|---:|---:|---:|---:|
| Existing / 기존 | 12756 | 7500 | 2778 | 6638 | 73.619% |
| Alternative / 후보 | 12745 | 7460 | 2774 | 6629 | 73.664% |

The small gain cost 11 matches, including 4 quiet and 9 simultaneous
matches (overlapping categories). Keep the existing decisions.
스네어와 하이햇의 대역 비율을 추가로 비교하면 오검출은 40개 줄지만
정검출도 11개 줄었다. 약한 타격 4개, 동시 타격 9개가 포함되며 두 범주는
겹칠 수 있다. 기존 판정 기준을 유지했다.
