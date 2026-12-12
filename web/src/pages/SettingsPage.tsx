import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, KeyRound, RotateCcw, Save, Shield } from 'lucide-react';
import { api } from '../api';
import { ConfirmDialog } from '../components/ConfirmDialog';
import type { IntegrationStatus, MaskedSetting } from '../types';

const GROUP_LABELS: Record<string, string> = {
  general: 'Brand & SLA Targets',
  ai: 'AI / OpenAI-Compatible Endpoint (incl. Ollama)',
  shopify: 'Shopify Admin GraphQL API',
  meta: 'Meta Graph API (FB / IG Comments & DMs)',
  whatsapp: 'WhatsApp Cloud API',
  tiktok: 'TikTok Business API',
  webhooks: 'Inbound Webhook Security',
};

interface SettingsPageProps {
  onRefreshGlobal: () => void;
}

export function SettingsPage({ onRefreshGlobal }: SettingsPageProps) {
  const [settings, setSettings] = useState<MaskedSetting[]>([]);
  const [integrations, setIntegrations] = useState<IntegrationStatus[]>([]);
  const [draftValues, setDraftValues] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [resetOpen, setResetOpen] = useState(false);
  const [resetBusy, setResetBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getSettings();
      setSettings(res.settings);
      setIntegrations(res.integrations);
      const initial: Record<string, string> = {};
      res.settings.forEach((s) => {
        initial[s.key] = s.masked_value;
      });
      setDraftValues(initial);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load settings');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const changed: Record<string, string> = {};
      settings.forEach((s) => {
        const current = draftValues[s.key] ?? '';
        if (current !== s.masked_value) {
          changed[s.key] = current;
        }
      });
      const res = await api.updateSettings(changed);
      setSettings(res.settings);
      setIntegrations(res.integrations);
      const refreshed: Record<string, string> = {};
      res.settings.forEach((s) => {
        refreshed[s.key] = s.masked_value;
      });
      setDraftValues(refreshed);
      setNotice(
        res.count > 0
          ? `Saved ${res.count} setting${res.count === 1 ? '' : 's'} securely to local .env.`
          : 'No setting changes detected.'
      );
      onRefreshGlobal();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings');
    } finally {
      setSaving(false);
    }
  };

  const handleResetDemo = async () => {
    setResetBusy(true);
    setError(null);
    try {
      await api.resetDemo();
      setResetOpen(false);
      setNotice('Deterministic demo data restored.');
      onRefreshGlobal();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Demo reset failed');
    } finally {
      setResetBusy(false);
    }
  };

  const groups = Array.from(new Set(settings.map((s) => s.group)));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-obsidian-text">
            Settings &amp; Live Integrations
          </h1>
          <p className="text-xs text-obsidian-muted mt-0.5">
            API keys are masked, validated against injection, stored in local <code className="font-mono">.env</code>, and never returned in plaintext.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setResetOpen(true)}
          className="btn-secondary text-xs inline-flex items-center gap-1.5"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          Reset Demo Data
        </button>
      </div>

      {error && (
        <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-400">{error}</div>
      )}
      {notice && (
        <div className="card p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* Integration Status Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {integrations.map((item) => (
          <div key={item.id} className="card p-4 space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-obsidian-text">{item.name}</span>
              <span
                className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase border ${
                  item.mode === 'live'
                    ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30'
                    : 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30'
                }`}
              >
                {item.mode}
              </span>
            </div>
            <p className="text-[11px] text-obsidian-muted leading-relaxed">{item.detail}</p>
          </div>
        ))}
      </div>

      {/* Settings Form */}
      {loading ? (
        <div className="card p-6 h-64 animate-pulse bg-obsidian-elevated" />
      ) : (
        <form onSubmit={(e) => void handleSave(e)} className="space-y-4">
          {groups.map((grp) => (
            <div key={grp} className="card p-5 space-y-3.5">
              <div className="flex items-center gap-2">
                <KeyRound className="w-4 h-4 text-indigo-400" />
                <h2 className="text-sm font-semibold text-obsidian-text">
                  {GROUP_LABELS[grp] ?? grp}
                </h2>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                {settings
                  .filter((s) => s.group === grp)
                  .map((s) => (
                    <div key={s.key} className="space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <label htmlFor={`setting-${s.key}`} className="text-xs font-medium text-obsidian-text">
                          {s.label}
                        </label>
                        {s.secret && s.configured && (
                          <span className="text-[10px] font-mono text-emerald-600 dark:text-emerald-400 inline-flex items-center gap-1">
                            <Shield className="w-3 h-3" /> Configured
                          </span>
                        )}
                      </div>
                      <input
                        id={`setting-${s.key}`}
                        type={s.secret ? 'password' : 'text'}
                        value={draftValues[s.key] ?? ''}
                        onChange={(e) => setDraftValues({ ...draftValues, [s.key]: e.target.value })}
                        placeholder={s.placeholder}
                        autoComplete="off"
                        className="input-field w-full text-xs font-mono"
                      />
                      <p className="text-[11px] text-obsidian-muted">{s.help}</p>
                    </div>
                  ))}
              </div>
            </div>
          ))}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="btn-primary text-xs inline-flex items-center gap-1.5"
            >
              <Save className="w-3.5 h-3.5" />
              {saving ? 'Saving to .env…' : 'Save Settings'}
            </button>
          </div>
        </form>
      )}

      <ConfirmDialog
        open={resetOpen}
        title="Reset Demo Database?"
        description="This replaces all local tickets, orders, macros, and moderation logs with the deterministic demo dataset."
        confirmLabel="Reset Demo Data"
        danger
        busy={resetBusy}
        onCancel={() => setResetOpen(false)}
        onConfirm={() => void handleResetDemo()}
      />
    </div>
  );
}
