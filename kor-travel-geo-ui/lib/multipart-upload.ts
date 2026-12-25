import { readRequestId } from "@kor-travel/ui/request-id";
import { API_BASE, ApiError, backendPath, getErrorMessage, postJson } from "@/lib/api";
import type {
  MultipartCompleteRequest,
  MultipartInitiateResponse,
  UploadPartResponse,
  UploadSessionStatus
} from "@/lib/source-files";

export type SlotUploadProgress = {
  slot: string;
  uploadedBytes: number;
  totalBytes: number;
  partsDone: number;
  partsTotal: number;
  state: "idle" | "initiating" | "uploading" | "completing" | "done" | "error";
  error?: string;
};

function uploadPartUrl(
  sessionId: string,
  slotId: string,
  partNumber: number,
  multipartUploadId: string
): string {
  const path = `/admin/source-files/upload-sessions/${sessionId}/files/${slotId}/multipart/${partNumber}?multipart_upload_id=${encodeURIComponent(
    multipartUploadId
  )}`;
  return `${API_BASE}${backendPath(path)}`;
}

/**
 * Upload a single slot's file as a resumable multipart upload.
 *
 * Drives the T-202 endpoints: initiate → PUT each part → complete. Reports
 * per-part progress through ``onProgress`` so the UI can render a progress bar.
 */
export async function uploadSlotFile({
  sessionId,
  slotId,
  file,
  partSizeBytes,
  onProgress,
  signal
}: {
  sessionId: string;
  slotId: string;
  file: File;
  partSizeBytes: number;
  onProgress?: (progress: SlotUploadProgress) => void;
  signal?: AbortSignal;
}): Promise<UploadSessionStatus> {
  // Next.js proxy buffers at most 10 MiB by default; keep each request below it.
  const partSize = Math.min(partSizeBytes > 0 ? partSizeBytes : 8 * 1024 * 1024, 8 * 1024 * 1024);
  const partsTotal = Math.max(1, Math.ceil(file.size / partSize));

  const report = (patch: Partial<SlotUploadProgress>) =>
    onProgress?.({
      slot: slotId,
      uploadedBytes: 0,
      totalBytes: file.size,
      partsDone: 0,
      partsTotal,
      state: "uploading",
      ...patch
    });

  report({ state: "initiating" });
  const initiate = await postJson<MultipartInitiateResponse>(
    `/admin/source-files/upload-sessions/${sessionId}/files/${slotId}/multipart`,
    {}
  );
  const multipartUploadId = initiate.multipart_upload_id;

  let uploadedBytes = 0;
  let completedParts = 0;
  const uploadPart = async (index: number): Promise<[number, string]> => {
    if (signal?.aborted) {
      throw new ApiError(0, "업로드가 취소되었습니다");
    }
    const partNumber = index + 1;
    const start = index * partSize;
    const blob = file.slice(start, start + partSize);
    const response = await fetch(
      uploadPartUrl(sessionId, slotId, partNumber, multipartUploadId),
      {
        method: "PUT",
        body: blob,
        headers: { "content-type": "application/octet-stream" },
        signal
      }
    );
    if (!response.ok) {
      const text = await response.text();
      const failure = new ApiError(response.status, text || `${response.status} part upload failed`, readRequestId(text, response.headers));
      report({ state: "error", error: getErrorMessage(failure), uploadedBytes, partsDone: completedParts });
      throw failure;
    }
    const part = (await response.json()) as UploadPartResponse;
    if (part.received_bytes !== blob.size) {
      const error = `파트 ${partNumber} 수신 크기가 원본과 다릅니다 (${part.received_bytes}/${blob.size})`;
      report({ state: "error", error, uploadedBytes, partsDone: completedParts });
      throw new ApiError(response.status, error, response.headers.get("x-request-id"));
    }
    uploadedBytes += blob.size;
    completedParts += 1;
    report({ state: "uploading", uploadedBytes, partsDone: completedParts });
    return [part.part_number, part.part_etag];
  };
  const partEtags: [number, string][] = [];
  for (let index = 0; index < partsTotal; index += 1) {
    partEtags.push(await uploadPart(index));
  }

  report({ state: "completing", uploadedBytes, partsDone: partsTotal });
  const completeBody: MultipartCompleteRequest = { part_etags: partEtags };
  const session = await fetch(
    `${API_BASE}${backendPath(
      `/admin/source-files/upload-sessions/${sessionId}/files/${slotId}/multipart/complete?multipart_upload_id=${encodeURIComponent(
        multipartUploadId
      )}`
    )}`,
    {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(completeBody)
    }
  );
  if (!session.ok) {
    const text = await session.text();
    const failure = new ApiError(session.status, text || "multipart complete failed", readRequestId(text, session.headers));
    report({ state: "error", error: getErrorMessage(failure), uploadedBytes, partsDone: partsTotal });
    throw failure;
  }
  report({ state: "done", uploadedBytes, partsDone: partsTotal });
  return (await session.json()) as UploadSessionStatus;
}
