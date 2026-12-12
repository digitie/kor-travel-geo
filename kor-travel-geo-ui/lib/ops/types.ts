/**
 * geo `{ops}` 응답 중 common 계약에 더한 필드(백엔드 `api/ops_models.py`의 "geo 추가").
 * 공용 화면 부품은 이 필드를 무시하므로 geo 화면이 따로 그린다.
 */
import type { OpsDagsterCatalog, OpsFailureSignature, OpsRunDetail, OpsRunEvent } from "@kor-travel/ui/ops";
import type { components } from "@/types/api.gen";

type Schemas = components["schemas"];

export type GeoOpsCatalog = OpsDagsterCatalog & { dagster_url?: string | null };

export type GeoOpsBackupArtifact = Schemas["OpsBackupArtifact"];

export type GeoOpsRunDetail = OpsRunDetail & {
  backup_artifact?: GeoOpsBackupArtifact | null;
  dagster_run_url?: string | null;
};

export type GeoOpsRunEventList = {
  items: OpsRunEvent[];
  /** 이 쪽(page)의 step별 이벤트 수. `(run)`은 step 없는 실행 수준 이벤트다. */
  step_counts?: Record<string, number>;
  /** 이 쪽의 step별 ERROR 이상 이벤트 수. */
  error_counts?: Record<string, number>;
};

export type GeoOpsFailureDetail = {
  signature: OpsFailureSignature;
  occurrences: Schemas["OpsFailureOccurrence"][];
};
