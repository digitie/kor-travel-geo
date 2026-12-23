-- Generated mirror of src/kortravelgeo/infra/sql.py for review/DBA use.

CREATE SCHEMA IF NOT EXISTS x_extension;
CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA x_extension;
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA x_extension;
CREATE EXTENSION IF NOT EXISTS unaccent WITH SCHEMA x_extension;
CREATE EXTENSION IF NOT EXISTS pg_stat_statements WITH SCHEMA x_extension;
SET search_path = public, x_extension;

CREATE TABLE IF NOT EXISTS tl_juso_text (
  bd_mgt_sn       TEXT PRIMARY KEY,
  sig_cd          TEXT NOT NULL,
  ctp_kor_nm      TEXT,
  sig_kor_nm      TEXT,
  emd_kor_nm      TEXT,
  li_kor_nm       TEXT,
  bjd_cd          TEXT NOT NULL,
  adm_cd          TEXT,
  adm_kor_nm      TEXT,
  rn_cd           TEXT NOT NULL,
  rncode_full     TEXT GENERATED ALWAYS AS (sig_cd || rn_cd) STORED,
  rn              TEXT,
  rn_nrm          TEXT GENERATED ALWAYS AS (
    regexp_replace(COALESCE(rn, ''), '\s+', '', 'g')
  ) STORED,
  buld_se_cd      TEXT,
  buld_mnnm       INTEGER,
  buld_slno       INTEGER,
  buld_nm         TEXT,
  buld_nm_nrm     TEXT GENERATED ALWAYS AS (
    regexp_replace(COALESCE(buld_nm, ''), '\s+', '', 'g')
  ) STORED,
  mntn_yn         CHAR(1),
  lnbr_mnnm       INTEGER,
  lnbr_slno       INTEGER,
  zip_no          TEXT,
  pnu             TEXT GENERATED ALWAYS AS (
    CASE
      WHEN bjd_cd IS NULL
        OR mntn_yn IS NULL
        OR mntn_yn NOT IN ('0', '1')
        OR lnbr_mnnm IS NULL
      THEN NULL
      ELSE bjd_cd
        || CASE WHEN mntn_yn = '1' THEN '2' ELSE '1' END
        || lpad(lnbr_mnnm::text, 4, '0')
        || lpad(COALESCE(lnbr_slno, 0)::text, 4, '0')
    END
  ) STORED,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (char_length(bd_mgt_sn) BETWEEN 25 AND 26),
  CHECK (char_length(sig_cd) = 5),
  CHECK (char_length(rn_cd) = 7),
  CHECK (char_length(bjd_cd) = 10)
);

CREATE TABLE IF NOT EXISTS tl_juso_parcel_link (
  bd_mgt_sn       TEXT NOT NULL REFERENCES tl_juso_text(bd_mgt_sn) ON DELETE CASCADE,
  pnu             TEXT NOT NULL,
  bjd_cd          TEXT NOT NULL,
  mntn_yn         CHAR(1) NOT NULL,
  lnbr_mnnm       INTEGER NOT NULL,
  lnbr_slno       INTEGER NOT NULL DEFAULT 0,
  sig_cd          TEXT NOT NULL,
  rn_cd           TEXT NOT NULL,
  rncode_full     TEXT GENERATED ALWAYS AS (sig_cd || rn_cd) STORED,
  buld_se_cd      TEXT,
  buld_mnnm       INTEGER,
  buld_slno       INTEGER,
  source_kind     TEXT NOT NULL CHECK (source_kind IN ('jibun_full','daily_lnbr')),
  source_file     TEXT,
  source_yyyymm   TEXT,
  last_mvmn_de    TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (bd_mgt_sn, pnu),
  CHECK (char_length(bd_mgt_sn) BETWEEN 25 AND 26),
  CHECK (char_length(pnu) = 19),
  CHECK (char_length(bjd_cd) = 10),
  CHECK (mntn_yn IN ('0', '1')),
  CHECK (lnbr_mnnm >= 0),
  CHECK (lnbr_slno >= 0),
  CHECK (char_length(sig_cd) = 5),
  CHECK (char_length(rn_cd) = 7)
);

