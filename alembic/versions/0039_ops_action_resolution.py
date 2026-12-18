"""공용 운영 콘솔(kor-travel-common Python 1.7.0)의 결과 미상 운영자 확정 열·제약·대상 색인과 감사 가드.

0036(재조회 확정)은 그대로 두고 1.7.0 `store_patch_sql` 출력 전체를 다시 실행한다. 모든 문장이
`IF NOT EXISTS`·`DROP … IF EXISTS`·`CREATE OR REPLACE`라 0036 위에서도 새 설치에서도 같은 결과다.
"""

from __future__ import annotations

from alembic import op

revision = "0039_ops_action_resolution"
down_revision = "0038_ops_failure_job_at"
branch_labels = None
depends_on = None

# kor-travel-common Python 1.7.0(py-v1.7.0, ddee2322)의 store_patch_sql 출력이다.
PATCH_SQL = (
    """ALTER TABLE ops.ops_action ADD COLUMN IF NOT EXISTS resolved_by text NULL""",
    """ALTER TABLE ops.ops_action ADD COLUMN IF NOT EXISTS resolved_request_id text NULL""",
    """ALTER TABLE ops.ops_action ADD COLUMN IF NOT EXISTS resolution_actor text NULL""",
    """ALTER TABLE ops.ops_action ADD COLUMN IF NOT EXISTS resolution_reason text NULL""",
    """ALTER TABLE ops.ops_action DROP CONSTRAINT IF EXISTS ops_action_resolved_by_check""",
    """ALTER TABLE ops.ops_action ADD CONSTRAINT ops_action_resolved_by_check CHECK (resolved_by IN ('requery', 'operator'))""",
    """ALTER TABLE ops.ops_action DROP CONSTRAINT IF EXISTS ops_action_operator_resolution""",
    """ALTER TABLE ops.ops_action ADD CONSTRAINT ops_action_operator_resolution CHECK ((resolved_by IS NOT DISTINCT FROM 'operator') = (resolution_actor IS NOT NULL) AND (resolution_reason IS NULL OR resolved_by = 'operator'))""",
    """CREATE INDEX IF NOT EXISTS ops_action_target_idx ON ops.ops_action (target_kind, target_id, created_at DESC, id DESC)""",
    """CREATE OR REPLACE FUNCTION ops.ops_action_guard() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, pg_temp AS $fn$
BEGIN
  IF TG_OP = 'DELETE' THEN
    -- 첫 시도의 진행 중 거절만(lease 안 — 만료된 시도는 효과가 있었을 수 있다)
    IF OLD.state = 'in_progress' AND OLD.attempt = 1 AND OLD.lease_until >= pg_catalog.now() THEN
      RETURN OLD;
    END IF;
    IF OLD.state = 'done' AND ((false) OR pg_catalog.pg_has_role(
         current_user, (SELECT c.relowner FROM pg_catalog.pg_class c WHERE c.oid = TG_RELID),
         'MEMBER')) THEN
      RETURN OLD;  -- 보존 삭제(purge_older_than)는 정비 역할만
    END IF;
    RAISE EXCEPTION 'ops_action: 완료된 감사 행은 지울 수 없다'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  -- 확정 표시(재조회·운영자)는 unknown → 확정 전이에서만 붙는다(위조·떼기 금지).
  IF (NEW.resolved_by IS DISTINCT FROM OLD.resolved_by
      OR NEW.resolved_request_id IS DISTINCT FROM OLD.resolved_request_id
      OR NEW.resolution_actor IS DISTINCT FROM OLD.resolution_actor
      OR NEW.resolution_reason IS DISTINCT FROM OLD.resolution_reason)
     AND NOT (OLD.state = 'done' AND OLD.result = 'unknown' AND NEW.state = 'done'
              AND NEW.result IS DISTINCT FROM 'unknown'
              AND NEW.resolved_by IN ('requery', 'operator')) THEN
    RAISE EXCEPTION 'ops_action: 확정 표시는 unknown 확정에서만 바꿀 수 있다'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  -- 정비 역할(표 소유자 아님)은 purge 전 lease 만료 시도를 unknown(202)으로 확정하는 것만 한다.
  IF (false) AND NOT pg_catalog.pg_has_role(current_user,
       (SELECT c.relowner FROM pg_catalog.pg_class c WHERE c.oid = TG_RELID), 'MEMBER') THEN
    IF OLD.state = 'in_progress' AND OLD.lease_until < pg_catalog.now()
       AND NEW.state = 'done' AND NEW.result = 'unknown' AND NEW.http_status = 202
       AND NEW.attempt = OLD.attempt AND NEW.attempt_token IS NOT DISTINCT FROM OLD.attempt_token
       AND NEW.effect IS NOT DISTINCT FROM OLD.effect
       AND NEW.reason_code IS NOT DISTINCT FROM OLD.reason_code THEN
      RETURN NEW;
    END IF;
    RAISE EXCEPTION 'ops_action: 정비 역할은 만료 시도의 unknown 확정만 할 수 있다'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  -- 같은 시도 안의 전이(renew·완료·lease 만료 확정·같은 시도의 늦은 확정): 시도·토큰 고정
  IF NEW.attempt = OLD.attempt AND NEW.attempt_token IS NOT DISTINCT FROM OLD.attempt_token
     AND ((OLD.state = 'in_progress' AND NEW.state = 'done')
          OR (OLD.state = 'in_progress' AND NEW.state = 'in_progress'
              AND OLD.lease_until >= pg_catalog.now())  -- 만료된 lease는 되살리지 않는다
          OR (OLD.state = 'done' AND OLD.result = 'unknown' AND NEW.state = 'done')) THEN
    RETURN NEW;
  END IF;
  -- recover: unknown → 새 시도(시도 +1, 새 토큰)
  IF OLD.state = 'done' AND OLD.result = 'unknown' AND NEW.state = 'in_progress'
     AND NEW.attempt = OLD.attempt + 1
     AND NEW.attempt_token IS DISTINCT FROM OLD.attempt_token THEN
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'ops_action: 허용되지 않는 상태 전이 % → %', OLD.state, NEW.state
    USING ERRCODE = 'insufficient_privilege';
END
$fn$""",
)

