import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { GEO_ADMIN_AREA } from "@/lib/admin-pages";

export const metadata: Metadata = {
  // 루트 제목에는 앱 이름을 한 번만 표시한다.
  title: { absolute: GEO_ADMIN_AREA },
  description: "도로명주소 지오코딩 디버그 화면으로 이동"
};

export default function HomePage() {
  redirect("/debug/geocode");
}
