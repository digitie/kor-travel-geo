import { createAdminLoginHandler } from "@kor-travel/ui/admin-auth";
import { adminAuthOptions, loginLimit, sanitizeLocalPath, verifyConfiguredAdminPassword } from "@/lib/auth";

export const POST = createAdminLoginHandler({
  ...adminAuthOptions,
  limit: loginLimit,
  sanitizeNext: sanitizeLocalPath,
  verifyPassword: verifyConfiguredAdminPassword
});
