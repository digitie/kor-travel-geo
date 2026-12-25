"use client";

import { Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { FormEvent, useState } from "react";
import { JsonBlock } from "@/components/ui/JsonBlock";
import { Panel } from "@/components/ui/Panel";
import { TypedInput, TypedTextarea } from "@/components/ui/TypedInput";
import { apiErrorResult, postJson } from "@/lib/api";
import { explainFormSchema } from "@/lib/schemas";

export function ExplainDebugger() {
  const [sql, setSql] = useState("SELECT * FROM mv_geocode_target LIMIT 5");
  const [analyze, setAnalyze] = useState(false);
  const [buffers, setBuffers] = useState(false);
  const [result, setResult] = useState<unknown>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const parsed = explainFormSchema.safeParse({ sql, analyze, buffers });
    if (!parsed.success) {
      setResult({ error: parsed.error.issues[0]?.message ?? "SQL 입력을 확인하세요" });
      return;
    }
    try {
      setResult(await postJson("/admin/explain", parsed.data));
    } catch (error) {
      setResult(apiErrorResult(error));
    }
  }

  return (
    <div className="grid two">
      <Panel title="SQL">
        <form className="form-grid" onSubmit={submit}>
          <div className="field">
            <label htmlFor="sql">SELECT / WITH</label>
            <TypedTextarea id="sql" value={sql} onChange={(e) => setSql(e.target.value)} />
          </div>
          <label>
            <TypedInput
              checked={analyze}
              onChange={(e) => setAnalyze(e.target.checked)}
              type="checkbox"
            />{" "}
            ANALYZE(관리자만)
          </label>
          <label>
            <TypedInput
              checked={buffers}
              onChange={(e) => setBuffers(e.target.checked)}
              type="checkbox"
            />{" "}
            BUFFERS
          </label>
          <Button size="lg" type="submit">
            <Play aria-hidden="true" />
            EXPLAIN
          </Button>
        </form>
      </Panel>
      <Panel title="실행 계획(JSON)">
        <JsonBlock value={result ?? { status: "READY" }} />
      </Panel>
    </div>
  );
}
