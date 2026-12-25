"use client";

import { ErrorText } from "@kor-travel/ui/request-id-note";
import { useState } from "react";
import { KeyValueGrid } from "@/components/admin/shared/KeyValueGrid";
import { Badge } from "@/components/ui/badge";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle
} from "@/components/ui/dialog";
import { CopyableTextBlock, JsonBlock } from "@/components/ui/JsonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { validDataToken } from "@/lib/dataset-token";
import { getErrorMessage, postJson, type ServingRelease } from "@/lib/api";
import { kindLabel } from "@/lib/status-labels";

type DatasetVersionPreview = {
  status: string;
  query_id: string;
  available: boolean;
  // known_version을 보냈을 때만 채워진다 — "현재 활성 릴리스"가 이 다이얼로그가 보여주는
  // release와 같은지 구분하는 신호(아래 changed/known_version_found로 노출).
  changed?: boolean;
  known_version_found?: boolean;
  current?: {
    version_token: string;
    data_token?: string | null;
    activated_at: string;
    change_type: "full" | "delta";
    reference_months?: Record<string, string>;
    reference_months_mixed?: boolean;
  };
};

/**
 * T-291d: 서빙 릴리스 1건의 데이터셋 버전 상세 — 내부 id 상관, 원본 source_set(정규화 전),
 * 정규화된 기준월, 실제 `POST /v2/dataset/version` 응답 미리보기(trusted-proxy 경유), curl
 * 스니펫. 미리보기 한계: trusted-proxy 경로는 `require_public_api_key`를 신뢰 클라이언트로
 * 우회하므로, 이 미리보기가 검증하는 것은 응답 본문의 공개 범위이지 인증 동작이 아니다
 * (ADR-067 D6). 인증 포함 검증은 live e2e가 담당한다.
 */