# kor-travel-common Python 1.8.0(06e972e5)의 store_patch_downgrade_sql 출력이다 — 1.7.0 store_patch_sql의
# 역연산(dev10 열 `resolved_by`·`resolved_request_id`는 0036 것이라 남긴다).
DOWNGRADE_SQL = (
    """LOCK TABLE ops.ops_action IN ACCESS EXCLUSIVE MODE""",
    """DO $guard$
BEGIN
  IF EXISTS (SELECT 1 FROM ops.ops_action WHERE resolved_by = 'operator') THEN
    RAISE EXCEPTION 'ops_action: 운영자 확정 행이 있어 1.7.0 패치를 되돌릴 수 없다(감사 기록 손실)'
      USING ERRCODE = 'object_not_in_prerequisite_state',
            HINT = '운영자 확정 행(resolved_by = operator)을 보존·정리한 뒤 다시 실행한다';
  END IF;
END
$guard$""",
    """CREATE OR REPLACE FUNCTION ops.ops_action_guard() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, pg_temp AS $fn$
BEGIN
  IF TG_OP = 'DELETE' THEN
    -- 첫 시도의 진행 중 거절만(lease 안 — 만료된 시도는 효과가 있었을 수 있다)
    IF OLD.state = 'in_progress' AND OLD.attempt = 1 AND OLD.lease_until >= pg_catalog.now() THEN
      RETURN OLD;
    END IF;
    IF OLD.state = 'done' AND ((false) OR pg_catalog.pg_has_role(
         current_user, (SELECT c.relowner FROM pg_catalog.pg_class c WHERE c.oid = TG_RELID),
         'MEMBER')) THEN
      RETURN OLD;  -- 보존 삭제(purge_older_than)는 정비 역할만
    END IF;
    RAISE EXCEPTION 'ops_action: 완료된 감사 행은 지울 수 없다'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  -- 재조회 확정 표시는 unknown → 확정 전이에서만 붙는다(위조·떼기 금지).
  IF (NEW.resolved_by IS DISTINCT FROM OLD.resolved_by
      OR NEW.resolved_request_id IS DISTINCT FROM OLD.resolved_request_id)
     AND NOT (OLD.state = 'done' AND OLD.result = 'unknown' AND NEW.state = 'done'
              AND NEW.result IS DISTINCT FROM 'unknown' AND NEW.resolved_by = 'requery') THEN
    RAISE EXCEPTION 'ops_action: 재조회 확정 표시는 unknown 확정에서만 바꿀 수 있다'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  -- 정비 역할(표 소유자 아님)은 purge 전 lease 만료 시도를 unknown(202)으로 확정하는 것만 한다.
  IF (false) AND NOT pg_catalog.pg_has_role(current_user,
       (SELECT c.relowner FROM pg_catalog.pg_class c WHERE c.oid = TG_RELID), 'MEMBER') THEN
    IF OLD.state = 'in_progress' AND OLD.lease_until < pg_catalog.now()
       AND NEW.state = 'done' AND NEW.result = 'unknown' AND NEW.http_status = 202
       AND NEW.attempt = OLD.attempt AND NEW.attempt_token IS NOT DISTINCT FROM OLD.attempt_token
       AND NEW.effect IS NOT DISTINCT FROM OLD.effect
       AND NEW.reason_code IS NOT DISTINCT FROM OLD.reason_code THEN
      RETURN NEW;
    END IF;
    RAISE EXCEPTION 'ops_action: 정비 역할은 만료 시도의 unknown 확정만 할 수 있다'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  -- 같은 시도 안의 전이(renew·완료·lease 만료 확정·같은 시도의 늦은 확정): 시도·토큰 고정
  IF NEW.attempt = OLD.attempt AND NEW.attempt_token IS NOT DISTINCT FROM OLD.attempt_token
     AND ((OLD.state = 'in_progress' AND NEW.state = 'done')
          OR (OLD.state = 'in_progress' AND NEW.state = 'in_progress'
              AND OLD.lease_until >= pg_catalog.now())  -- 만료된 lease는 되살리지 않는다
          OR (OLD.state = 'done' AND OLD.result = 'unknown' AND NEW.state = 'done')) THEN
    RETURN NEW;
  END IF;
  -- recover: unknown → 새 시도(시도 +1, 새 토큰)
  IF OLD.state = 'done' AND OLD.result = 'unknown' AND NEW.state = 'in_progress'
     AND NEW.attempt = OLD.attempt + 1
     AND NEW.attempt_token IS DISTINCT FROM OLD.attempt_token THEN
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'ops_action: 허용되지 않는 상태 전이 % → %', OLD.state, NEW.state
    USING ERRCODE = 'insufficient_privilege';
END
$fn$""",
    """DROP INDEX IF EXISTS ops.ops_action_target_idx""",
    """ALTER TABLE ops.ops_action DROP CONSTRAINT IF EXISTS ops_action_operator_resolution""",
    """ALTER TABLE ops.ops_action DROP CONSTRAINT IF EXISTS ops_action_resolved_by_check""",
    """ALTER TABLE ops.ops_action ADD CONSTRAINT ops_action_resolved_by_check CHECK (resolved_by IN ('requery'))""",
    """ALTER TABLE ops.ops_action DROP COLUMN IF EXISTS resolution_reason""",
    """ALTER TABLE ops.ops_action DROP COLUMN IF EXISTS resolution_actor""",
)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    for statement in PATCH_SQL:
        op.execute(statement)


def downgrade() -> None:
    """1.7.0 patch를 되돌려 0036(dev10) 모양으로 돌린다(앱을 내린 뒤 실행).

    운영자 확정 행(`resolved_by = 'operator'`)이 있으면 감사 기록을 잃으므로 55000으로 거절한다.
    첫 문장이 `ops_action`을 잠그므로 alembic transaction 하나 안에서 실행한다.
    """
    op.execute("SET LOCAL lock_timeout = '5s'")
    for statement in DOWNGRADE_SQL:
        op.execute(statement)
