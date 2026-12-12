import { redirect } from "next/navigation";
import { ADMIN_PAGES } from "@/lib/admin-pages";

/** 이전 적재 작업 로그 주소를 운영 콘솔 확장 화면으로 연결한다. */
export default function LegacyLogsPage() {
  redirect(ADMIN_PAGES.opsLoadLogs.path);
}
