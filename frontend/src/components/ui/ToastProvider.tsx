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
      setToasts((current) => [...current, { id, variant, message }]);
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
      <div className="ui-toast-stack" aria-label="Notifications" aria-live="polite">
        {toasts.map((toast) => (
          <div key={toast.id} className={`ui-toast ui-toast--${toast.variant}`}>
            <span className="ui-toast__icon" aria-hidden="true">
              {toast.variant === "success" ? "✓" : "!"}
            </span>
            <span className="ui-toast__body">{toast.message}</span>
            <button
              type="button"
              className="ui-toast__close"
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
