"use client";

import { useEffect, useRef, type ReactNode, type SyntheticEvent } from "react";
import { cx } from "@/lib/cx";
import { Button } from "./button";

interface OverlayProps {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
}

/**
 * Native <dialog> gives us focus trapping, Esc-to-close and an inert page behind it for free.
 * Content is mounted only while open, so every open starts from fresh form state.
 */
function cancelDialog(onClose: () => void) {
  return (event: SyntheticEvent<HTMLDialogElement>) => {
    // Escape in a nested dialog should close only the inner one.
    if (event.target !== event.currentTarget) return;
    event.preventDefault();
    onClose();
  };
}

function useDialog(open: boolean) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || !open) return;
    dialog.showModal();
    // Next.js can hide routes while retaining their DOM. Release the modal's top layer on cleanup.
    return () => dialog.close();
  }, [open]);
  return ref;
}

export function Modal({ open, onClose, title, children, footer, wide }: OverlayProps & { wide?: boolean }) {
  const ref = useDialog(open);
  return (
    <dialog
      ref={ref}
      onCancel={cancelDialog(onClose)}
      onClick={(e) => e.target === e.currentTarget && onClose()}
      aria-label={title}
      className={cx("m-auto w-[calc(100%-2rem)] rounded-xl bg-surface p-0 text-ink shadow-xl", wide ? "max-w-2xl" : "max-w-md")}
    >
      {open && (
        <div className="flex max-h-[90dvh] flex-col">
          <div className="flex items-center justify-between border-b border-line px-6 py-4">
            <h2 className="text-lg font-semibold">{title}</h2>
            <button type="button" onClick={onClose} aria-label="Close" className="rounded p-1 text-muted hover:bg-canvas">
              <svg aria-hidden viewBox="0 0 16 16" className="size-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                <path d="m4 4 8 8M12 4l-8 8" />
              </svg>
            </button>
          </div>
          <div className="overflow-y-auto px-6 py-5">{children}</div>
          {footer && <div className="flex justify-end gap-2 border-t border-line px-6 py-4">{footer}</div>}
        </div>
      )}
    </dialog>
  );
}

export function Drawer({ open, onClose, title, children }: Omit<OverlayProps, "footer">) {
  const ref = useDialog(open);
  return (
    <dialog
      ref={ref}
      onCancel={cancelDialog(onClose)}
      onClick={(e) => e.target === e.currentTarget && onClose()}
      aria-label={title}
      className="m-0 ml-auto h-dvh max-h-dvh w-full max-w-[600px] bg-surface p-0 text-ink shadow-xl"
    >
      {open && <div className="flex h-full flex-col">{children}</div>}
    </dialog>
  );
}

export function ConfirmDialog({
  open,
  onClose,
  title,
  message,
  confirmLabel,
  onConfirm,
  loading,
  error,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  message: ReactNode;
  confirmLabel: string;
  onConfirm: () => void;
  loading?: boolean;
  error?: ReactNode;
}) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="danger" loading={loading} onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      <div className="space-y-3 text-sm">
        <p>{message}</p>
        {error}
      </div>
    </Modal>
  );
}
