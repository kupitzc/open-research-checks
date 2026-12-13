import { useState, type ReactNode } from 'react';
import { errText } from './types';
export function Form({
  children,
  onSave,
  className = 'stack',
}: {
  children: ReactNode;
  onSave: (data: FormData) => Promise<unknown>;
  className?: string;
}) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  return (
    <form
      className={className}
      onSubmit={async (e) => {
        e.preventDefault();
        if (busy) return;
        const data = new FormData(e.currentTarget);
        setError('');
        setBusy(true);
        try {
          await onSave(data);
        } catch (e) {
          setError(errText(e));
        } finally {
          setBusy(false);
        }
      }}
    >
      <fieldset disabled={busy} className="inputs">
        {children}
      </fieldset>
      {error && (
        <p role="alert" className="alert">
          {error}
        </p>
      )}
    </form>
  );
}
export function Action({
  children,
  onClick,
  secondary = false,
  danger = false,
}: {
  children: ReactNode;
  onClick: () => Promise<unknown>;
  secondary?: boolean;
  danger?: boolean;
}) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  return (
    <span className="action">
      <button
        className={danger ? 'danger' : secondary ? 'secondary' : ''}
        type="button"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          setError('');
          try {
            await onClick();
          } catch (e) {
            setError(errText(e));
          } finally {
            setBusy(false);
          }
        }}
      >
        {children}
      </button>
      {error && (
        <span role="alert" className="alert">
          {error}
        </span>
      )}
    </span>
  );
}
export const field = (data: FormData, name: string) => String(data.get(name) ?? '');
export function Check({ name, children }: { name: string; children: ReactNode }) {
  return (
    <label className="check">
      <input type="checkbox" name={name} required />
      {children}
    </label>
  );
}
export function Details({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details>
      <summary>{title}</summary>
      <div className="inside">{children}</div>
    </details>
  );
}
export function Copy({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="copy">
      <label>
        {label}
        <input value={value} readOnly onFocus={(e) => e.target.select()} />
      </label>
      <Action
        secondary
        onClick={async () => {
          await navigator.clipboard.writeText(value);
          setCopied(true);
        }}
      >
        {copied ? 'Copied' : 'Copy'}
      </Action>
    </div>
  );
}
