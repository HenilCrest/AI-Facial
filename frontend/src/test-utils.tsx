// Shared test render helper: wraps every rendered component in `ToastProvider`
// so components calling `useToast()` (DownloadButton, CheckoutButton,
// PaymentStatus, QuestionnaireForm, UploadForm) don't need every test file to
// repeat the wrapper. Re-exports everything else from RTL unchanged.
//
// Also wraps in `SessionProvider` with a default signed-in user (TASK-5.6):
// most existing component/page tests assume access to a gated route is
// already granted (that's what they're testing) rather than exercising
// `RequireAuth`'s own signed-out redirect — which has its own dedicated
// test. This keeps every pre-existing test unaffected by that wrapper.
import { render, type RenderOptions } from "@testing-library/react";
import type { ReactElement } from "react";
import { ToastProvider } from "@/components/ui/ToastProvider";
import { SessionProvider, type SessionState } from "@/hooks/useSession";

const DEFAULT_TEST_SESSION: SessionState = {
  user: { id: "00000000-0000-0000-0000-000000000001", email: "test@example.com", created_at: "2026-01-01T00:00:00Z" },
  isLoading: false,
  error: null,
};

function AllProviders({ children }: { children: React.ReactNode }) {
  return (
    <ToastProvider>
      <SessionProvider value={DEFAULT_TEST_SESSION}>{children}</SessionProvider>
    </ToastProvider>
  );
}

function renderWithProviders(ui: ReactElement, options?: Omit<RenderOptions, "wrapper">) {
  return render(ui, { wrapper: AllProviders, ...options });
}

export * from "@testing-library/react";
export { renderWithProviders as render };
