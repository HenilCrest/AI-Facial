// Modal UI primitive (TASK-4.3) — prop-driven, no business logic or API calls.
import type { ReactNode } from "react";

export interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title?: string;
  children: ReactNode;
  footer?: ReactNode;
}

export function Modal({ isOpen, onClose, title, children, footer }: ModalProps) {
  if (!isOpen) {
    return null;
  }

  return (
    <div
      className="fixed inset-0 z-[1000] flex items-center justify-center p-md bg-[rgba(11,15,16,0.55)]"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        className="w-full max-w-[480px] max-h-[90vh] overflow-y-auto rounded-lg bg-canvas p-lg shadow-md"
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        {title && (
          <div className="flex items-center justify-between mb-md">
            <h2 className="text-lg font-semibold m-0">{title}</h2>
            <button
              type="button"
              className="bg-transparent border-0 cursor-pointer text-lg leading-none text-slate hover:text-ink"
              onClick={onClose}
              aria-label="Close"
            >
              ×
            </button>
          </div>
        )}
        {children}
        {footer}
      </div>
    </div>
  );
}
