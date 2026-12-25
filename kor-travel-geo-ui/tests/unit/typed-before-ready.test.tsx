import { act } from "@testing-library/react";
import { hydrateRoot, type Root } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, expect, it } from "vitest";
import { ExplainDebugger } from "@/components/debug/ExplainDebugger";
import { TypedSelect } from "@/components/ui/TypedInput";
import { useState } from "react";

let root: Root | undefined;
afterEach(() => { act(() => root?.unmount()); document.body.innerHTML = ""; });

function serve(element: React.ReactElement) {
  const host = document.createElement("div");
  host.innerHTML = renderToString(element);
  document.body.append(host);
  return host;
}

it("화면이 준비되기 전에 적은 SQL과 고른 체크박스가 남는다", async () => {
  const host = serve(<ExplainDebugger />);
  const sql = host.querySelector("textarea")!;
  const [analyze, buffers] = host.querySelectorAll<HTMLInputElement>('input[type="checkbox"]');
  sql.value = "SELECT 1";
  analyze.checked = true;
  await act(async () => { root = hydrateRoot(host, <ExplainDebugger />); });
  expect(sql).toHaveValue("SELECT 1");
  expect(analyze).toBeChecked();
  expect(buffers).not.toBeChecked();
});

function Choice() {
  const [value, setValue] = useState("road");
  return (
    <>
      <TypedSelect aria-label="type" value={value} onChange={(event) => setValue(event.target.value)}>
        <option value="road">road</option>
        <option value="parcel">parcel</option>
      </TypedSelect>
      <output>{value}</output>
    </>
  );
}

it("화면이 준비되기 전에 고른 값이 상태에 들어간다", async () => {
  const host = serve(<Choice />);
  host.querySelector("select")!.value = "parcel";
  await act(async () => { root = hydrateRoot(host, <Choice />); });
  expect(host.querySelector("select")).toHaveValue("parcel");
  expect(host.querySelector("output")).toHaveTextContent("parcel");
});
