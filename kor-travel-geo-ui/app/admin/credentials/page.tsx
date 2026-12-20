import { SecurityPanel } from "@/components/admin/SecurityPanel";
import { PageHeader } from "@/components/ui/PageHeader";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata = { title: ADMIN_PAGES.credentials.title, description: ADMIN_PAGES.credentials.description };

export default function Page() {
  return (
    <>
      <PageHeader title={ADMIN_PAGES.credentials.title} description={ADMIN_PAGES.credentials.description} />
      <SecurityPanel section="credentials" />
    </>
  );
}
