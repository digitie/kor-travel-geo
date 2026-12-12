import { AdminRuntimeProvider, type AdminRuntime } from "@/lib/admin-runtime";
import { AdminSessionRolesError, resolveAdminSessionRoles } from "@/lib/roles";
import { resolveOpsLiveUrl } from "@/lib/runtime-config";
import { requireSession } from "@/lib/session-guard";

function adminRuntime(): AdminRuntime {
  let sessionRoles: string[] | null = null;
  let sessionRolesError: string | null = null;
  try {
    sessionRoles = resolveAdminSessionRoles();
  } catch (error) {
    if (!(error instanceof AdminSessionRolesError)) throw error;
    sessionRolesError = error.message;
  }
  return { sessionRoles, sessionRolesError, opsLiveUrl: resolveOpsLiveUrl() };
}

/**
 * Defence-in-depth auth check for `/admin/*`.
 *
 * The authoritative gate is `proxy.ts` (Node runtime, sees revocations). A layout `redirect()`
 * is NOT sufficient on its own — RSC responses still stream the rendered payload, and
 * client-side navigation skips already-matching segments so this never runs (issue #513).
 *
 * 세션 역할·실시간 채널 URL은 요청마다 서버 환경에서 읽어 내려 준다(빌드 시점에 굳지 않게).
 */
export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  await requireSession();
  return <AdminRuntimeProvider value={adminRuntime()}>{children}</AdminRuntimeProvider>;
}
