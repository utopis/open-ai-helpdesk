import { AlertTriangle, X } from 'lucide-react';
import type { ReactNode } from 'react';

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  danger?: boolean;
  busy?: boolean;
  children?: ReactNode;
  onCancel: () => void;
  onConfirm: () => void;
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = 'Confirm',
  danger = false,
  busy = false,
  children,
  onCancel,
  onConfirm,
}: ConfirmDialogProps) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true">
      <div className="fixed inset-0 bg-black/70 backdrop-blur-[2px]" onClick={busy ? undefined : onCancel} />
      <div className="relative z-10 w-full max-w-md card p-5 space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div
              className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 border ${
                danger
                  ? 'bg-rose-500/15 border-rose-500/35 text-rose-400'
                  : 'bg-indigo-500/15 border-indigo-500/35 text-indigo-400'
              }`}
            >
              <AlertTriangle className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-obsidian-text">{title}</h3>
              <p className="text-xs text-obsidian-muted mt-1 leading-relaxed">{description}</p>
            </div>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={onCancel}
            aria-label="Close dialog"
            className="p-1 rounded-md text-obsidian-muted hover:text-obsidian-text"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {children && <div className="space-y-3">{children}</div>}

        <div className="flex items-center justify-end gap-2 pt-2 border-t border-obsidian-border">
          <button type="button" disabled={busy} onClick={onCancel} className="btn-secondary text-xs">
            Cancel
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onConfirm}
            className={danger ? 'btn-danger text-xs' : 'btn-primary text-xs'}
          >
            {busy ? 'Working…' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
