import { Suspense } from "react";
import { GuestGate } from "@/components/shell/gates";
import { Logo } from "@/components/shell/app-shell";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-4 py-10">
      <div className="mb-8 text-lg">
        <Logo />
      </div>
      <Suspense>
        <GuestGate>{children}</GuestGate>
      </Suspense>
    </div>
  );
}
