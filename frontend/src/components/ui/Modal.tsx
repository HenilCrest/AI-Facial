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
      className="ui-modal-overlay"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div className="ui-modal" role="dialog" aria-modal="true" aria-label={title}>
        {title && (
          <div className="ui-modal__header">
            <h2 className="ui-modal__title">{title}</h2>
            <button type="button" className="ui-modal__close" onClick={onClose} aria-label="Close">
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
