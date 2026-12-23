# 관리 화면에서 저장하는 키

관리 화면 `/admin/settings`에서 외부 주소 서비스 키(VWorld, juso 검색·좌표, 우체국)와 RustFS 비밀 키를 저장한다. 값은
암호문으로만 남고 화면과 API로 다시 볼 수 없다. 설정했는지, 끝 4자, 출처, 마지막 변경만 보인다.

## 어떤 값을 쓰는가

1. 관리 화면에서 저장한 값
2. 없으면 환경 변수(`KTG_VWORLD_API_KEY` 등)

저장한 값을 읽지 못하면 환경 변수로 넘어가지 않는다. 그 키를 쓰는 조회만 멈추고 화면에 까닭이 나온다. 옛 키가 조용히 다시
쓰이는 일을 막기 위해서다. DB 조회가 잠시 실패하면 마지막으로 읽은 값을 계속 쓴다.

바꾼 키는 API가 다시 뜨지 않아도 30초 안에 쓴다. VWorld 키가 바뀌면 옛 키로 받은 차단과 기억한 답을 버린다. 외부에서 받은
답은 결과 cache에 넣지 않으므로 지울 cache는 없다.

VWorld 키를 저장해도 다음 두 곳은 환경 변수를 그대로 쓴다.

- 활성 공개 API 키가 없을 때의 기본 키
- 브라우저 지도 키

## 암호화 키 만들기

환경 변수 이름은 `KTG_CREDENTIAL_ENCRYPTION_KEY`이고 API 컨테이너에만 넣는다. 배포할 서버에서 만들어 환경 파일에 바로
넣는다. 화면에 찍거나 명령줄에 적지 않는다.

```bash
python3 -c 'import base64, os; print("KTG_CREDENTIAL_ENCRYPTION_KEY=" + base64.urlsafe_b64encode(os.urandom(32)).decode())' >> <환경 파일>
```

- 비어 있으면 API는 뜨지만 저장이 503 `SECRET_KEY_MISSING`으로 거절된다. 저장한 키를 지우는 것은 된다.
- 형식이 틀리면 API가 뜨지 않는다.
- **DB 백업과 따로 보관한다.** 백업에는 암호문만 있다. 이 키를 잃으면 저장한 값을 되살릴 수 없어 다시 입력해야 한다.

## 암호화 키 바꾸기

1. 새 키를 앞에 붙여 `새키,옛키`로 두고 API를 다시 만든다. 새로 저장하는 값은 새 키로 암호화한다.
2. API 컨테이너에서 `ktgctl provider-keys rotate`를 돌린다. 저장한 값을 모두 새 키로 다시 암호화한다. 하나라도 풀지 못하면
   바꾸지 않고 실패한다. 끝날 때까지 화면에서 키나 RustFS 설정을 저장하지 않는다.
3. `ktgctl provider-keys rotate --check`의 끝값이 0인지, 화면에서 모든 키의 상태가 정상인지 본다.
4. 옛 키를 빼고 API를 다시 만든다. 옛 키로 만든 백업을 아직 쓸 수 있어야 하면 옛 키도 그 백업만큼 보관한다.

화면을 쓸 수 없을 때는 `ktgctl provider-keys status`로 상태를 보고 `ktgctl provider-keys clear <이름>`으로 저장한 키를 지운다.
값은 나오지 않는다.

## API를 다시 만들거나 백업을 복원한 뒤

- API 컨테이너를 다시 만들었으면 `/admin/settings`에서 키와 RustFS 설정이 전과 같은지 본다.
- DB 백업을 복원하면 저장한 키도 백업한 때로 돌아간다. 그 뒤에 지웠거나 바꾼 키는 화면에서 다시 지우거나 저장한다.

## 화면에 "읽을 수 없음"이 나올 때

| 표시 | 뜻 | 할 일 |
|---|---|---|
| `SECRET_KEY_MISSING` | 저장한 값은 있는데 암호화 키가 없다 | 암호화 키를 넣고 API를 다시 만든다 |
| `SECRET_DECRYPT_FAILED` | 암호화 키가 저장할 때와 다르다 | 맞는 키로 되돌린다. 잃었으면 저장한 키를 지우고 다시 저장한다 |

RustFS 비밀 키는 지우는 단추가 없다. 암호화 키를 잃었으면 RustFS 설정 파일에서 `secret_key_ciphertext`를 지우고 화면에서 다시
저장한다.

## 되돌리기

표는 Alembic `0041_provider_keys`가 만들고 `0042_provider_keys_common`이 열 이름(`name` → `key`)과 길이를 바꾼다. 열
이름이 다르므로 앞뒤 이미지를 함께 띄우지 않는다. 새 이미지로 되돌릴 이미지의 head까지 내린 뒤 옛 이미지로 바꾼다. 명령이
entrypoint에 묻히지 않게 `--entrypoint`로 준다.

```bash
docker run --rm --network host --env-file <DSN 파일> --entrypoint alembic <새 API 이미지> downgrade <되돌릴 이미지의 head>
```

`0041_provider_keys`까지만 내리면 저장한 키가 그대로 남는다. 그보다 더 내리면 저장한 키가 사라지므로 필요한 키는 먼저
환경 변수에 넣는다. RustFS 비밀 키를 저장했으면 옛 이미지는 암호문을 읽지 못하니 이것도 환경 변수에 넣는다.