CREATE TABLE IF NOT EXISTS tl_locsum_entrc (
  sig_cd          TEXT NOT NULL,
  ent_man_no      BIGINT NOT NULL,
  bd_mgt_sn       TEXT,
  bjd_cd          TEXT NOT NULL,
  ctp_kor_nm      TEXT,
  sig_kor_nm      TEXT,
  emd_kor_nm      TEXT,
  rn_cd           TEXT NOT NULL,
  rncode_full     TEXT GENERATED ALWAYS AS (sig_cd || rn_cd) STORED,
  rn              TEXT,
  buld_se_cd      TEXT,
  buld_mnnm       INTEGER,
  buld_slno       INTEGER,
  zip_no          TEXT,
  buld_use        TEXT,
  ent_se_cd       CHAR(1),
  adm_kor_nm      TEXT,
  geom            geometry(Point, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (sig_cd, ent_man_no)
);

CREATE TABLE IF NOT EXISTS tl_roadaddr_entrc (
  bd_mgt_sn       TEXT NOT NULL,
  bjd_cd          TEXT NOT NULL,
  ctp_kor_nm      TEXT,
  sig_kor_nm      TEXT,
  emd_kor_nm      TEXT,
  li_kor_nm       TEXT,
  sig_cd          TEXT NOT NULL,
  rn_cd           TEXT NOT NULL,
  rncode_full     TEXT GENERATED ALWAYS AS (sig_cd || rn_cd) STORED,
  rn              TEXT,
  buld_se_cd      TEXT,
  buld_mnnm       INTEGER,
  buld_slno       INTEGER,
  zip_no          TEXT,
  notice_de       TEXT,
  raw_col_13      TEXT,
  ent_man_no      BIGINT,
  ent_source_cd   TEXT NOT NULL,
  ent_detail_cd   TEXT NOT NULL,
  geom            geometry(Point, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (bd_mgt_sn),
  CHECK (char_length(bd_mgt_sn) BETWEEN 25 AND 26),
  CHECK (char_length(bjd_cd) = 10),
  CHECK (char_length(sig_cd) = 5),
  CHECK (char_length(rn_cd) = 7),
  CHECK (zip_no IS NULL OR char_length(zip_no) = 5),
  CHECK (notice_de IS NULL OR char_length(notice_de) = 8)
);

CREATE TABLE IF NOT EXISTS tl_navi_buld_centroid (
  bd_mgt_sn       TEXT PRIMARY KEY,
  bjd_cd          TEXT,
  ctp_kor_nm      TEXT,
  sig_kor_nm      TEXT,
  emd_kor_nm      TEXT,
  sig_cd          TEXT,
  rn_cd           TEXT,
  rncode_full     TEXT GENERATED ALWAYS AS (
    CASE WHEN sig_cd IS NULL OR rn_cd IS NULL THEN NULL ELSE sig_cd || rn_cd END
  ) STORED,
  rn              TEXT,
  buld_se_cd      TEXT,
  buld_mnnm       INTEGER,
  buld_slno       INTEGER,
  zip_no          TEXT,
  buld_nm         TEXT,
  sigungu_buld_nm TEXT,
  sigungu_buld_nm_nrm TEXT GENERATED ALWAYS AS (
    regexp_replace(COALESCE(sigungu_buld_nm, ''), '\s+', '', 'g')
  ) STORED,
  buld_use        TEXT,
  adm_cd          TEXT,
  adm_kor_nm      TEXT,
  centroid_5179   geometry(Point, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tl_navi_entrc (
  sig_cd          TEXT NOT NULL,
  entry_no        BIGINT NOT NULL,
  bd_mgt_sn       TEXT,
  bjd_cd          TEXT,
  rn_cd           TEXT NOT NULL,
  rncode_full     TEXT GENERATED ALWAYS AS (sig_cd || rn_cd) STORED,
  buld_se_cd      TEXT,
  buld_mnnm       INTEGER,
  buld_slno       INTEGER,
  kind            TEXT NOT NULL CHECK (kind IN ('navi','vehicle','parcel','aux')),
  geom            geometry(Point, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (sig_cd, entry_no)
);

CREATE TABLE IF NOT EXISTS tl_scco_ctprvn (
  ctprvn_cd       TEXT PRIMARY KEY,
  ctp_kor_nm      TEXT,
  geom            geometry(MultiPolygon, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tl_scco_sig (
  sig_cd          TEXT PRIMARY KEY,
  sig_kor_nm      TEXT,
  geom            geometry(MultiPolygon, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tl_scco_emd (
  emd_cd          TEXT PRIMARY KEY,
  emd_kor_nm      TEXT,
  geom            geometry(MultiPolygon, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tl_scco_li (
  li_cd           TEXT PRIMARY KEY,
  li_kor_nm       TEXT,
  geom            geometry(MultiPolygon, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS region_radius_parts (
  level           TEXT NOT NULL CHECK (level IN ('sido','sigungu','emd')),
  code            TEXT NOT NULL,
  name            TEXT,
  parent_sido_cd  TEXT,
  parent_sig_cd   TEXT,
  part_no         INTEGER NOT NULL,
  geom            geometry(Geometry, 5179) NOT NULL,
  refreshed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (level, code, part_no)
);

CREATE TABLE IF NOT EXISTS tl_kodis_bas (
  bas_mgt_sn      TEXT PRIMARY KEY,
  bas_id          TEXT,
  geom            geometry(MultiPolygon, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tl_sppn_makarea (
  sig_cd          TEXT NOT NULL,
  makarea_id      TEXT NOT NULL,
  ntfc_yn         TEXT,
  makarea_nm      TEXT,
  ntfc_de         TEXT,
  mvm_res_cd      TEXT,
  mvmn_resn       TEXT,
  opert_de        TEXT,
  makarea_ar      NUMERIC(12,3),
  mvmn_desc       TEXT,
  geom            geometry(MultiPolygon, 5179) NOT NULL,
  source_file     TEXT NOT NULL,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (sig_cd, makarea_id),
  CHECK (char_length(sig_cd) = 5),
  CHECK (btrim(makarea_id) <> '')
);

CREATE TABLE IF NOT EXISTS tl_spbd_buld_polygon (
  bd_mgt_sn       TEXT PRIMARY KEY,
  sig_cd          TEXT,
  emd_cd          TEXT,
  li_cd           TEXT,
  bjd_cd          TEXT GENERATED ALWAYS AS (
    CASE
      WHEN NULLIF(sig_cd, '') IS NULL OR NULLIF(emd_cd, '') IS NULL THEN NULL
      ELSE sig_cd || emd_cd || COALESCE(NULLIF(li_cd, ''), '00')
    END
  ) STORED,
  rds_sig_cd      TEXT,
  rn_cd           TEXT,
  rncode_full     TEXT GENERATED ALWAYS AS (
    CASE
      WHEN NULLIF(rds_sig_cd, '') IS NULL OR NULLIF(rn_cd, '') IS NULL THEN NULL
      ELSE rds_sig_cd || rn_cd
    END
  ) STORED,
  buld_se_cd      TEXT,
  buld_mnnm       INTEGER,
  buld_slno       INTEGER,
  geom            geometry(MultiPolygon, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tl_sprd_manage (
  sig_cd          TEXT NOT NULL,
  rds_man_no      TEXT NOT NULL,
  rn_cd           TEXT,
  rncode_full     TEXT GENERATED ALWAYS AS (
    CASE
      WHEN NULLIF(sig_cd, '') IS NULL OR NULLIF(rn_cd, '') IS NULL THEN NULL
      ELSE sig_cd || rn_cd
    END
  ) STORED,
  rn              TEXT,
  geom            geometry(MultiLineString, 5179),
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (sig_cd, rds_man_no)
);

CREATE TABLE IF NOT EXISTS tl_sprd_intrvl (
  sig_cd          TEXT NOT NULL,
  rds_man_no      TEXT NOT NULL,
  bsi_int_sn      TEXT NOT NULL,
  start_bsi_no    TEXT,
  end_bsi_no      TEXT,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (sig_cd, rds_man_no, bsi_int_sn)
);

CREATE TABLE IF NOT EXISTS tl_sprd_rw (
  sig_cd          TEXT NOT NULL,
  rw_sn           TEXT NOT NULL,
  rds_man_no      TEXT,
  geom            geometry(MultiPolygon, 5179) NOT NULL,
  source_file     TEXT,
  source_yyyymm   TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (sig_cd, rw_sn)
);

CREATE TABLE IF NOT EXISTS postal_pobox (
  bd_mgt_sn       TEXT PRIMARY KEY,
  zip_no          TEXT NOT NULL,
  rn_code         TEXT,
  pobox_kind      TEXT CHECK (pobox_kind IN ('PO','PG')),
  pobox_name      TEXT,
  pobox_no_mn     INTEGER,
  pobox_no_sl     INTEGER DEFAULT 0,
  si_nm           TEXT,
  sgg_nm          TEXT,
  emd_nm          TEXT,
  bjd_cd          TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS postal_bulk_delivery (
  bulk_id         BIGSERIAL PRIMARY KEY,
  zip_no          TEXT NOT NULL,
  bd_mgt_sn       TEXT,
  bulk_name       TEXT NOT NULL,
  detail          TEXT,
  loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS load_manifest (
  table_name        TEXT PRIMARY KEY,
  last_full_load_at TIMESTAMPTZ,
  last_delta_at     TIMESTAMPTZ,
  last_mvmn_de      TEXT,
  row_count         BIGINT NOT NULL DEFAULT 0,
  source_zip        TEXT,
  source_checksum   TEXT,
  source_yyyymm     TEXT,
  source_set        JSONB,
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS load_codes (
  code              TEXT PRIMARY KEY,
  action            TEXT NOT NULL CHECK (action IN ('insert','update','delete')),
  note              TEXT
);

INSERT INTO load_codes(code, action) VALUES
  ('31','insert'), ('33','insert'),
  ('34','update'), ('35','update'), ('36','update'),
  ('63','delete'), ('64','delete')
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS load_jobs (
  job_id            TEXT PRIMARY KEY,
  kind              TEXT NOT NULL,
  payload           JSONB NOT NULL,
  state             TEXT NOT NULL CHECK (state IN ('queued','running','done','failed','cancelled')),
  load_batch_id     TEXT,
  parent_job_id     TEXT,
  progress          NUMERIC(5,4) NOT NULL DEFAULT 0.0 CHECK (progress >= 0 AND progress <= 1),
  current_stage     TEXT,
  source_yyyymm     TEXT,
  source_set        JSONB,
  source_checksum   TEXT,
  error_message     TEXT,
  log_tail          JSONB NOT NULL DEFAULT '[]'::jsonb,
  payload_summary   JSONB,
  started_at        TIMESTAMPTZ,
  finished_at       TIMESTAMPTZ,
  heartbeat_at      TIMESTAMPTZ,
  executor          TEXT NOT NULL DEFAULT 'dagster'
                      CHECK (executor IN ('api_in_process','dagster')),
  orchestrator_run_id TEXT,
  lease_expires_at  TIMESTAMPTZ,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS load_consistency_reports (
  report_id         TEXT PRIMARY KEY,
  scope             TEXT NOT NULL,
  started_at        TIMESTAMPTZ NOT NULL,
  finished_at       TIMESTAMPTZ,
  source_set        JSONB NOT NULL,
  cases             JSONB NOT NULL,
  severity_max      TEXT NOT NULL CHECK (severity_max IN ('OK','INFO','WARN','ERROR')),
  generated_by      TEXT
);

CREATE TABLE IF NOT EXISTS geo_cache (
  cache_key         TEXT PRIMARY KEY,
  service           TEXT NOT NULL,
  payload           JSONB NOT NULL,
  hit_count         BIGINT NOT NULL DEFAULT 0,
  last_hit_at       TIMESTAMPTZ,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at        TIMESTAMPTZ NOT NULL
);

CREATE SCHEMA IF NOT EXISTS ops;

CREATE TABLE IF NOT EXISTS ops.audit_events (
  audit_event_id    UUID PRIMARY KEY,
  occurred_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  actor_type        TEXT NOT NULL CHECK (actor_type IN ('system','cli','api','ui','scheduler')),
  actor_id          TEXT,
  client_ip_hash    TEXT,
  user_agent_hash   TEXT,
  request_id        TEXT,
  trace_id          TEXT,
  action            TEXT NOT NULL,
  resource_type     TEXT,
  resource_id       TEXT,
  job_id            TEXT REFERENCES load_jobs(job_id) ON DELETE NO ACTION,
  outcome           TEXT NOT NULL CHECK (outcome IN ('started','succeeded','failed','cancelled','denied')),
  error_code        TEXT,
  payload_redacted  JSONB NOT NULL DEFAULT '{}'::jsonb,
  payload_hash      TEXT NOT NULL CHECK (char_length(payload_hash) = 64),
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION ops.audit_events_append_only()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  RAISE EXCEPTION 'ops.audit_events is append-only';
END;
$$;

DROP TRIGGER IF EXISTS trg_ops_audit_events_append_only ON ops.audit_events;
CREATE TRIGGER trg_ops_audit_events_append_only
  BEFORE UPDATE OR DELETE ON ops.audit_events
  FOR EACH ROW EXECUTE FUNCTION ops.audit_events_append_only();

-- 공용 운영 콘솔 Dagster 브리지 산출(T-329, common ops-console §6.1·§8). geo 소유 DDL.
CREATE TABLE IF NOT EXISTS ops.ops_run_summary (
  run_id        TEXT PRIMARY KEY,
  job_key       TEXT NOT NULL,
  status        TEXT NOT NULL,
  trigger_kind  TEXT NOT NULL
                CHECK (trigger_kind IN ('schedule','sensor','action','reexecution','manual')),
  trigger_name  TEXT,
  parent_run_id TEXT,
  started_at    TIMESTAMPTZ,
  ended_at      TIMESTAMPTZ,
  duration_ms   BIGINT CHECK (duration_ms IS NULL OR duration_ms >= 0),
  signature     TEXT,
  max_cpu_pct   DOUBLE PRECISION,
  max_rss_bytes BIGINT,
  recorded_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ops.ops_failure_signature (
  signature       TEXT PRIMARY KEY,
  components      JSONB NOT NULL,
  job_keys        TEXT[] NOT NULL,
  first_seen_at   TIMESTAMPTZ NOT NULL,
  last_seen_at    TIMESTAMPTZ NOT NULL,
  count_total     BIGINT NOT NULL CHECK (count_total >= 1),
  last_run_id     TEXT NOT NULL,
  sample_message  TEXT,
  state           TEXT NOT NULL CHECK (state IN ('open','acked','resolved')),
  ack_by          TEXT,
  ack_at          TIMESTAMPTZ,
  ack_memo        TEXT,
  mute_until      TIMESTAMPTZ,
  last_alerted_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS ops.ops_failure_occurrence (
  run_id    TEXT PRIMARY KEY,
  signature TEXT NOT NULL REFERENCES ops.ops_failure_signature(signature) ON DELETE CASCADE,
  job_key   TEXT NOT NULL,
  at        TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS ops.ops_alert_delivery (
  delivery_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  signature       TEXT NOT NULL REFERENCES ops.ops_failure_signature(signature) ON DELETE CASCADE,
  run_id          TEXT NOT NULL,
  channel         TEXT NOT NULL,
  status          TEXT NOT NULL CHECK (status IN ('pending','sent','failed','suppressed')),
  attempts        SMALLINT NOT NULL DEFAULT 0,
  error_code      TEXT,
  next_attempt_at TIMESTAMPTZ,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  sent_at         TIMESTAMPTZ,
  CONSTRAINT ops_alert_delivery_once UNIQUE (signature, run_id, channel)
);

CREATE TABLE IF NOT EXISTS ops.dataset_snapshots (
  dataset_snapshot_id         UUID PRIMARY KEY,
  state                       TEXT NOT NULL CHECK (state IN ('building','validated','rejected','released','retired')),
  parent_dataset_snapshot_id  UUID REFERENCES ops.dataset_snapshots(dataset_snapshot_id) ON DELETE SET NULL,
  source_set                  JSONB NOT NULL DEFAULT '{}'::jsonb,
  source_set_hash             TEXT NOT NULL CHECK (char_length(source_set_hash) = 64),
  git_commit                  TEXT,
  alembic_revision            TEXT,
  postgres_version            TEXT,
  postgis_version             TEXT,
  row_counts                  JSONB NOT NULL DEFAULT '{}'::jsonb,
  table_stats_artifact_id     UUID,
  consistency_report_id       TEXT REFERENCES load_consistency_reports(report_id) ON DELETE SET NULL,
  performance_artifact_id     UUID,
  backup_artifact_id          UUID,
  source_match_set_id         UUID,
  created_by_job_id           TEXT REFERENCES load_jobs(job_id) ON DELETE SET NULL,
  created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
  validated_at                TIMESTAMPTZ,
  data_fingerprint            TEXT
);

CREATE TABLE IF NOT EXISTS ops.serving_releases (
  serving_release_id          UUID PRIMARY KEY,
  dataset_snapshot_id         UUID NOT NULL REFERENCES ops.dataset_snapshots(dataset_snapshot_id) ON DELETE RESTRICT,
  state                       TEXT NOT NULL CHECK (state IN ('pending','active','superseded','rolled_back','failed')),
  release_kind                TEXT NOT NULL CHECK (release_kind IN ('full_load','daily_delta','restore','manual_rebuild','rollback')),
  previous_serving_release_id UUID REFERENCES ops.serving_releases(serving_release_id) ON DELETE SET NULL,
  rollback_target_serving_release_id
                              UUID REFERENCES ops.serving_releases(serving_release_id) ON DELETE SET NULL,
  mv_name                     TEXT NOT NULL DEFAULT 'mv_geocode_target',
  mv_hash                     TEXT,
  consistency_gate            JSONB NOT NULL DEFAULT '{}'::jsonb,
  performance_gate            JSONB NOT NULL DEFAULT '{}'::jsonb,
  activated_by_job_id         TEXT REFERENCES load_jobs(job_id) ON DELETE SET NULL,
  activated_at                TIMESTAMPTZ,
  notes                       TEXT,
  created_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ops.artifacts (
  artifact_id                 UUID PRIMARY KEY,
  artifact_type               TEXT NOT NULL CHECK (artifact_type IN (
                                'db_backup','db_restore_log','consistency_report',
                                'data_quality_export','perf_report','source_inventory',
                                'schema_diff','openapi_snapshot','other'
                              )),
  state                       TEXT NOT NULL CHECK (state IN ('creating','available','failed','deleted','expired')),
  storage_kind                TEXT NOT NULL CHECK (storage_kind IN ('local_file','s3','gcs','none')),
  storage_uri                 TEXT,
  display_name                TEXT,
  media_type                  TEXT,
  compression                 TEXT,
  size_bytes                  BIGINT CHECK (size_bytes IS NULL OR size_bytes >= 0),
  sha256                      TEXT CHECK (sha256 IS NULL OR char_length(sha256) = 64),
  retention_class             TEXT,
  expires_at                  TIMESTAMPTZ,
  job_id                      TEXT REFERENCES load_jobs(job_id) ON DELETE SET NULL,
  dataset_snapshot_id         UUID REFERENCES ops.dataset_snapshots(dataset_snapshot_id) ON DELETE SET NULL,
  serving_release_id          UUID REFERENCES ops.serving_releases(serving_release_id) ON DELETE SET NULL,
  manifest                    JSONB NOT NULL DEFAULT '{}'::jsonb,
  download_token_hash         TEXT,
  callback_url                TEXT,
  callback_state              TEXT,
  created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at                 TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS ops.maintenance_windows (
  maintenance_window_id       UUID PRIMARY KEY,
  kind                        TEXT NOT NULL CHECK (kind IN ('full_load','restore','schema_migration','mv_refresh','read_only','exclusive')),
  state                       TEXT NOT NULL CHECK (state IN ('scheduled','active','ending','ended','cancelled','failed')),
  starts_at                   TIMESTAMPTZ,
  ends_at                     TIMESTAMPTZ,
  actual_started_at           TIMESTAMPTZ,
  actual_ended_at             TIMESTAMPTZ,
  reason                      TEXT NOT NULL,
  requested_by                TEXT,
  approved_by                 TEXT,
  confirmation_hash           TEXT NOT NULL CHECK (char_length(confirmation_hash) = 64),
  blocks                      JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_by_job_id           TEXT REFERENCES load_jobs(job_id) ON DELETE SET NULL,
  closed_by_job_id            TEXT REFERENCES load_jobs(job_id) ON DELETE SET NULL,
  created_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ops.table_stats_snapshots (
  table_stats_snapshot_id     UUID PRIMARY KEY,
  dataset_snapshot_id         UUID REFERENCES ops.dataset_snapshots(dataset_snapshot_id) ON DELETE SET NULL,
  captured_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
  schema_name                 TEXT NOT NULL,
  object_name                 TEXT NOT NULL,
  object_kind                 TEXT NOT NULL CHECK (object_kind IN ('table','materialized_view','index','toast','other')),
  estimated_rows              BIGINT CHECK (estimated_rows IS NULL OR estimated_rows >= 0),
  exact_rows                  BIGINT CHECK (exact_rows IS NULL OR exact_rows >= 0),
  total_bytes                 BIGINT CHECK (total_bytes IS NULL OR total_bytes >= 0),
  table_bytes                 BIGINT CHECK (table_bytes IS NULL OR table_bytes >= 0),
  index_bytes                 BIGINT CHECK (index_bytes IS NULL OR index_bytes >= 0),
  toast_bytes                 BIGINT CHECK (toast_bytes IS NULL OR toast_bytes >= 0),
  dead_tuples                 BIGINT CHECK (dead_tuples IS NULL OR dead_tuples >= 0),
  last_vacuum                 TIMESTAMPTZ,
  last_analyze                TIMESTAMPTZ,
  stats                       JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS ops.pg_stat_statements_snapshots (
  pg_stat_snapshot_id         UUID PRIMARY KEY,
  captured_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
  rank                        INTEGER NOT NULL CHECK (rank >= 1),
  queryid                     TEXT,
  query_fingerprint           TEXT NOT NULL CHECK (char_length(query_fingerprint) BETWEEN 1 AND 64),
  operation                   TEXT NOT NULL CHECK (char_length(operation) BETWEEN 1 AND 32),
  calls                       BIGINT NOT NULL CHECK (calls >= 0),
  total_exec_time_ms          DOUBLE PRECISION NOT NULL CHECK (total_exec_time_ms >= 0),
  mean_exec_time_ms           DOUBLE PRECISION NOT NULL CHECK (mean_exec_time_ms >= 0),
  max_exec_time_ms            DOUBLE PRECISION NOT NULL CHECK (max_exec_time_ms >= 0),
  rows_returned               BIGINT NOT NULL CHECK (rows_returned >= 0),
  shared_blks_hit             BIGINT NOT NULL DEFAULT 0 CHECK (shared_blks_hit >= 0),
  shared_blks_read            BIGINT NOT NULL DEFAULT 0 CHECK (shared_blks_read >= 0),
  temp_blks_read              BIGINT NOT NULL DEFAULT 0 CHECK (temp_blks_read >= 0),
  temp_blks_written           BIGINT NOT NULL DEFAULT 0 CHECK (temp_blks_written >= 0),
  query_preview               TEXT NOT NULL CHECK (char_length(query_preview) BETWEEN 1 AND 500),
  stats                       JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS ops.slow_observability_samples (
  slow_sample_id              UUID PRIMARY KEY,
  captured_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
  sample_type                 TEXT NOT NULL CHECK (
                                sample_type IN ('api_request','db_query','overload')
                              ),
  method                      TEXT,
  route                       TEXT,
  status_code                 INTEGER,
  elapsed_ms                  DOUBLE PRECISION NOT NULL CHECK (elapsed_ms >= 0),
  threshold_ms                INTEGER CHECK (threshold_ms IS NULL OR threshold_ms >= 0),
  sample_rate                 DOUBLE PRECISION NOT NULL CHECK (
                                sample_rate >= 0 AND sample_rate <= 1
                              ),
  operation                   TEXT CHECK (
                                operation IS NULL
                                OR char_length(operation) BETWEEN 1 AND 32
                              ),
  query_fingerprint           TEXT CHECK (
                                query_fingerprint IS NULL
                                OR char_length(query_fingerprint) BETWEEN 1 AND 64
                              ),
  query_preview               TEXT CHECK (
                                query_preview IS NULL
                                OR char_length(query_preview) BETWEEN 1 AND 500
                              ),
  plan                        JSONB NOT NULL DEFAULT '{}'::jsonb,
  context                     JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS ops.source_file_groups (
  source_file_group_id  UUID PRIMARY KEY,
  category              TEXT NOT NULL,
  group_kind            TEXT NOT NULL,
  display_name          TEXT NOT NULL,
  state                 TEXT NOT NULL,
  validation_state      TEXT NOT NULL,
  user_yyyymm           TEXT NOT NULL,
  inferred_yyyymm       TEXT,
  inferred_yyyymm_basis TEXT,
  yyyymm_mismatch       BOOLEAN NOT NULL DEFAULT false,
  expected_file_count   INTEGER NOT NULL DEFAULT 1 CHECK (expected_file_count >= 1),
  actual_file_count     INTEGER NOT NULL DEFAULT 0 CHECK (actual_file_count >= 0),
  coverage              JSONB NOT NULL DEFAULT '{}'::jsonb,
  group_sha256          TEXT,
  uploaded_by           TEXT,
  uploaded_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  validated_at          TIMESTAMPTZ,
  deleted_at            TIMESTAMPTZ,
  metadata              JSONB NOT NULL DEFAULT '{}'::jsonb,
  validation_summary    JSONB NOT NULL DEFAULT '{}'::jsonb,
  CONSTRAINT chk_ops_source_file_groups_group_kind
    CHECK (group_kind IN ('single_file', 'multi_part')),
  CONSTRAINT chk_ops_source_file_groups_user_yyyymm
    CHECK (user_yyyymm ~ '^\d{6}$'),
  CONSTRAINT chk_ops_source_file_groups_inferred_yyyymm
    CHECK (inferred_yyyymm IS NULL OR inferred_yyyymm ~ '^\d{6}$'),
  CONSTRAINT chk_ops_source_file_groups_group_sha256
    CHECK (group_sha256 IS NULL OR char_length(group_sha256) = 64),
  CONSTRAINT chk_ops_source_file_groups_state CHECK (state IN (
    'validating',
    'available',
    'quarantined',
    'missing',
    'soft_deleted',
    'hard_deleted',
    'delete_failed'
  )),
  CONSTRAINT chk_ops_source_file_groups_validation_state CHECK (validation_state IN (
    'unknown',
    'not_started',
    'running',
    'passed',
    'warning',
    'failed',
    'skipped'
  )),
  CONSTRAINT chk_ops_source_file_groups_available_validation
    CHECK (state <> 'available' OR validation_state IN ('passed','warning'))
);

CREATE TABLE IF NOT EXISTS ops.source_files (
  source_file_id        UUID PRIMARY KEY,
  source_file_group_id  UUID NOT NULL REFERENCES ops.source_file_groups(source_file_group_id) ON DELETE RESTRICT,
  original_filename     TEXT NOT NULL,
  part_kind             TEXT NOT NULL DEFAULT 'single',
  part_key              TEXT NOT NULL DEFAULT 'archive',
  part_label            TEXT,
  file_role             TEXT,
  content_type          TEXT,
  compression_format    TEXT NOT NULL,
  state                 TEXT NOT NULL,
  validation_state      TEXT NOT NULL,
  size_bytes            BIGINT NOT NULL CHECK (size_bytes >= 0),
  sha256                TEXT NOT NULL,
  duplicate_of_file_id  UUID REFERENCES ops.source_files(source_file_id) ON DELETE SET NULL,
  storage_kind          TEXT NOT NULL,
  storage_uri           TEXT NOT NULL,
  bucket                TEXT,
  object_key            TEXT,
  object_etag           TEXT,
  object_version_id     TEXT,
  last_verified_etag    TEXT,
  last_verified_size_bytes BIGINT,
  last_verified_at      TIMESTAMPTZ,
  last_deep_verified_at TIMESTAMPTZ,
  rustfs_endpoint_hash  TEXT,
  uploaded_by           TEXT,
  uploaded_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
  validated_at          TIMESTAMPTZ,
  deleted_at            TIMESTAMPTZ,
  metadata              JSONB NOT NULL DEFAULT '{}'::jsonb,
  validation_summary    JSONB NOT NULL DEFAULT '{}'::jsonb,
  CONSTRAINT chk_ops_source_files_part_kind
    CHECK (part_kind IN ('single', 'sido', 'grid_layer', 'custom')),
  CONSTRAINT chk_ops_source_files_sha256
    CHECK (char_length(sha256) = 64),
  CONSTRAINT chk_ops_source_files_last_verified_size
    CHECK (last_verified_size_bytes IS NULL OR last_verified_size_bytes >= 0),
  CONSTRAINT chk_ops_source_files_state CHECK (state IN (
    'validating',
    'available',
    'quarantined',
    'missing',
    'soft_deleted',
    'hard_deleted',
    'delete_failed'
  )),
  CONSTRAINT chk_ops_source_files_validation_state CHECK (validation_state IN (
    'unknown',
    'not_started',
    'running',
    'passed',
    'warning',
    'failed',
    'skipped'
  )),
  CONSTRAINT chk_ops_source_files_available_validation
    CHECK (state <> 'available' OR validation_state IN ('passed','warning'))
);

CREATE TABLE IF NOT EXISTS ops.source_file_members (
  source_file_member_id UUID PRIMARY KEY,
  source_file_id     UUID NOT NULL REFERENCES ops.source_files(source_file_id) ON DELETE RESTRICT,
  member_path        TEXT NOT NULL,
  member_kind        TEXT NOT NULL,
  part_kind          TEXT,
  part_key           TEXT,
  part_label         TEXT,
  layer_name         TEXT,
  geometry_type      TEXT,
  record_count       BIGINT,
  size_bytes         BIGINT,
  sha256             TEXT,
  dbf_fields         JSONB,
  detected_yyyymm    TEXT,
  validation_notes   JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS ops.source_file_validations (
  source_file_validation_id UUID PRIMARY KEY,
  source_file_group_id UUID NOT NULL REFERENCES ops.source_file_groups(source_file_group_id) ON DELETE RESTRICT,
  source_file_id      UUID REFERENCES ops.source_files(source_file_id) ON DELETE RESTRICT,
  scope               TEXT NOT NULL CHECK (scope IN ('group', 'file')),
  validator_version   TEXT NOT NULL,
  state               TEXT NOT NULL,
  started_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at         TIMESTAMPTZ,
  stage               TEXT,
  progress            DOUBLE PRECISION NOT NULL DEFAULT 0,
  error_code          TEXT,
  error_message       TEXT,
  log_tail            TEXT,
  details             JSONB NOT NULL DEFAULT '{}'::jsonb,
  CHECK (
    (scope = 'group' AND source_file_id IS NULL)
    OR (scope = 'file' AND source_file_id IS NOT NULL)
  )
);

CREATE TABLE IF NOT EXISTS ops.source_upload_sessions (
  source_upload_session_id TEXT PRIMARY KEY,
  source_file_group_id     UUID NOT NULL,
  category                 TEXT NOT NULL,
  group_kind               TEXT NOT NULL,
  user_yyyymm              TEXT NOT NULL,
  display_name             TEXT NOT NULL,
  state                    TEXT NOT NULL,
  expected_file_count      INTEGER NOT NULL CHECK (expected_file_count >= 1),
  uploaded_file_count      INTEGER NOT NULL DEFAULT 0 CHECK (uploaded_file_count >= 0),
  upload_strategy          TEXT NOT NULL CHECK (upload_strategy IN ('multipart')),
  storage_kind             TEXT NOT NULL,
  bucket                   TEXT,
  prefix                   TEXT,
  created_by               TEXT,
  created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at               TIMESTAMPTZ,
  registration_deadline_at TIMESTAMPTZ,
  completed_at             TIMESTAMPTZ,
  registered_at            TIMESTAMPTZ,
  error_message            TEXT,
  metadata                 JSONB NOT NULL DEFAULT '{}'::jsonb,
  CONSTRAINT chk_ops_source_upload_sessions_user_yyyymm
    CHECK (user_yyyymm ~ '^\d{6}$')
);

CREATE TABLE IF NOT EXISTS ops.source_upload_session_parts (
  source_upload_session_id TEXT NOT NULL REFERENCES ops.source_upload_sessions(source_upload_session_id) ON DELETE CASCADE,
  part_key                 TEXT NOT NULL,
  multipart_upload_id      TEXT,
  part_number              INTEGER NOT NULL CHECK (part_number >= 1),
  part_etag                TEXT,
  part_sha256              TEXT CHECK (part_sha256 IS NULL OR char_length(part_sha256) = 64),
  received_bytes           BIGINT NOT NULL DEFAULT 0 CHECK (received_bytes >= 0),
  completed_at             TIMESTAMPTZ,
  metadata                 JSONB NOT NULL DEFAULT '{}'::jsonb,
  PRIMARY KEY (source_upload_session_id, part_key, part_number)
);

CREATE TABLE IF NOT EXISTS ops.source_match_sets (
  source_match_set_id      UUID PRIMARY KEY,
  name                     TEXT NOT NULL,
  description              TEXT,
  profile                  TEXT NOT NULL,
  state                    TEXT NOT NULL,
  source_set_hash          TEXT,
  mixed_yyyymm             BOOLEAN NOT NULL DEFAULT false,
  yyyymm_by_category       JSONB NOT NULL DEFAULT '{}'::jsonb,
  omitted_optional         JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_by               TEXT,
  created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
  validated_at             TIMESTAMPTZ,
  last_load_job_id         TEXT REFERENCES load_jobs(job_id) ON DELETE SET NULL,
  last_consistency_report_id TEXT REFERENCES load_consistency_reports(report_id) ON DELETE SET NULL,
  metadata                 JSONB NOT NULL DEFAULT '{}'::jsonb,
  integrity_alert          BOOLEAN NOT NULL DEFAULT false,
  integrity_alert_at       TIMESTAMPTZ,
  integrity_alert_detail   JSONB NOT NULL DEFAULT '{}'::jsonb,
  CONSTRAINT chk_ops_source_match_sets_state
    CHECK (state IN ('draft', 'validated', 'active', 'retired', 'invalid', 'revalidatable', 'restored_from_backup')),
  CONSTRAINT chk_ops_source_match_sets_source_set_hash
    CHECK (
      (state = 'draft' AND source_set_hash IS NULL)
      OR (state = 'restored_from_backup' AND (source_set_hash IS NULL OR char_length(source_set_hash) = 64))
      OR (state NOT IN ('draft', 'restored_from_backup') AND source_set_hash IS NOT NULL AND char_length(source_set_hash) = 64)
    )
);

-- Idempotent FK add (no ADD CONSTRAINT IF NOT EXISTS in Postgres) so the schema can re-apply.
DO $$ BEGIN
  ALTER TABLE ops.dataset_snapshots ADD CONSTRAINT fk_ops_dataset_snapshots_source_match_set FOREIGN KEY (source_match_set_id) REFERENCES ops.source_match_sets(source_match_set_id) ON DELETE SET NULL;
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS ops.source_match_set_items (
  source_match_set_item_id UUID PRIMARY KEY,
  source_match_set_id      UUID NOT NULL REFERENCES ops.source_match_sets(source_match_set_id) ON DELETE CASCADE,
  category                 TEXT NOT NULL,
  role                     TEXT NOT NULL,
  source_file_group_id     UUID REFERENCES ops.source_file_groups(source_file_group_id) ON DELETE RESTRICT,
  required                 BOOLEAN NOT NULL DEFAULT false,
  omitted                  BOOLEAN NOT NULL DEFAULT false,
  omitted_reason           TEXT,
  effective_yyyymm         TEXT,
  validation_enabled       BOOLEAN NOT NULL DEFAULT true,
  load_order               INTEGER,
  metadata                 JSONB NOT NULL DEFAULT '{}'::jsonb,
  CONSTRAINT chk_ops_source_match_set_items_role
    CHECK (role IN ('build_required', 'build_recommended', 'validation_optional', 'enrichment_candidate')),
  CONSTRAINT chk_ops_source_match_set_items_omitted
    CHECK (
    (omitted = false AND source_file_group_id IS NOT NULL)
    OR (omitted = true AND source_file_group_id IS NULL)
  ),
  UNIQUE (source_match_set_id, category)
);

CREATE TABLE IF NOT EXISTS ops.source_storage_reconcile_runs (
  source_storage_reconcile_run_id UUID PRIMARY KEY,
  prefix              TEXT NOT NULL,
  mode                TEXT NOT NULL DEFAULT 'quick' CHECK (mode IN ('quick', 'deep')),
  state               TEXT NOT NULL,
  started_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at         TIMESTAMPTZ,
  scanned_objects     BIGINT NOT NULL DEFAULT 0,
  scanned_db_files    BIGINT NOT NULL DEFAULT 0,
  rehashed_objects    BIGINT NOT NULL DEFAULT 0,
  skipped_rehash_objects BIGINT NOT NULL DEFAULT 0,
  cursor              JSONB NOT NULL DEFAULT '{}'::jsonb,
  mismatch_count      BIGINT NOT NULL DEFAULT 0,
  resolved_count      BIGINT NOT NULL DEFAULT 0,
  log_tail            TEXT,
  summary             JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS ops.source_storage_reconcile_items (
  source_storage_reconcile_item_id UUID PRIMARY KEY,
  source_storage_reconcile_run_id UUID NOT NULL REFERENCES ops.source_storage_reconcile_runs(source_storage_reconcile_run_id) ON DELETE CASCADE,
  issue_type          TEXT NOT NULL,
  source_file_group_id UUID REFERENCES ops.source_file_groups(source_file_group_id) ON DELETE SET NULL,
  source_file_id      UUID REFERENCES ops.source_files(source_file_id) ON DELETE SET NULL,
  object_key          TEXT,
  db_sha256           TEXT,
  object_sha256       TEXT,
  db_size_bytes       BIGINT,
  object_size_bytes   BIGINT,
  db_etag             TEXT,
  object_etag         TEXT,
  severity            TEXT NOT NULL,
  state               TEXT NOT NULL DEFAULT 'open',
  resolution_action   TEXT,
  resolved_by         TEXT,
  resolved_at         TIMESTAMPTZ,
  details             JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS ops.consistency_case_definitions (
  consistency_case_code TEXT PRIMARY KEY CHECK (consistency_case_code ~ '^C\d+$'),
  display_order         INTEGER NOT NULL,
  name                  TEXT NOT NULL,
  compares              TEXT NOT NULL,
  abnormal_criteria     TEXT NOT NULL,
  evidence              JSONB NOT NULL DEFAULT '[]'::jsonb,
  likely_causes         JSONB NOT NULL DEFAULT '[]'::jsonb,
  decision_guide        TEXT NOT NULL,
  threshold             TEXT,
  default_severity      TEXT,
  state                 TEXT NOT NULL CHECK (state IN ('enabled', 'disabled', 'retired')),
  skip_policy           JSONB NOT NULL DEFAULT '{}'::jsonb,
  sample_schema         JSONB NOT NULL DEFAULT '{}'::jsonb,
  introduced_by         TEXT,
  created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  metadata              JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS ops.consistency_case_inputs (
  consistency_case_code TEXT NOT NULL REFERENCES ops.consistency_case_definitions(consistency_case_code) ON DELETE RESTRICT,
  category              TEXT NOT NULL,
  required              BOOLEAN NOT NULL DEFAULT true,
  PRIMARY KEY (consistency_case_code, category)
);

-- Keep in sync with alembic 0022_public_api_keys, 0043_public_api_key_limits and infra/sql.py SCHEMA_SQL.
CREATE TABLE IF NOT EXISTS ops.public_api_keys (
  public_api_key_id UUID PRIMARY KEY,
  key_hash          TEXT NOT NULL UNIQUE CHECK (key_hash ~ '^[0-9a-f]{64}$'),
  key_hint          TEXT NOT NULL CHECK (char_length(key_hint) BETWEEN 6 AND 12),
  label             TEXT CHECK (label IS NULL OR char_length(label) BETWEEN 1 AND 80),
  state             TEXT NOT NULL DEFAULT 'active' CHECK (state IN ('active','revoked')),
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  created_by        TEXT,
  revoked_at        TIMESTAMPTZ,
  revoked_by        TEXT,
  scopes            TEXT[] NOT NULL DEFAULT ARRAY['public:read'],
  expires_at        TIMESTAMPTZ,
  per_minute        INTEGER,
  per_day           INTEGER,
  sites             TEXT[],
  CHECK (
    (state = 'active' AND revoked_at IS NULL AND revoked_by IS NULL)
    OR (state = 'revoked' AND revoked_at IS NOT NULL)
  ),
  CONSTRAINT ck_public_api_keys_scopes CHECK (
    array_to_string(scopes, ',', '') ~ '^public:[a-z0-9:._-]{1,57}(,public:[a-z0-9:._-]{1,57})*$'),
  CONSTRAINT ck_public_api_keys_limits CHECK (per_minute > 0 AND per_day > 0)
);

-- Keep in sync with alembic 0043_public_api_key_limits. Written by the API, not by admins.
CREATE TABLE IF NOT EXISTS ops.public_api_keys_counters (
  key_id        UUID PRIMARY KEY,
  last_used_at  TIMESTAMPTZ NOT NULL,
  day           DATE NOT NULL,
  day_count     BIGINT NOT NULL,
  minute        TIMESTAMPTZ NOT NULL,
  minute_count  INTEGER NOT NULL
) WITH (fillfactor = 50);

CREATE TABLE IF NOT EXISTS ops.public_api_keys_usage (
  key_id     UUID NOT NULL,
  day        DATE NOT NULL,
  operation  TEXT NOT NULL,
  requests   BIGINT NOT NULL,
  limited    BIGINT NOT NULL,
  PRIMARY KEY (key_id, day, operation)
) WITH (fillfactor = 80);

-- Keep in sync with alembic 0044_collection_screen. Columns come from kortravelcommon.
CREATE TABLE IF NOT EXISTS ops.dagster_schedule_settings (
  schedule_name     VARCHAR(200) PRIMARY KEY,
  cron              VARCHAR(120),
  base_cron         VARCHAR(500) NOT NULL,
  revision          INTEGER NOT NULL,
  applied_cron      VARCHAR(500),
  applied_revision  INTEGER,
  applied_at        TIMESTAMPTZ,
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_by        VARCHAR(200) NOT NULL,
  reason            VARCHAR(500) NOT NULL,
  CONSTRAINT dagster_schedule_settings_revision_check CHECK (revision >= 1),
  CONSTRAINT dagster_schedule_settings_applied_revision_check CHECK (
    applied_revision IS NULL OR applied_revision <= revision),
  CONSTRAINT dagster_schedule_settings_applied_shape_check CHECK (
    (applied_revision IS NULL) = (applied_at IS NULL)
    AND (applied_revision IS NULL) = (applied_cron IS NULL))
);

CREATE TABLE IF NOT EXISTS ops.collection_run_load (
  run_id                VARCHAR(36) PRIMARY KEY,
  job_name              VARCHAR(200) NOT NULL,
  started_at            TIMESTAMPTZ NOT NULL,
  sampled_at            TIMESTAMPTZ NOT NULL,
  finished              BOOLEAN NOT NULL,
  samples               INTEGER NOT NULL,
  cpu_seconds           DOUBLE PRECISION NOT NULL,
  peak_rss_bytes        BIGINT NOT NULL,
  read_bytes            BIGINT NOT NULL,
  write_bytes           BIGINT NOT NULL,
  db_active_seconds     DOUBLE PRECISION NOT NULL,
  db_lock_seconds       DOUBLE PRECISION NOT NULL,
  db_read_bytes         BIGINT NOT NULL,
  db_wal_bytes          BIGINT NOT NULL,
  now_cpu_cores         DOUBLE PRECISION NOT NULL,
  now_rss_bytes         BIGINT NOT NULL,
  now_read_per_second   DOUBLE PRECISION NOT NULL,
  now_write_per_second  DOUBLE PRECISION NOT NULL,
  now_db_sessions       INTEGER NOT NULL,
  now_db_active         INTEGER NOT NULL,
  now_db_waiting        INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS ops.collection_run_load_watch (
  id     SMALLINT PRIMARY KEY,
  until  TIMESTAMPTZ NOT NULL,
  CONSTRAINT collection_run_load_watch_one_row_check CHECK (id = 1)
);

-- Keep in sync with alembic 0042_provider_keys_common. Ciphertext only (Fernet: gAAAAA...).
CREATE TABLE IF NOT EXISTS ops.provider_keys (
  key         VARCHAR(64) PRIMARY KEY,
  ciphertext  TEXT NOT NULL,
  hint        VARCHAR(8),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_by  VARCHAR(200),
  CONSTRAINT ck_provider_keys_ciphertext CHECK (ciphertext LIKE 'gAAAAA%')
);

-- 공용 운영 콘솔 원장·저장 표(T-329: ops.ops_event·ops_event_watermark·ops_event_pending·
-- ops_event_txmark·ops_event_seq·emit_event·ops_live_ticket_claim·ops_bridge_state·ops_bridge_run·
-- ops_action·ops_log·ops_request_log·ops_call_log)는 kor-travel-common 생성기 출력이다. 여기에
-- 옮겨 적지 않는다 — 정본은 src/kortravelgeo/infra/ops_console_sql.py(얼린 생성 출력)이고,
-- fresh init은 infra/ops_console.ensure_ops_console_schema, 기존 DB는 alembic 0033이 적용한다.
