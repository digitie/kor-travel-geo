# 정기 백업 일정 관리

정기 백업은 Dagster 일정 `scheduled_backup`이 15분마다 API에 "지금 백업할 때인가"를 묻고, 할 때이면
`db_backup`을 실행하는 구조다. 그래서 `scheduled_backup`의 실행이 성공했다는 것은 점검을 마쳤다는 뜻이고,
백업이 생겼다는 뜻은 아니다. 일정이 꺼지면 실패한 실행도 남지 않는다.

## 백업을 잠시 멈출 때

Dagster 일정은 켜 둔 채 API 환경변수 두 개를 넣고 API를 다시 만든다. 하나만 넣거나 시간대를 빼면 API가 뜨지 않는다.

| 환경변수 | 값 |
|---|---|
| `KTG_BACKUP_SCHEDULE_PAUSE_UNTIL` | 끝나는 시각. 시간대를 함께 적는다(예: `2027-01-05T09:00:00+09:00`) |
| `KTG_BACKUP_SCHEDULE_PAUSE_REASON` | 멈추는 까닭, 200자 이내 |

- 그 시각이 지나면 다음 점검에서 백업이 저절로 다시 시작한다. 일정을 다시 켜는 일을 기억하거나 따로 예약하지 않아도 된다.
- 멈춘 동안 `GET /v1/admin/backups/scheduled/status`는 `reason=paused`와 `paused_until`, `pause_reason`을 준다.
- `GeoBackupStale` 경보는 끝나는 시각부터 다시 센다.
- 이미 실행 중인 백업은 멈추지 않는다. 수동 백업도 막지 않는다.
- 일찍 다시 시작하려면 두 값을 비우고 API를 다시 만든다.

## 배포 전후 일정 확인

배포하면서 일정을 멈췄다면 배포가 실패해도 원래대로 되돌려야 한다. 배포 명령을 아래처럼 감싸면 배포 전 상태를 적어 두고,
배포가 끝난 뒤(실패해도) 같은지 확인한다. 하나라도 다르면 종료 코드 1로 끝난다.

```bash
export KTG_DAGSTER_URL=<Dagster webserver 주소>
python3 scripts/dagster_schedule_state.py run --out <새 상태 파일> -- <배포 명령>
```

배포를 여러 단계로 나눠 한다면 처음과 끝에 따로 실행한다.

```bash
python3 scripts/dagster_schedule_state.py save --out <새 상태 파일>
# 일정 멈춤 → 실행 중인 작업이 끝나기를 기다림 → 교체 → 일정 되돌림
python3 scripts/dagster_schedule_state.py check --before <그 파일>
```

- 이 스크립트는 상태를 읽기만 한다. 멈추고 되돌리는 일은 배포 도구가 한다.
- 처음에 "이미 꺼져 있는 것"을 보여 준다. 앞선 배포가 되돌리지 못한 것이 아닌지 확인한다.
- 종료 코드 2는 Dagster를 읽지 못했다는 뜻이다. 같다고 보지 말고 다시 확인한다.
- 새 버전에서 생긴 일정은 다른 것으로 세지 않고 이름만 알려 준다.
- 코드 서버만 바꿀 때 일정이 켜진 채여도 확인한다. 교체 중에 일정 정의를 읽지 못하는 시간이 있어 최대 180초 기다린다(`--wait`).

## `GeoBackupStale` 경보가 울릴 때

사용할 수 있는 마지막 백업이 정해 둔 간격의 2배보다 오래됐을 때 울린다. 수동 백업도 센다.

1. `GET /v1/admin/backups/scheduled/status`의 `reason`을 본다.
   - `due`나 `due_initial`이 계속되면 점검이 오지 않는 것이다. `scheduled_backup` 일정과 Dagster daemon이 켜져 있는지 본다.
   - `backoff`이면 `db_backup`이 실패하고 있다. 최근 실행의 오류를 본다. 디스크 부족은 실행 로그의 `disk preflight` 줄에
     필요한 크기와 남은 크기가 있다.
   - `in_progress`가 오래 이어지면 실행 중인 `db_backup`이 멈췄는지 본다.
   - `disabled`이면 이 경보는 울리지 않는다.
2. 원인을 고친 뒤 다음 점검(15분 이내)을 기다리거나 관리 화면에서 백업을 한 번 실행한다.
3. 새 백업이 `available`이 되면 경보가 풀린다. 끝난 백업에는 사전 점검의 크기 값이 `manifest.disk_preflight`에 남는다.

백업 파일이 있다는 것만으로 복원된다고 볼 수는 없다. 복원 확인은 [복원 드릴 런북](restore-drill-runbook.md)을 따른다.
