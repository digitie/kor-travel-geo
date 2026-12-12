import { redirect } from "next/navigation";
import { ADMIN_PAGES } from "@/lib/admin-pages";

/** 옛 Dagster 화면(iframe·legacy 프록시)은 퇴역했다 — 공용 운영 콘솔의 Dagster 카탈로그로 보낸다. */
export default function LegacyDagsterPage() {
  redirect(ADMIN_PAGES.opsDagster.path);
}
