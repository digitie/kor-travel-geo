import { createAdminLoginHandler } from "@kor-travel/ui/admin-auth";
import { adminAccounts, adminAuthOptions, loginLimit, sanitizeLocalPath } from "@/lib/auth";

export const POST = createAdminLoginHandler({
  ...adminAuthOptions,
  multipleAccounts: true,
  limit: loginLimit,
  sanitizeNext: sanitizeLocalPath,
  verifyPassword: (password, username) => adminAccounts().login.verifyPassword(password, username),
  onLogin: (username) => adminAccounts().login.onLogin(username)
});
