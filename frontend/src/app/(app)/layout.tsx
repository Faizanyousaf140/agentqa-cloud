import { Suspense } from "react";
import { AppShell } from "@/components/shell/app-shell";
import { AuthGate } from "@/components/shell/gates";
import { LoadingBlock } from "@/components/ui/feedback";

export default function AppLayout({ children }: LayoutProps<"/">) {
  // usePathname/useParams in the shell and pages need a Suspense boundary (Cache Components).
  return (
    <Suspense fallback={<LoadingBlock />}>
      <AuthGate>
        <AppShell>{children}</AppShell>
      </AuthGate>
    </Suspense>
  );
}
