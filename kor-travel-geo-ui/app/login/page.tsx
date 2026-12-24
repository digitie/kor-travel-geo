import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { LoginForm } from "@/components/auth/LoginForm";
import { sanitizeLocalPath } from "@/lib/auth";
import { adminInNode } from "@/lib/session-guard";

export const metadata: Metadata = {
  title: "로그인"
};

export default async function LoginPage({
  searchParams
}: {
  searchParams?: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = (await searchParams) ?? {};
  const nextPath = sanitizeLocalPath(
    typeof params.next === "string" ? params.next : undefined
  );
  const { status } = await adminInNode();
  if (status === "valid") redirect(nextPath);
  if (status === "password_change") redirect("/password");
  return <LoginForm nextPath={nextPath} />;
}
