import { redirect } from "next/navigation";
import { ADMIN_PAGES } from "@/lib/admin-pages";

/** 옛 로그(load_jobs log_tail) 화면은 퇴역했다 — 실행 로그는 실행 상세에서 본다. */
export default function LegacyLogsPage() {
  redirect(ADMIN_PAGES.opsDagster.path);
}
