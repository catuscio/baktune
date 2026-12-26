# Tempo label drift / 템포 정답의 변화

Independent metadata check on 664 entries of
[GiantSteps tempo](https://github.com/GiantSteps/giantsteps-tempo-dataset/tree/d51ab2422e76abacfaa86616a57054bc222ec9fd).
Knees et al. (ISMIR 2015), Schreiber and Müller (ISMIR 2018).
Only the two BPM label directories are read. No audio was downloaded.
This measures label disagreement. No detector ran on this collection.

[GiantSteps 주석 설명](https://github.com/GiantSteps/giantsteps-tempo-dataset/blob/d51ab2422e76abacfaa86616a57054bc222ec9fd/README)에
따라 두 버전 BPM 숫자 664쌍을 비교했다. 음원은 내려받지 않았다.
검출기 성능과 별도로 정답 자체의 차이를 측정했다.

Three v2 tempos are missing. Of 661 valid pairs, 534 agree within 3%
relative to v2. Of the rest, 61 have fast/slow within 0.05 of two and
66 differ otherwise. Choosing the candidate closer to 120 BPM in log
space on just those 61 octave conflicts agrees with v2 in 36 cases
and v1 in 25. Keep the musician's tempo when available.

v2 템포가 없는 3건을 제외한 661쌍 중 534쌍은 v2 기준 3% 이내다.
61쌍은 빠른 값과 느린 값의 비가 2에서 0.05 미만 차이 났고 나머지 66쌍은
그 밖의 차이였다. 배속 충돌 61건에서 로그 척도로 120에 가까운 후보를
고르면 36건은 v2, 25건은 v1과 일치한다. 연주자가 지정한 템포를 우선한다.

```sh
python research/tempo_disagreement.py "$METADATA_ZIP"
```

Use the [pinned annotation archive](https://codeload.github.com/GiantSteps/giantsteps-tempo-dataset/zip/d51ab2422e76abacfaa86616a57054bc222ec9fd).
The runner checks its digest and count. 실행 시 해시와 항목 수를 확인한다.
