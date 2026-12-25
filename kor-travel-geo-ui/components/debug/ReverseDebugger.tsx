"use client";

import { ErrorText } from "@kor-travel/ui/request-id-note";
import { MousePointer2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { FormEvent, useState } from "react";
import { LazyCoordinateMap as CoordinateMap } from "@/components/vworld/LazyCoordinateMap";
import { CandidateAddressSummary } from "@/components/debug/CandidateAddressSummary";
import { extractCandidates } from "@/lib/candidate-addresses";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { JsonBlock } from "@/components/ui/JsonBlock";
import { Panel } from "@/components/ui/Panel";
import { TypedInput } from "@/components/ui/TypedInput";
import { apiErrorResult, postPublicJson, resultErrorMessage } from "@/lib/api";
import { reverseFormSchema } from "@/lib/schemas";
import { useVWorldApiKey } from "@/lib/vworld-key";
import type { components } from "@/types/api.gen";

type ReverseV2Input = components["schemas"]["ReverseV2Input-Input"];
type ReverseV2Response = components["schemas"]["ReverseV2Response"];

export function ReverseDebugger() {
  const { apiKey } = useVWorldApiKey();
  const [x, setX] = useState("127.028601");
  const [y, setY] = useState("37.500344");
  const [radius, setRadius] = useState("200");
  const [result, setResult] = useState<unknown>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const parsed = reverseFormSchema.safeParse({ x, y, radius_m: radius });
    if (!parsed.success) {
      setResult({ error: parsed.error.issues[0]?.message ?? "좌표 입력을 확인하세요" });
      return;
    }
    try {
      const body: ReverseV2Input = {
        lon: parsed.data.x,
        lat: parsed.data.y,
        crs: "EPSG:4326",
        include_region: true,
        include_zipcode: true,
        radius_m: parsed.data.radius_m,
        include_geometry: false
      };
      setResult(await postPublicJson<ReverseV2Response>("/v2/reverse", body, apiKey));
    } catch (error) {
      setResult(apiErrorResult(error));
    }
  }

  const errorMessage = resultErrorMessage(result);

  return (
    <div className="debug-map-layout">
      <div className="debug-control-stack">
        <Panel title="좌표 입력">
          <form className="form-grid" onSubmit={submit}>
            <div className="form-field-grid two">
              <div className="field">
                <label htmlFor="x">lon</label>
                <TypedInput id="x" value={x} onChange={(e) => setX(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="y">lat</label>
                <TypedInput id="y" value={y} onChange={(e) => setY(e.target.value)} />
              </div>
            </div>
            <div className="field">
              <label htmlFor="radius">radius_m</label>
              <TypedInput id="radius" value={radius} onChange={(e) => setRadius(e.target.value)} />
            </div>
            <Button size="lg" type="submit">
              <MousePointer2 aria-hidden="true" />
              조회
            </Button>
          </form>
        </Panel>
        <Panel title="응답">
          {errorMessage ? (
            <Alert role="alert" variant="destructive">
              <AlertDescription><ErrorText>{errorMessage}</ErrorText></AlertDescription>
            </Alert>
          ) : null}
          <CandidateAddressSummary candidates={extractCandidates(result)} />
          <JsonBlock value={result ?? { status: "READY" }} />
        </Panel>
      </div>
      <Panel title="지도">
        <div className="debug-map">
          <CoordinateMap
            point={previewPoint(x, y)}
            onClick={(point) => {
              setX(point.x.toFixed(6));
              setY(point.y.toFixed(6));
            }}
          />
        </div>
      </Panel>
    </div>
  );
}

function previewPoint(x: string, y: string): { x: number; y: number } | null {
  const point = { x: Number(x), y: Number(y) };
  return Number.isFinite(point.x) &&
    Number.isFinite(point.y) &&
    point.x >= 123 &&
    point.x <= 132 &&
    point.y >= 32 &&
    point.y <= 39
    ? point
    : null;
}
