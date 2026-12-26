# MDB Drums · 주석 조사

[Southall, Wu, Lerch & Hockman, ISMIR 2017, MDB Drums](https://github.com/CarlSouthall/MDBDrums/tree/b29e2d63c3a023506f4bf353c5b2e8a558eed135)
covers 23 MedleyDB tracks. The authors specify [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)
for audio and annotations. Keep material separate from product distribution
and resolve permissions before commercial use.

MedleyDB 23곡의 음원과 주석에는 저작자 표시·비영리·동일조건변경허락
조건이 적용된다. 제품 배포물과 분리하고 상업적 이용 전 권한을 확인한다.

On 2026-12-20 we fetched all 69 files under `MDB Drums/annotations` at
the linked revision and checked each Git blob ID. Count nonempty lines
by suffix and split on whitespace. The two onset views describe the same
performances. No audio was downloaded or scored.

링크한 버전의 주석 69개를 내려받아 각 Git 객체 ID를 검증하고 공백으로
열을 구분해 빈 줄을 제외하고 집계했다. 두 타격 주석은 같은 연주를 다룬다.
음원은 받지 않았으며 검출 성능은 평가하지 않았다.

| Suffix / 접미사 | Rows / 행 | Labels / 종류 |
| --- | ---: | ---: |
| `_class.txt` | 7,994 | 6 |
| `_subclass.txt` | 7,994 | 21 |
| `.beats` | 2,694 | 4 |

The subclass set includes 790 SDG and 11 SDF rows. Of the class times,
5,938 fall on exact 10 ms multiples. Audit acoustic alignment before
using ±5 ms as a primary metric. Split by track across all annotation views.

세부 주석에는 SDG 790건과 SDF 11건이 있다. 대분류 타격 시각 중 5,938건이
10ms의 정수배이므로 ±5ms를 주 지표로 쓰기 전에 실제 어택과의 일치도를
확인해야 한다. 모든 주석에서 같은 곡은 같은 평가 분할에 둔다.
