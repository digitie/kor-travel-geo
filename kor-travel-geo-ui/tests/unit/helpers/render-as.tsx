import { render } from "@testing-library/react";
import type { ReactElement, ReactNode } from "react";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import { accountSessionRoles } from "@/lib/roles";

/** 관리 레이아웃처럼 계정의 권한을 내려 주고 그린다. */
export function renderAs(role: "admin" | "operator", ui: ReactElement) {
  const value = { sessionRoles: accountSessionRoles([role]), opsLiveUrl: "" };
  const wrapper = ({ children }: { children: ReactNode }) => <AdminRuntimeProvider value={value}>{children}</AdminRuntimeProvider>;
  return render(ui, { wrapper });
}
