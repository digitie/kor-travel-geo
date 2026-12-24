import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import { accountSessionRoles } from "@/lib/roles";
import { resolveOpsLiveUrl } from "@/lib/runtime-config";
import { requireSession } from "@/lib/session-guard";

/**
 * Defence-in-depth auth check for `/admin/*`.
 *
 * The authoritative gate is `proxy.ts` (Node runtime, sees revocations). A layout `redirect()`
 * is NOT sufficient on its own — RSC responses still stream the rendered payload, and
 * client-side navigation skips already-matching segments so this never runs (issue #513).
 *
 * 계정의 역할과 실시간 채널 URL은 요청마다 서버에서 읽어 내려 준다(빌드 시점에 굳지 않게).
 */
export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  const { roles } = await requireSession();
  const value = { sessionRoles: accountSessionRoles(roles), opsLiveUrl: resolveOpsLiveUrl() };
  return <AdminRuntimeProvider value={value}>{children}</AdminRuntimeProvider>;
}
