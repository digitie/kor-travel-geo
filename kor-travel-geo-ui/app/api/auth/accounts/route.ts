import { createAdminAccountsHandler } from "@kor-travel/ui/admin-accounts";
import { adminAccounts, adminAuthOptions, loginLimit } from "@/lib/auth";

export const runtime = "nodejs";

const handle = createAdminAccountsHandler({ ...adminAuthOptions, accounts: () => adminAccounts(), limit: loginLimit });

export { handle as GET, handle as POST };