export function DatasetVersionDetailDialog({
  release,
  onClose
}: {
  release: ServingRelease;
  onClose: () => void;
}) {
  const [preview, setPreview] = useState<DatasetVersionPreview | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  async function loadPreview() {
    setPreviewLoading(true);
    setPreview(null);
    setPreviewError(null);
    try {
      // known_version을 이 release의 값으로 보낸다 — 그래야 응답의 changed/known_version_found로
      // "현재 활성 릴리스가 바로 이 release인지"를 판단할 수 있다. version_token이 없는(구버전)
      // 행은 known_version 없이 호출하고, 그 사실을 아래 안내문에서 밝힌다.
      const body = release.version_token ? { known_version: release.version_token } : {};
      const result = await postJson<DatasetVersionPreview>("/v2/dataset/version", body);
      setPreview(result);
    } catch (error) {
      setPreviewError(getErrorMessage(error));
    } finally {
      setPreviewLoading(false);
    }
  }

  const curl = [
    'curl -X POST "https://<host>/v2/dataset/version"',
    '-H "Content-Type: application/json"',
    '-H "X-KTG-API-Key: <키>"',
    `-d '{"known_version":"${release.version_token ?? ""}"}'`
  ].join(" ");

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent className="max-h-[85vh] overflow-y-auto" size="lg">
        <DialogHeader>
          <DialogTitle>데이터셋 버전 상세</DialogTitle>
          <DialogDescription>{release.serving_release_id}</DialogDescription>
        </DialogHeader>

        <KeyValueGrid
          items={[
            { label: "릴리스", value: release.serving_release_id },
            { label: "스냅샷", value: release.dataset_snapshot_id },
            { label: "상태", value: <StatusBadge value={release.state} /> },
            { label: "종류", value: kindLabel(release.release_kind) },
            {
              label: "버전 토큰",
              value: release.version_token ?? "-",
              help: (
                <>
                  외부 <code>POST /v2/dataset/version</code>이 반환하는 것과 동일한 값
                  (ADR-067 D1). 릴리스 관측용이며 데이터 동일성은 data_token으로 판정합니다.
                </>
              ),
              helpLabel: "버전 토큰 도움말"
            },
            {
              label: "데이터 지문",
              value: validDataToken(release.data_token) ?? <Badge tone="warn">지문 없음</Badge>,
              help: "data_token 동등성으로 비교합니다. 없으면 판정 불가이며 version_token은 관측용입니다.",
              helpLabel: "데이터 지문 도움말"
            },
            {
              label: "변경 방식",
              value: release.change_type ? kindLabel(release.change_type) : "-",
              help: "릴리스 종류(full/delta)입니다. 데이터 동일성은 data_token으로 판정합니다.",
              helpLabel: "변경 방식 도움말"
            },
            {
              label: "기준월 혼합",
              value:
                release.reference_months_mixed === true ? (
                  <Badge tone="warn">혼합</Badge>
                ) : release.reference_months_mixed === false ? (
                  "단일"
                ) : (
                  "—"
                )
            }
          ]}
        />

        {release.reference_months ? (
          <section className="manifest-section">
            <strong>reference_months (정규화 결과)</strong>
            <ul className="manifest-kv">
              {Object.entries(release.reference_months).map(([kind, ym]) => (
                <li key={kind}>
                  <code>{kind}</code> · {ym}
                </li>
              ))}
            </ul>
          </section>
        ) : (
          <p className="form-note">
            기준월을 정규화하지 못했습니다. 데이터 동일성은 data_token으로만 판정하며 없으면 판정 불가입니다.
          </p>
        )}

        <section className="manifest-section">
          <strong>원본 source_set (snapshot, 정규화 전)</strong>
          <JsonBlock value={release.source_set ?? {}} />
        </section>

        <section className="manifest-section">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <strong>외부 응답 미리보기</strong>
            <AdminButton
              loading={previewLoading}
              onClick={() => void loadPreview()}
              size="sm"
              type="button"
              variant="outline"
            >
              POST /v2/dataset/version 호출
            </AdminButton>
          </div>
          <p className="form-note">
            trusted-proxy 경유 실제 호출입니다 — 응답 본문의 공개 범위만 검증하며, 인증(공개
            API 키) 동작은 검증하지 않습니다.{" "}
            {release.version_token ? (
              <>
                <code>known_version</code>에 이 release의 <code>version_token</code>을 실어
                보내므로, 아래 <code>current</code>는 이 release가 여전히 현재 서빙 중인지를
                가리킵니다.
              </>
            ) : (
              "이 release는 version_token이 없어 known_version 없이 호출합니다 — 아래 current는 항상 현재 활성 릴리스이며, 이 release와 무관할 수 있습니다."
            )}
          </p>
          {previewError ? <p className="form-note warn"><ErrorText>{previewError}</ErrorText></p> : null}
          <DatasetVersionPreviewResult preview={preview} selectedToken={release.data_token} />
        </section>

        <section className="manifest-section">
          <strong>curl 스니펫</strong>
          <CopyableTextBlock text={curl} label="curl 복사" />
        </section>
      </DialogContent>
    </Dialog>
  );
}

/** 릴리스 관측과 데이터 동일성은 별도 신호로 표시한다. */
function DatasetVersionPreviewResult({ preview, selectedToken }: {
  preview: DatasetVersionPreview | null;
  selectedToken?: string | null;
}) {
  if (!preview) return null;
  const current = preview.current;
  const verified = preview.status === "OK" && preview.available === true &&
    typeof current?.version_token === "string" && /^dv1-[0-9a-f]{32}$/.test(current.version_token);
  if (!verified) return <><p className="form-note warn">현재 서빙 데이터 확인 불가 — 판정 불가</p><JsonBlock value={preview} /></>;
  const currentToken = validDataToken(current.data_token);
  const token = validDataToken(selectedToken);
  const sameData = token !== null && token === currentToken;
  return (
    <>
      {preview.changed === true ? (
        <p className="form-note warn">
          이 release는 더 이상 현재 활성 릴리스가 아닙니다 — 아래 <code>current</code>는
          지금 서빙 중인 다른 릴리스({preview.current?.version_token ?? "?"})입니다.
        </p>
      ) : null}
      {preview.changed === false ? (
        <p className="form-note">
          이 release가 지금도 현재 활성 릴리스입니다 — 아래 <code>current</code>가 이
          release와 동일합니다.
        </p>
      ) : null}
      <p className="form-note">
        현재 서빙 데이터 지문: <code>{currentToken ?? "지문 없음 — 판정 불가"}</code>
        {sameData ? " · 선택 릴리스와 데이터 동일" : ""}
      </p>
      <JsonBlock value={preview} />
    </>
  );
}
