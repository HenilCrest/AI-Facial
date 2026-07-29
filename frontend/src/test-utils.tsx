// Shared test render helper: wraps every rendered component in `ToastProvider`
// so components calling `useToast()` (DownloadButton, CheckoutButton,
// PaymentStatus, QuestionnaireForm, UploadForm) don't need every test file to
// repeat the wrapper. Re-exports everything else from RTL unchanged.
import { render, type RenderOptions } from "@testing-library/react";
import type { ReactElement } from "react";
import { ToastProvider } from "@/components/ui/ToastProvider";

function AllProviders({ children }: { children: React.ReactNode }) {
  return <ToastProvider>{children}</ToastProvider>;
}

function renderWithProviders(ui: ReactElement, options?: Omit<RenderOptions, "wrapper">) {
  return render(ui, { wrapper: AllProviders, ...options });
}

export * from "@testing-library/react";
export { renderWithProviders as render };
