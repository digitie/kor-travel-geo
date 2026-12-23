import { createAdminLogoutHandler } from "@kor-travel/ui/admin-auth";
import { adminAuthOptions } from "@/lib/auth";

export const POST = createAdminLogoutHandler(adminAuthOptions);
