// Toast notification system — success/failure feedback for user-triggered
// operations (questionnaire submit, upload, download, checkout, payment
// confirmation). A small hand-rolled context + stack, matching this
// codebase's existing pattern of custom UI primitives (ErrorBoundary,
// ErrorMessage) rather than pulling in a toast library for one component.
"use client";

import {
  createContext,
  useCallback,
  useContext,
  useRef,
  useState,
  type ReactNode,
} from "react";

type ToastVariant = "success" | "error";

interface ToastItem {
  id: number;
  variant: ToastVariant;
  message: string;
}

export interface ToastContextValue {
  showSuccess: (message: string) => void;
  showError: (message: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

const AUTO_DISMISS_MS = 5000;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const nextId = useRef(0);

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const show = useCallback(
    (variant: ToastVariant, message: string) => {
      const id = nextId.current++;
      // Replace the stack rather than stacking — a leftover success toast
      // must not sit next to a newer failure (e.g. upload rejected after a
      // prior "guidelines passed" message was still on screen).
      setToasts([{ id, variant, message }]);
      setTimeout(() => dismiss(id), AUTO_DISMISS_MS);
    },
    [dismiss],
  );

  const showSuccess = useCallback((message: string) => show("success", message), [show]);
  const showError = useCallback((message: string) => show("error", message), [show]);

  return (
    <ToastContext.Provider value={{ showSuccess, showError }}>
      {children}
      {/* `aria-live` (not `role="alert"`/`"status"`) announces additions
          without colliding with an already-visible inline ErrorMessage's
          `role="alert"` — a toast is a supplementary notification, not the
          page's sole error-bearing element, so it must stay distinguishable
          from `getByRole("alert")`-style queries against that element. */}
      <div
        className="fixed top-lg right-lg max-sm:top-[max(var(--spacing-md),env(safe-area-inset-top))] max-sm:right-[max(var(--spacing-md),env(safe-area-inset-right))] max-sm:left-[max(var(--spacing-md),env(safe-area-inset-left))] flex flex-col gap-sm z-[1100] w-[min(380px,calc(100%-var(--spacing-xl)))] max-w-[calc(100%-var(--spacing-xl))] max-sm:w-auto max-sm:max-w-none box-border"
        aria-label="Notifications"
        aria-live="polite"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className={[
              "flex items-start gap-sm p-md rounded-md bg-canvas shadow-md border-l-4 text-sm text-ink animate-[ui-toast-in_0.25s_cubic-bezier(0.16,1,0.3,1)]",
              toast.variant === "success" ? "border-l-success" : "border-l-danger",
            ].join(" ")}
          >
            <span
              className={[
                "flex-shrink-0 inline-flex items-center justify-center w-[22px] h-[22px] mt-px rounded-full text-xs font-bold text-on-dark",
                toast.variant === "success" ? "bg-success" : "bg-danger",
              ].join(" ")}
              aria-hidden="true"
            >
              {toast.variant === "success" ? "✓" : "!"}
            </span>
            <span className="flex-1 pt-0.5 leading-snug">{toast.message}</span>
            <button
              type="button"
              className="flex-shrink-0 bg-transparent border-0 cursor-pointer text-md leading-none text-slate hover:text-ink p-0"
              aria-label="Dismiss notification"
              onClick={() => dismiss(toast.id)}
            >
              &times;
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (context === null) {
    throw new Error("useToast must be used within a ToastProvider.");
  }
  return context;
}
