# ADTOF comparison / ADTOF 비교

2026-12-20 · Noncommercial offline research only / 비영리 로컬 연구 전용

M. Zehren, M. Alunno and P. Bientinesi,
[ADTOF (ISMIR 2021) and Frame_RNN (Signals 2023)](https://doi.org/10.3390/signals4040042).
[Authors' checkpoint](https://github.com/MZehren/ADTOF/tree/b3968fb332f69b65ee07c089fc62f436503755db/adtof/models)
and [thebluescreen's unofficial ONNX conversion](https://huggingface.co/thebluescreen/adtof-drums-onnx/tree/d0e809bb1c1b6fe8a4a00c576852117a0636ab5a)
are [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
The conversion embeds the spectrogram front end. No weights, runtime,
downloads or inference path added to the product. No training or tuning.

원저자 체크포인트와 스펙트로그램 변환을 포함한 비공식 ONNX 모두 위
비영리·동일조건변경허락 조건이다. 제품에 가중치·런타임·다운로드·
추론 경로를 추가하지 않았다. 학습과 조정 없이 별도로 측정했다.

| Verified artifact / 검증한 파일 | SHA-256 |
| --- | --- |
| Frame_RNN_adtofAll_0.data-00000-of-00001 | `ff611129cb4a4d30722a54251e893341a58a016a40c419ab1e3786fc77a04779` |
| adtof_frame_rnn.onnx | `189ca3c2bc7339a5f0fdc0bb11069d4bcc4fafabd142e945228c368c379b6227` |

The [probe](kit_adtof.py) checks both files. After reversing tensor
layouts, all 450,125 network parameters and statistics match original
byte blocks. This excludes the front end and cannot prove graph parity.
Standard ONNX checking passed. Optional strict shape inference rejected
the rank-two STFT input. CPU ONNX Runtime 1.32.0 accepted the unchanged
graph. Use an isolated research environment with ONNX 1.24.0 and the
dependencies of the linked probes. No repository code from the model
providers is executed.

위 두 파일의 해시와 네트워크 파라미터·통계 450,125개를 원래 텐서
순서로 복원해 바이트 단위로 검사했다. 전처리는 제외했으며 그래프의
수치 동등성은 미검증이다. 기본 ONNX 검사는 통과했다. 추가 엄격
형상 추론은 2차원 STFT 입력을 거부했으나 격리한 위 CPU 런타임에서
원본 그대로 실행됐다. 공급자 저장소 코드는 실행하지 않는다.

```sh
export PYTHONPATH="$FROZEN_I/scripts:$RESEARCH_DEPS"
python research/kit_adtof.py "$ONNX" "$CHECKPOINT" --enst "$ENST"
python research/kit_adtof.py "$ONNX" "$CHECKPOINT" --kit drs --samples "$DRS" \
  --midi "$GMD" --more "$MORE" --split reserve
```

Reuse [ENST](kit_enst.md) and [GMD kit](kit_articulations.md) inputs,
attribution, splits and one-to-one scoring. For DRS and Mul use dev,
test and reserve. For Cro use test and reserve without `--more`.
Every GMD input hash matched I. Feed ADTOF the equal mean of kick,
snare and hat, resampling Cro from 48 to 44.1 kHz. I receives the three
separate tracks. The mono sum can cancel attacks and differs from the
full music mixes targeted by ADTOF. Sigmoid scores at 100 Hz use the
[model card](https://huggingface.co/thebluescreen/adtof-drums-onnx/blob/d0e809bb1c1b6fe8a4a00c576852117a0636ab5a/README.md)
thresholds and [madmom windows](https://madmom.readthedocs.io/en/v0.16/_modules/madmom/features/onsets.html)
(10/1 average, 2/1 maximum, leftmost within 20 ms). No second sigmoid
or time shift. Compare normal markers only. Editable fields in shared
ENST counters are placeholders for ADTOF.

ENST와 GMD의 출처·분할·일대일 대응 기준은 위 링크와 같다. DRS와
Mul은 세 분할, Cro는 시험과 추가 검증을 사용했다. GMD 입력 해시는
모두 I와 같다. I는 세 마이크를 분리하고 ADTOF는 킥·스네어·하이햇의
균등 평균을 사용했다. Cro만 48→44.1kHz로 바꿨다. 합산은 어택을
상쇄할 수 있고 ADTOF가 대상으로 삼는 완성곡 믹스와도 다르다. 100Hz
시그모이드 출력에 위 권장 임계값과 피크 검출 창을 적용했다. 추가
시그모이드나 시간 보정은 없다. 일반 마커만 비교하며 ENST 공통 집계의
ADTOF 편집 가능 칸에는 의미가 없다.

## Pooled F1 · I / ADTOF

| Set / 자료 | ±5 ms | ±10 ms | ±20 ms | ±50 ms |
| --- | --- | --- | --- | --- |
| ENST 146, kick + snare + hat | .4607 / .4065 | .6112 / .6738 | .6874 / .7607 | .7010 / .7711 |
| GMD dev 58, hat | .7092 / .3901 | .7548 / .6811 | .7716 / .8498 | — |
| GMD test 78, hat | .5865 / .3654 | .6389 / .6564 | .6712 / .7982 | — |
| GMD reserve 120, hat | .6941 / .3804 | .7419 / .6878 | .7683 / .8422 | — |

| ENST ±20 ms | I TP / FP / FN | ADTOF TP / FP / FN | I F1 | ADTOF F1 |
| --- | --- | --- | ---: | ---: |
| Kick / 킥 | 4119 / 1683 / 95 | 3087 / 139 / 1127 | .8225 | .8298 |
| Snare / 스네어 | 4305 / 4571 / 962 | 2687 / 275 / 2580 | .6088 | .6531 |
| Hat / 하이햇 | 4344 / 3731 / 573 | 3522 / 333 / 1395 | .6687 | .8030 |

At ±20 ms ENST TP/FP/FN were 12768/9985/1630 versus 9296/747/5102.
I found 2792 versus 1912 of 3632 quiet labels and 6724 versus 5302 of
7220 simultaneous labels. ADTOF was more precise. GMD reserve TP/FP/FN
were 6428/3014/862 versus 5542/329/1748. The 10 ms output grid matters
at ±5 ms. The authors also studied ENST minus-one. Our phrase/solo
split cannot establish complete training independence. Neither
benchmark measures edit safety or listening quality.

ENST ±20ms 정답/오검출/누락은 각각 12768/9985/1630과 9296/747/5102였다.
약한 3632타 중 2792/1912타, 동시 7220타 중 6724/5302타를 찾았다.
ADTOF의 정밀도가 높았다. GMD 추가 검증은 6428/3014/862와
5542/329/1748이었다. ±5ms에서는 10ms 출력 간격에 유의해야 한다.
원 논문에도 ENST minus-one 실험이 있어 이번 phrase·solo 평가가 학습과
완전히 독립적인지는 단정할 수 없다. 편집 안전성과 청취 품질은 미검증이다.

## ADT_STR and MDB / ADT_STR와 MDB 추가 대조

[ADT_STR](https://github.com/pier-maker92/ADT_STR), [official τ=.8 weights](https://huggingface.co/Pierfrancesco/adt-str/tree/a33c5c6b191a4ca1e0f6dc22140947485eb36ce8/setting-tau-0.8)
and [Coming Undone graph export](https://huggingface.co/swwallowws/coming-undone-browser-models/tree/89a917875e272bb492311624d7536b5e27604a64)
(CC BY-SA 4.0). Verified LFS SHA-256 in order, SafeTensors / encoder / decoder.

```text
f94d1773d929166e0a3f63d305975aa6667512f8a71d7706872e1f8b23ca930b
71f89f6aba1dd74bf2792a9b19f89b4a8ec438362e6429d9578ffd9ea2e5320f
7e8c7d3dc4013461d7a9ce5cf39043d7a052e68efb053ede3055d59c0d975b3e
```

Independent CPU reconstruction. Replaced all 70 quantized blocks in
memory with matching original FP32 arrays (within .52 quantization steps,
biases exact). Same ENST mono average as ADTOF, Hann sinc resampling to
24 kHz, zero-padded 2.56 s blocks, checkpoint Hann/filterbank, 2048 FFT,
240 hop, 246 centered frames, clipped natural log power scaled from
[−23,12] to [0,1]. Greedy, 512 tokens including BOS, unique complete
time/pitch/velocity triples, 10 ms grid. Author pitch groups 35–36,
37–40 and 42–44 + 50 (includes tambourine). No shifts or tuning.

위 해시를 확인하고 양자화 블록 70개를 원본 FP32 배열로 메모리에서
복원했다(오차 .52 양자화 단위 이내, 편향 일치). 동일 ENST 모노 평균을
24kHz로 변환하고 마지막을 0으로 채웠다. 2.56초 단위로 원본 창·필터와
위 로그 변환을 적용했다. 시작 포함 최대 512토큰을 매번 최댓값으로
선택해 10ms 격자의 시각·음정·세기 조합을 중복 제거했다. 위 원저자
세 그룹에서 하이햇에는 탬버린도 포함된다. 시간 이동이나 조정은 없다.

Followed [v1.1 default KV caching](https://huggingface.co/Pierfrancesco/adt-str/blob/07afc8ccf7a9ae3efd2532df7868e5abcf317cff/model.py)
(same weight hash). Next-token logits agreed within 0.000018 against
an independent NumPy causal transformer on three synthetic prefixes
(lengths 1/4/9). The old finite −10,000 mask differed by up to 2.16 on
the same prefixes. Stopped those legacy runs. 69 ENST and 28 MDB
chunk batches reached the cap, including repeating tokens. No official
PyTorch parity or leaderboard claim. No downloaded Python was executed.

가중치 해시가 같은 v1.1 기본 KV 캐시를 따랐다. 합성 토큰열 3개(길이
1/4/9)에서 독립 NumPy 인과 모델 대비 로짓 오차는 0.000018 이내였다.
구버전 −10,000 마스크는 같은 입력에서 최대 2.16 차이가 있어 해당
실험은 중단했다. ENST 69개, MDB 28개 배치에서 길이 한도에 닿았고
토큰 반복도 관측했다. 내려받은 파이썬 코드는 실행하지 않았다.
공식 PyTorch 결과 동등성이나 공개 순위를 입증하지 않는다.

| Pooled F1 / 통합 F1 | ±5 ms | ±10 ms | ±20 ms | ±50 ms | TP / FP / FN ±20 ms |
| --- | ---: | ---: | ---: | ---: | --- |
| ENST N | .4593 | .6108 | .6889 | .7027 | 12872 / 10098 / 1526 |
| ENST s8 | .4978 | .6605 | .7434 | .7584 | 12759 / 7171 / 1639 |
| ENST ADTOF | .4065 | .6738 | .7607 | .7711 | 9296 / 747 / 5102 |
| ENST ADT_STR | .3293 | .5643 | .6538 | .6744 | 7798 / 1658 / 6600 |
| MDB N | .6475 | .8486 | .8736 | — | 5209 / 188 / 1319 |
| MDB ADTOF | .2519 | .7986 | .8932 | — | 5354 / 106 / 1174 |
| MDB ADT_STR | .1577 | .7122 | .8446 | — | 5071 / 409 / 1457 |

Frozen DSP SHA-256 prefixes, flux 17fee9a4 and fusion N 7b7b552b /
s8 f7fa3019. [MDB](kit_external.md) uses 23 mono drum stems and
6,528 onsets, independent of fusion. Merge all neural classes within
10 ms of the first prediction as for labels. Normal DSP markers unchanged.
ADTOF led both ±20 ms checks. Different mixes, classes and scoring
preclude comparisons with the authors' five-class DTD tables.

위 해시로 고정한 N·s8에서 MDB는 마이크 통합을 거치지 않는 모노 드럼
23곡 6,528타다. 신경망은 정답과 같이 악기를 합쳐 첫 예측 10ms 이내를
묶었다. DSP 일반 마커는 그대로 사용했다. ±20ms에서는 두 자료 모두
ADTOF가 앞섰다. 믹스·악기 구분·채점법이 달라 저자 5종 DTD 표와
직접 비교할 수 없다.
