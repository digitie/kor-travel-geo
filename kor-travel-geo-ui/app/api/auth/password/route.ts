import { createAdminPasswordHandler } from "@kor-travel/ui/admin-auth";
import { adminAccounts, adminAuthOptions } from "@/lib/auth";

export const runtime = "nodejs";

const handle = createAdminPasswordHandler({
  session: adminAuthOptions.session,
  origin: adminAuthOptions.origin,
  canChangePassword: (username) => adminAccounts().password.canChangePassword(username),
  rotation: (username) => adminAccounts().password.rotation(username)
});

export { handle as GET, handle as POST };
