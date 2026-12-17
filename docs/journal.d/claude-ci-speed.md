## 2026-12-17 — CI 대기 시간 단축

- 측정: 최근 성공 CI 40회의 job 실행 시간은 3~4.5분으로 안정적이지만 wall time은 중앙값 4.8분, 최대 19분이었다. 차이는 거의 전부 runner 대기다. 첫 묶음 job은 바로 시작하지만 `needs:`로 묶인 두 번째 묶음(`psycopg-policy` 뒤 backend 3종, `common-policy` 뒤 frontend)은 붐빌 때 정책 job이 끝난 뒤 다시 줄을 서서 최대 9.8분을 더 기다렸다.
- `backend`·`integration-postgis`·`dagster`·`frontend`의 `needs:`를 없앴다. 정책 job은 그대로 남아 실패하면 CI가 실패한다. 실행 단계와 job 이름은 바꾸지 않았다.
- 별도 `OpenAPI drift` workflow는 `.[api]`를 한 번 더 설치하는 runner 하나였다. `backend` job의 `OpenAPI drift` 단계로 흡수했다. 설치 범위는 API 이미지와 같은 constraints다.
- GDAL Python binding은 job마다 sdist에서 26~38초 걸려 빌드했다. 세 Python job에 `setup-python` pip cache를 켰다. DB 서비스가 있는 두 job은 버리는 CI DB이므로 `fsync`·`synchronous_commit`·`full_page_writes`를 끈다.
- 경로 기반 생략은 넣지 않았다. 최근 병합 PR 60개 가운데 대부분이 `.github`·백엔드·프론트엔드를 함께 바꿨고, 생략용 `changes` job은 다시 두 번째 대기 묶음을 만든다. 테스트 분할도 가장 긴 job이 4분 남짓이라 넣지 않았다.
- PR #702 첫 CI에서 job 실행 시간을 비교했다. 대기 시간은 다른 저장소와 runner를 나눠 써서 비교에서 뺐다. `integration-postgis`는 3.1~3.7분에서 2.1분이 됐다. 설치는 67~71초에서 19초, 통합 시험은 67~71초에서 51초로 줄었다. `backend` 설치는 51~59초에서 28초다. `dagster`는 캐시가 비어 GDAL을 빌드한 첫 실행에서도 3.0분이었다(기준 2.9~4.2분). `OpenAPI drift` 단계는 `backend` 안에서 10초 이내에 끝난다.
