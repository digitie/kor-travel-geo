import { createAdminPasswordHandler } from "@kor-travel/ui/admin-auth";
import { adminAuthOptions, adminPasswordRotation } from "@/lib/auth";

export const runtime = "nodejs";

const handle = createAdminPasswordHandler({
  session: adminAuthOptions.session,
  origin: adminAuthOptions.origin,
  canChangePassword: () => true,
  rotation: () => adminPasswordRotation()
});

export { handle as GET, handle as POST };
