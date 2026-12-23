# 폐지된 법정동 목록

옛 주소의 시군구·읍·면·동·리 이름을 지금 법정동에 잇는 표다. `src/kortravelgeo/resources/former_legal_dongs.tsv`에 있고 패키지에 함께 들어간다. DB에 적재하지 않으므로 DB 구조나 적재 순서와 관계없다. 시도 이름만 바뀐 것(강원도, 전라북도 등)은 이 표가 아니라 `core/normalize.py`가 다룬다.

## 출처

| 항목 | 값 |
|---|---|
| 자료 | 행정표준코드관리시스템(<https://www.code.go.kr>)의 법정동코드 조회자료 |
| 기준일 | 2026-12-23 |
| 폐지 | 32,843건, SHA-256 `1769699f8c22216fc501f23ad6f12e16c5eb98a08a28ac5dea895d059430c318` |
| 현존 | 20,560건, SHA-256 `034d28ca95d47fa349a833715ee8b779be6ab66e4be2db48707894bb65e26e7e` |

값은 파일 머리 주석에도 적힌다. 로그인과 키가 필요 없다. 이 사이트의 "법정동코드 전체자료"에는 생성일과 폐지일이 없어 쓰지 않는다.

## 쓰는 곳

- 지번 조회: 지금 이름으로 찾지 못하면 표가 준 법정동에서 같은 번지를 찾는다. 한 곳이면 `exact`, 여러 곳이면 `ambiguous`다.
- 도로명 조회: 없어진 시군구로 적은 주소를 그 땅이 지금 속한 시군구에서 찾는다. 두 곳 이상에 같은 주소가 있으면 `ambiguous`다.
- 외부(VWorld·Juso) 답의 지역 비교: 입력과 답 가운데 어느 쪽이 옛 이름이어도 같은 곳으로 본다.
- 외부에 묻기 전: 지금 이름에도 옛 이름에도 없는 행정구역이면 묻지 않는다.

## 잇는 규칙

원자료에는 옛 코드가 어느 새 코드로 바뀌었는지가 없다. 그래서 이름과 날짜로 잇는다.

1. 폐지일 앞뒤 3일 안에 생긴 코드 가운데 이름이 같은 것을 찾는다. 리가 동이 된 곳은 `X리`와 `X동`을 같은 이름으로 본다. 1995년 뒤에 폐지된 코드만 날짜로 잇는다. 그 전의 코드는 1988년에 한꺼번에 등록된 것이 많다.
2. 이은 코드도 뒤에 폐지됐으면 지금 쓰는 코드가 나올 때까지 되풀이한다.
3. 날짜로 잇지 못하거나 1995년 전에 폐지된 코드는 같은 시·군(원주군과 원주시는 같게 본다)에서 읍·면과 이름이 같고 더 오래 남은 코드에 잇는다.
4. 지금도 쓰는 이름은 넣지 않는다.
5. 이을 곳을 찾지 못한 이름도 넣지 않는다. 그런 이름은 표가 없을 때와 같이 추정(`eup_myeon_changed`, 0.7 이하)하거나 찾지 못한다.

9,390개 이름이 있고 그 가운데 5개는 여러 법정동으로 이어진다. 자세한 조건은 `scripts/build_former_legal_dongs.py`에 있다.

## 갱신

행정구역이 바뀐 뒤 경계 자료를 새로 적재할 때 함께 갱신한다. 지번 조회는 표가 준 코드 가운데 경계 표에 있는 것만 쓰므로, 표가 경계 자료보다 앞서면 틀린 답이 아니라 `NOT_FOUND`가 된다.

1. 브라우저에서 <https://www.code.go.kr/stdcode/regCodeL.do>를 열고 폐지여부를 "폐지"로 조회해 조회자료를 내려받는다. "현존"으로 한 번 더 받는다. 명령으로 받으려면 같은 쿠키로 아래 요청을 보낸다. `pageSize`에는 화면에 나온 전체 건수를, `disuseAt`에는 폐지 `1`, 현존 `0`을 넣는다.

   ```bash
   curl -sc jar -o /dev/null https://www.code.go.kr/stdcode/regCodeL.do
   curl -sb jar -o abolished.zip \
     "https://www.code.go.kr/stdcode/regCodeFileDown.do?cPage=1&pageSize=32843" \
     --data "disuseAt=1&chkHigh=0&chkOrder=0&chkCrtDt=0&chkClsDt=0&chkLocatDt=0&chkLow=0&chkWantCnt=6&searchOk=0&codeseId=00002&regionCd=&locataddNm=&stdate=&enddate=&sidoCd=*&sggCd=*&umdCd=*&riCd=*"
   ```

2. 표를 만든다. 같은 입력이면 결과가 같다.

   ```bash
   python scripts/build_former_legal_dongs.py --abolished abolished.zip --current current.zip --as-of 2026-12-23
   ```

3. `git diff`로 바뀐 이름을 보고, 이 문서의 기준일·건수·SHA-256을 고친다.
4. `core/former_dongs.py`를 쓰는 답이 바뀌므로 `client.py`의 `_GEOCODE_CACHE_RULES`를 올린다.
5. `tests/unit/test_former_dongs.py`와 `tests/integration/test_jibun_region_match.py`를 돌린다.

## 한계

- 읍·면·동의 일부만 다른 곳으로 옮긴 경우 원자료로는 어느 번지가 옮겨 갔는지 알 수 없다. 옛 이름이 지금도 있으면 지금 이름으로만 찾고, 없어졌으면 여러 곳으로 잇고 모호하다고 답한다.
- 번지가 바뀐 곳(경지 정리, 지번 변경)은 다루지 않는다. 옛 번지가 지금 자료에 없으면 `NOT_FOUND`다.
