# FiloBass · 재즈 더블베이스

Xavier Riley and Simon Dixon, [FiloBass v1.0.0](https://zenodo.org/records/10069709),
[ISMIR 2023 paper](https://zenodo.org/records/10265335).

For local research, request the last 1,000,000 bytes of
[FiloBass_v1.0.0.zip](https://zenodo.org/records/10069709/files/FiloBass_v1.0.0.zip)
with HTTP Range `bytes=-1000000`. The suffix SHA-256 is
`657cc388d4fabafcb1a82e0e512d05e02ec734e4109352dd9f47bf70f2763d73`.
Open that suffix with Python zipfile. Read only
`FiloBass ISMIR Publication/midi_fully_aligned/*.mid` with ZipFile.read
and count positive-velocity note_on events using mido 1.3.3.

All 48 MIDI files passed member CRC and parsing. They contain 52,558
note starts, 710–1,452 per file. The full ZIP checksum was not tested.
Use these for timing distributions and synthetic schedules. Jazz double
bass and aligned transcriptions cannot establish electric bass attack
accuracy at ±5 ms. No stem evaluation or redistribution. Verify reuse
terms before sharing any material, as the record's license field was unclear.

공식 ZIP 끝 1,000,000바이트에서 완전 정렬 MIDI만 읽었다. 위 경로의
48개 파일 모두 CRC와 파싱을 통과했다. 양의 벨로시티로 시작한 음은
총 52,558개이며 파일당 710~1,452개였다. 전체 ZIP 체크섬은 확인하지 않았다.
재즈 더블베이스의 시간 분포와 합성 연주 일정에 활용할 수 있다.
정렬된 채보로 일렉트릭 베이스의 ±5ms 어택 정확도를 판단할 수 없다.
음원 평가는 하지 않았다. 공개 페이지의 이용 조건이 불명확하므로
원자료를 재배포하지 않고 공유 전에 권리를 별도 확인한다.
