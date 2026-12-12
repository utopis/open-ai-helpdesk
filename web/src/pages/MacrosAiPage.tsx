import { useCallback, useEffect, useState } from 'react';
import { Check, Code2, Copy, Globe, Plus, Save, Send, Sparkles, Trash2 } from 'lucide-react';
import { api } from '../api';
import { INTENT_LABELS } from '../components/StatusBadges';
import type { AIConfig, IntentType, Macro } from '../types';

const AUTO_SEND_CANDIDATES: IntentType[] = [
  'wismo',
  'product_question',
  'return',
  'exchange',
  'refund',
  'complaint',
  'general',
];

export function MacrosAiPage() {
  const [config, setConfig] = useState<AIConfig | null>(null);
  const [macros, setMacros] = useState<Macro[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [savingConfig, setSavingConfig] = useState(false);

  const [newMacro, setNewMacro] = useState({
    name: '',
    shortcut: '',
    intent: 'general' as IntentType,
    body: '',
  });

  const [copied, setCopied] = useState(false);
  const [chatTest, setChatTest] = useState({
    customer_name: 'Jordan Lee',
    customer_email: 'maya.patel@example.com',
    body: 'Hi! Where is my order #1042?',
  });
  const [chatResult, setChatResult] = useState<string | null>(null);

  const [translateInput, setTranslateInput] = useState('Hola! Dónde está mi pedido #1049?');
  const [translateOut, setTranslateOut] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cfgRes, macRes] = await Promise.all([api.getAIConfig(), api.listMacros()]);
      setConfig(cfgRes.config);
      setMacros(macRes.macros);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load AI settings and macros');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    setSavingConfig(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.updateAIConfig(config);
      setConfig(res.config);
      setNotice('AI brand voice, policies, and per-intent auto-send settings saved.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save AI configuration');
    } finally {
      setSavingConfig(false);
    }
  };

  const toggleAutoSend = (intent: IntentType) => {
    if (!config) return;
    const exists = config.auto_send_intents.includes(intent);
    const next = exists
      ? config.auto_send_intents.filter((i) => i !== intent)
      : [...config.auto_send_intents, intent];
    setConfig({ ...config, auto_send_intents: next });
  };

  const handleCreateMacro = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await api.createMacro(newMacro);
      setNewMacro({ name: '', shortcut: '', intent: 'general', body: '' });
      setNotice('Saved reply macro created.');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create macro');
    }
  };

  const handleDeleteMacro = async (id: string) => {
    try {
      await api.deleteMacro(id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete macro');
    }
  };

  const widgetSnippet = `<script src="${window.location.origin}/widget.js" defer></script>`;

  const handleCopySnippet = async () => {
    try {
      await navigator.clipboard.writeText(widgetSnippet);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // clipboard blocked in headless context
    }
  };

  const handleTestLiveChat = async (e: React.FormEvent) => {
    e.preventDefault();
    setChatResult(null);
    try {
      const res = await api.sendLiveChatTest({
        customer_name: chatTest.customer_name,
        customer_email: chatTest.customer_email || undefined,
        body: chatTest.body,
      });
      setChatResult(
        `Created Live Chat ticket ${res.ticket.id} · intent=${res.ticket.intent} · status=${res.ticket.status}`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Live chat test failed');
    }
  };

  const handleTranslateTest = async () => {
    try {
      const res = await api.translateText(translateInput, 'en');
      setTranslateOut(`${res.translated_text} (detected: ${res.source_language.toUpperCase()}, mode: ${res.mode})`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Translation failed');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-obsidian-text">
          AI Brand Voice, Saved Macros &amp; Live Chat Widget
        </h1>
        <p className="text-xs text-obsidian-muted mt-0.5">
          Configure AI auto-triage, per-intent auto-send guardrails, reusable macros with variables, and storefront widget embed code.
        </p>
      </div>

      {error && (
        <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-400">{error}</div>
      )}
      {notice && (
        <div className="card p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      )}

      {loading || !config ? (
        <div className="card p-6 h-48 animate-pulse bg-obsidian-elevated" />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
          {/* Left: AI Brand Voice & Auto-Send */}
          <form onSubmit={(e) => void handleSaveConfig(e)} className="xl:col-span-6 card p-5 space-y-4">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-400" />
              <h2 className="text-sm font-semibold text-obsidian-text">AI Triage &amp; Brand Voice</h2>
            </div>

            <div>
              <label className="block text-xs text-obsidian-muted mb-1">Brand Voice Instructions</label>
              <textarea
                rows={3}
                value={config.brand_voice}
                onChange={(e) => setConfig({ ...config, brand_voice: e.target.value })}
                className="input-field w-full text-xs leading-relaxed"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">Tone Preset</label>
                <select
                  value={config.tone}
                  onChange={(e) => setConfig({ ...config, tone: e.target.value as AIConfig['tone'] })}
                  className="input-field w-full text-xs"
                >
                  <option value="friendly_concise">Friendly &amp; Concise</option>
                  <option value="luxury_concierge">Luxury Concierge</option>
                  <option value="direct_operational">Direct &amp; Operational</option>
                  <option value="playful_dtc">Playful DTC</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">Return Window (Days)</label>
                <input
                  type="number"
                  min={0}
                  max={365}
                  value={config.return_window_days}
                  onChange={(e) => setConfig({ ...config, return_window_days: Number(e.target.value) })}
                  className="input-field w-full text-xs font-mono"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs text-obsidian-muted mb-1">Support Signature</label>
              <input
                value={config.signature}
                onChange={(e) => setConfig({ ...config, signature: e.target.value })}
                className="input-field w-full text-xs"
              />
            </div>

            <div>
              <label className="block text-xs text-obsidian-muted mb-1">Store Policy Knowledge Notes</label>
              <textarea
                rows={3}
                value={config.policy_notes}
                onChange={(e) => setConfig({ ...config, policy_notes: e.target.value })}
                className="input-field w-full text-xs leading-relaxed"
              />
            </div>

            <div className="space-y-2 pt-2 border-t border-obsidian-border">
              <div className="text-xs font-semibold text-obsidian-text">
                Auto-Send Toggle per Intent (Otherwise Draft Requires Agent Approval)
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {AUTO_SEND_CANDIDATES.map((intent) => {
                  const checked = config.auto_send_intents.includes(intent);
                  return (
                    <label
                      key={intent}
                      className={`flex items-center gap-2 p-2 rounded-lg border text-xs cursor-pointer transition-colors ${
                        checked
                          ? 'bg-indigo-500/15 border-indigo-500/40 text-indigo-700 dark:text-indigo-300'
                          : 'bg-obsidian-elevated border-obsidian-border text-obsidian-muted'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleAutoSend(intent)}
                      />
                      <span>{INTENT_LABELS[intent]}</span>
                    </label>
                  );
                })}
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs text-obsidian-text cursor-pointer">
              <input
                type="checkbox"
                checked={config.auto_translate_enabled}
                onChange={(e) => setConfig({ ...config, auto_translate_enabled: e.target.checked })}
              />
              Enable automatic language detection &amp; English translation preview
            </label>

            <button
              type="submit"
              disabled={savingConfig}
              className="btn-primary text-xs inline-flex items-center gap-1.5"
            >
              <Save className="w-3.5 h-3.5" />
              {savingConfig ? 'Saving…' : 'Save AI Settings'}
            </button>
          </form>

          {/* Right: Macros + Widget + Translation Tester */}
          <div className="xl:col-span-6 space-y-4">
            {/* Saved Macros */}
            <div className="card p-5 space-y-3">
              <h2 className="text-sm font-semibold text-obsidian-text">
                Saved Replies / Macros ({macros.length})
              </h2>
              <p className="text-[11px] text-obsidian-muted">
                Supported variables:{' '}
                <code className="font-mono text-indigo-400">
                  {'{{customer_name}} {{order_number}} {{tracking_number}} {{tracking_url}} {{brand_name}} {{return_window}}'}
                </code>
              </p>

              {macros.length === 0 ? (
                <div className="text-xs text-obsidian-muted py-4 text-center border border-dashed border-obsidian-border rounded-lg">
                  No saved macros yet. Create your first saved reply below.
                </div>
              ) : (
                <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                  {macros.map((m) => (
                    <div
                      key={m.id}
                      className="p-3 rounded-lg bg-obsidian-elevated border border-obsidian-border space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-400">
                            {m.shortcut}
                          </span>
                          <span className="text-xs font-semibold text-obsidian-text truncate">{m.name}</span>
                        </div>
                        <button
                          type="button"
                          onClick={() => void handleDeleteMacro(m.id)}
                          aria-label={`Delete macro ${m.name}`}
                          className="text-obsidian-muted hover:text-rose-400 shrink-0"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      <p className="text-[11px] text-obsidian-muted whitespace-pre-wrap line-clamp-2">{m.body}</p>
                    </div>
                  ))}
                </div>
              )}

              <form onSubmit={(e) => void handleCreateMacro(e)} className="pt-3 border-t border-obsidian-border space-y-2">
                <div className="text-xs font-semibold text-obsidian-text">Add Macro</div>
                <div className="grid grid-cols-3 gap-2">
                  <input
                    required
                    value={newMacro.name}
                    onChange={(e) => setNewMacro({ ...newMacro, name: e.target.value })}
                    placeholder="Macro Name"
                    className="input-field col-span-2 text-xs"
                  />
                  <input
                    required
                    value={newMacro.shortcut}
                    onChange={(e) => setNewMacro({ ...newMacro, shortcut: e.target.value })}
                    placeholder="/shortcut"
                    className="input-field text-xs font-mono"
                  />
                </div>
                <textarea
                  required
                  rows={3}
                  value={newMacro.body}
                  onChange={(e) => setNewMacro({ ...newMacro, body: e.target.value })}
                  placeholder="Hi {{customer_name}}, your order {{order_number}} tracking is {{tracking_number}}."
                  className="input-field w-full text-xs"
                />
                <button type="submit" className="btn-primary text-xs inline-flex items-center gap-1.5">
                  <Plus className="w-3.5 h-3.5" />
                  Create Macro
                </button>
              </form>
            </div>

            {/* Embeddable Live Chat Widget */}
            <div className="card p-5 space-y-3">
              <div className="flex items-center gap-2">
                <Code2 className="w-4 h-4 text-indigo-400" />
                <h2 className="text-sm font-semibold text-obsidian-text">Embeddable Live Chat Widget</h2>
              </div>
              <p className="text-xs text-obsidian-muted">
                Paste this single script tag before <code className="font-mono">&lt;/body&gt;</code> in your Shopify theme to accept live chats directly into this inbox:
              </p>
              <div className="flex items-center gap-2">
                <code className="flex-1 p-2.5 rounded-lg bg-obsidian-elevated border border-obsidian-border text-[11px] font-mono text-indigo-400 overflow-x-auto">
                  {widgetSnippet}
                </code>
                <button
                  type="button"
                  onClick={() => void handleCopySnippet()}
                  className="btn-secondary text-xs inline-flex items-center gap-1 shrink-0"
                >
                  {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                  {copied ? 'Copied' : 'Copy'}
                </button>
              </div>

              <form onSubmit={(e) => void handleTestLiveChat(e)} className="pt-2 border-t border-obsidian-border space-y-2">
                <div className="text-xs font-medium text-obsidian-text">Test Live Chat Webhook</div>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    required
                    value={chatTest.customer_name}
                    onChange={(e) => setChatTest({ ...chatTest, customer_name: e.target.value })}
                    placeholder="Visitor name"
                    className="input-field text-xs"
                  />
                  <input
                    type="email"
                    value={chatTest.customer_email}
                    onChange={(e) => setChatTest({ ...chatTest, customer_email: e.target.value })}
                    placeholder="Email (optional)"
                    className="input-field text-xs"
                  />
                </div>
                <div className="flex gap-2">
                  <input
                    required
                    value={chatTest.body}
                    onChange={(e) => setChatTest({ ...chatTest, body: e.target.value })}
                    placeholder="Test customer message…"
                    className="input-field flex-1 text-xs"
                  />
                  <button type="submit" className="btn-secondary text-xs inline-flex items-center gap-1 shrink-0">
                    <Send className="w-3.5 h-3.5" />
                    Send Test
                  </button>
                </div>
                {chatResult && (
                  <div className="text-[11px] text-emerald-700 dark:text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 rounded p-2">
                    {chatResult}
                  </div>
                )}
              </form>
            </div>

            {/* Auto-Translate Sandbox */}
            <div className="card p-5 space-y-2.5">
              <div className="flex items-center gap-2">
                <Globe className="w-4 h-4 text-indigo-400" />
                <h2 className="text-sm font-semibold text-obsidian-text">Language Detect &amp; Auto-Translate Test</h2>
              </div>
              <div className="flex gap-2">
                <input
                  value={translateInput}
                  onChange={(e) => setTranslateInput(e.target.value)}
                  className="input-field flex-1 text-xs"
                />
                <button
                  type="button"
                  onClick={() => void handleTranslateTest()}
                  className="btn-secondary text-xs shrink-0"
                >
                  Translate → EN
                </button>
              </div>
              {translateOut && (
                <div className="text-xs text-obsidian-text bg-obsidian-elevated border border-obsidian-border rounded p-2.5">
                  {translateOut}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
