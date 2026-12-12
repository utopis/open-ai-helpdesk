import { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Download,
  Eye,
  EyeOff,
  MessageSquareReply,
  Play,
  Plus,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import { api } from '../api';
import { IntentBadge, StatusBadge, formatRelativeTime } from '../components/StatusBadges';
import type { AdComment, ModerationAuditLog, ModerationRule } from '../types';

export function ModerationPage() {
  const [comments, setComments] = useState<AdComment[]>([]);
  const [rules, setRules] = useState<ModerationRule[]>([]);
  const [logs, setLogs] = useState<ModerationAuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [platformFilter, setPlatformFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [replyOpenId, setReplyOpenId] = useState<string | null>(null);
  const [replyDraft, setReplyDraft] = useState('');

  const [newRule, setNewRule] = useState({
    name: '',
    rule_type: 'keyword' as 'keyword' | 'regex' | 'link_domain',
    pattern: '',
    action: 'auto_hide' as 'auto_hide' | 'auto_reply' | 'flag',
    reply_template: '',
  });

  const [simComment, setSimComment] = useState({
    platform: 'instagram' as 'facebook' | 'instagram' | 'tiktok',
    ad_name: 'UGC Hook #14 — Glass Skin Routine',
    author_name: 'Shopper',
    author_handle: '@shopper_test',
    body: '',
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cRes, rRes, lRes] = await Promise.all([
        api.listModerationComments({
          platform: platformFilter || undefined,
          status: statusFilter || undefined,
        }),
        api.listModerationRules(),
        api.listModerationAuditLogs(),
      ]);
      setComments(cRes.comments);
      setRules(rRes.rules);
      setLogs(lRes.logs);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load moderation queue');
    } finally {
      setLoading(false);
    }
  }, [platformFilter, statusFilter]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleAction = async (id: string, action: string, reply_text?: string) => {
    setError(null);
    setNotice(null);
    try {
      await api.moderateComment(id, { action, actor: 'Support Agent', reply_text });
      setReplyOpenId(null);
      setReplyDraft('');
      setNotice(`Comment ${action} action logged.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Moderation action failed');
    }
  };

  const handleRunRules = async () => {
    setError(null);
    try {
      const res = await api.runModerationRules();
      setNotice(`Evaluated ${res.evaluated} pending ad comments against active moderation rules.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Rule execution failed');
    }
  };

  const handleCreateRule = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.createModerationRule({
        ...newRule,
        reply_template: newRule.action === 'auto_reply' ? newRule.reply_template : null,
      });
      setNewRule({ name: '', rule_type: 'keyword', pattern: '', action: 'auto_hide', reply_template: '' });
      setNotice('Moderation rule created.');
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create rule');
    }
  };

  const handleToggleRule = async (rule: ModerationRule) => {
    try {
      await api.updateModerationRule(rule.id, { enabled: !rule.enabled });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update rule');
    }
  };

  const handleDeleteRule = async (id: string) => {
    try {
      await api.deleteModerationRule(id);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete rule');
    }
  };

  const handleIngestComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!simComment.body.trim()) return;
    setError(null);
    try {
      const res = await api.ingestModerationComment(simComment);
      setSimComment({ ...simComment, body: '' });
      setNotice(
        `Ingested ${res.comment.platform} comment -> status: ${res.comment.status}` +
          (res.comment.matched_rule ? ` (matched "${res.comment.matched_rule}")` : '')
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to ingest ad comment');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-obsidian-text">
            Ad-Comment Moderation Queue
          </h1>
          <p className="text-xs text-obsidian-muted mt-0.5">
            Auto-hide spam, hate, and competitor links across Facebook, Instagram, and TikTok ads, and auto-reply to product questions.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a href="/api/exports/moderation.csv" className="btn-secondary text-xs inline-flex items-center gap-1.5">
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </a>
          <button
            type="button"
            onClick={() => void handleRunRules()}
            className="btn-primary text-xs inline-flex items-center gap-1.5"
          >
            <Play className="w-3.5 h-3.5" />
            Run Rules on Pending
          </button>
        </div>
      </div>

      {error && (
        <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-400">{error}</div>
      )}
      {notice && (
        <div className="card p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      )}

      {/* Filter Bar */}
      <div className="card p-3 flex flex-wrap items-center gap-2">
        <select
          aria-label="Filter by platform"
          value={platformFilter}
          onChange={(e) => setPlatformFilter(e.target.value)}
          className="input-field text-xs"
        >
          <option value="">All Platforms</option>
          <option value="facebook">Facebook Ads</option>
          <option value="instagram">Instagram Ads</option>
          <option value="tiktok">TikTok Ads</option>
        </select>
        <select
          aria-label="Filter by moderation status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="input-field text-xs"
        >
          <option value="">All Statuses</option>
          <option value="pending">Pending Review</option>
          <option value="approved">Approved</option>
          <option value="hidden">Hidden</option>
          <option value="replied">Replied</option>
        </select>
        <span className="text-xs text-obsidian-muted ml-auto">
          {comments.length} comment{comments.length === 1 ? '' : 's'} shown
        </span>
      </div>

      {/* Main Split: Comments Queue + Rules & Test Ingest */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        <div className="xl:col-span-7 space-y-3">
          {loading ? (
            <div className="card p-6 space-y-3 animate-pulse">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-24 bg-obsidian-elevated rounded-lg" />
              ))}
            </div>
          ) : comments.length === 0 ? (
            <div className="card p-8 text-center space-y-2">
              <ShieldAlert className="w-7 h-7 text-obsidian-muted mx-auto" />
              <div className="text-sm font-medium text-obsidian-text">No ad comments in this view</div>
              <p className="text-xs text-obsidian-muted">
                Adjust filters or simulate an incoming comment on the right to test your moderation rules.
              </p>
            </div>
          ) : (
            comments.map((c) => (
              <div key={c.id} className="card p-4 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="px-2 py-0.5 rounded text-[10px] font-semibold uppercase bg-obsidian-elevated border border-obsidian-border text-obsidian-text">
                      {c.platform}
                    </span>
                    <StatusBadge status={c.status} />
                    <IntentBadge intent={c.intent} />
                    {c.matched_rule && (
                      <span className="text-[11px] px-2 py-0.5 rounded bg-indigo-500/10 text-indigo-400 border border-indigo-500/25">
                        Rule: {c.matched_rule}
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] text-obsidian-muted">{formatRelativeTime(c.created_at)}</span>
                </div>

                <div className="text-[11px] text-obsidian-muted">
                  <span className="font-semibold text-obsidian-text">{c.author_handle}</span> on{' '}
                  <span className="text-obsidian-text">{c.ad_name}</span> ({c.campaign_name})
                </div>

                <p className="text-xs text-obsidian-text bg-obsidian-elevated p-3 rounded-lg border border-obsidian-border leading-relaxed">
                  {c.body}
                </p>

                {c.reply_text && (
                  <div className="text-xs p-2.5 rounded-lg bg-indigo-500/10 border border-indigo-500/30 text-obsidian-text">
                    <span className="font-semibold text-indigo-400">Public Reply: </span>
                    {c.reply_text}
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  {c.status !== 'approved' && (
                    <button
                      type="button"
                      onClick={() => void handleAction(c.id, 'approve')}
                      className="btn-secondary py-1 px-2.5 text-xs inline-flex items-center gap-1"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                      Approve
                    </button>
                  )}
                  {c.status !== 'hidden' ? (
                    <button
                      type="button"
                      onClick={() => void handleAction(c.id, 'hide')}
                      className="btn-danger py-1 px-2.5 text-xs inline-flex items-center gap-1"
                    >
                      <EyeOff className="w-3.5 h-3.5" />
                      Hide
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => void handleAction(c.id, 'unhide')}
                      className="btn-secondary py-1 px-2.5 text-xs inline-flex items-center gap-1"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      Unhide
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setReplyOpenId(replyOpenId === c.id ? null : c.id);
                      setReplyDraft(c.reply_text ?? '');
                    }}
                    className="btn-secondary py-1 px-2.5 text-xs inline-flex items-center gap-1"
                  >
                    <MessageSquareReply className="w-3.5 h-3.5" />
                    Reply
                  </button>
                </div>

                {replyOpenId === c.id && (
                  <div className="pt-2 border-t border-obsidian-border flex flex-col sm:flex-row gap-2">
                    <input
                      type="text"
                      value={replyDraft}
                      onChange={(e) => setReplyDraft(e.target.value)}
                      placeholder="Write public reply to this ad comment…"
                      className="input-field flex-1 text-xs"
                    />
                    <button
                      type="button"
                      disabled={!replyDraft.trim()}
                      onClick={() => void handleAction(c.id, 'reply', replyDraft)}
                      className="btn-primary text-xs shrink-0"
                    >
                      Post Reply
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        {/* Right: Rules + Test Ingest */}
        <div className="xl:col-span-5 space-y-4">
          {/* Active Rules */}
          <div className="card p-4 space-y-3">
            <h2 className="text-sm font-semibold text-obsidian-text">Auto-Moderation Rules</h2>
            {rules.length === 0 ? (
              <p className="text-xs text-obsidian-muted">No rules configured yet.</p>
            ) : (
              <div className="space-y-2">
                {rules.map((r) => (
                  <div
                    key={r.id}
                    className="p-3 rounded-lg bg-obsidian-elevated border border-obsidian-border space-y-1.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <input
                          type="checkbox"
                          checked={r.enabled}
                          onChange={() => void handleToggleRule(r)}
                          aria-label={`Toggle rule ${r.name}`}
                        />
                        <span className="text-xs font-semibold text-obsidian-text truncate">{r.name}</span>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <span className="text-[10px] font-mono text-obsidian-muted">{r.hits_count} hits</span>
                        <button
                          type="button"
                          onClick={() => void handleDeleteRule(r.id)}
                          aria-label={`Delete rule ${r.name}`}
                          className="text-obsidian-muted hover:text-rose-400"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-1.5 text-[10px]">
                      <span className="px-1.5 py-0.5 rounded bg-obsidian-surface border border-obsidian-border font-mono">
                        {r.rule_type}
                      </span>
                      <span className="px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-400 font-mono">
                        {r.action}
                      </span>
                    </div>
                    <div className="text-[11px] font-mono text-obsidian-muted break-all">{r.pattern}</div>
                  </div>
                ))}
              </div>
            )}

            {/* Add Rule Form */}
            <form onSubmit={(e) => void handleCreateRule(e)} className="pt-3 border-t border-obsidian-border space-y-2">
              <div className="text-xs font-semibold text-obsidian-text">Add Moderation Rule</div>
              <input
                required
                value={newRule.name}
                onChange={(e) => setNewRule({ ...newRule, name: e.target.value })}
                placeholder="Rule name (e.g. Hide Competitor Domains)"
                className="input-field w-full text-xs"
              />
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={newRule.rule_type}
                  onChange={(e) =>
                    setNewRule({ ...newRule, rule_type: e.target.value as 'keyword' | 'regex' | 'link_domain' })
                  }
                  className="input-field text-xs"
                >
                  <option value="keyword">Keywords (comma-separated)</option>
                  <option value="link_domain">Link Domains</option>
                  <option value="regex">Regex Pattern</option>
                </select>
                <select
                  value={newRule.action}
                  onChange={(e) =>
                    setNewRule({ ...newRule, action: e.target.value as 'auto_hide' | 'auto_reply' | 'flag' })
                  }
                  className="input-field text-xs"
                >
                  <option value="auto_hide">Auto-Hide</option>
                  <option value="auto_reply">Auto-Reply</option>
                  <option value="flag">Flag for Review</option>
                </select>
              </div>
              <input
                required
                value={newRule.pattern}
                onChange={(e) => setNewRule({ ...newRule, pattern: e.target.value })}
                placeholder="Pattern (e.g. spamdomain.com, bit.ly)"
                className="input-field w-full text-xs font-mono"
              />
              {newRule.action === 'auto_reply' && (
                <textarea
                  rows={2}
                  value={newRule.reply_template}
                  onChange={(e) => setNewRule({ ...newRule, reply_template: e.target.value })}
                  placeholder="Auto-reply template (supports {{author_handle}} and {{brand_name}})"
                  className="input-field w-full text-xs"
                />
              )}
              <button type="submit" className="btn-primary text-xs w-full inline-flex items-center justify-center gap-1.5">
                <Plus className="w-3.5 h-3.5" />
                Save Rule
              </button>
            </form>
          </div>

          {/* Test / Simulate Incoming Ad Comment */}
          <form onSubmit={(e) => void handleIngestComment(e)} className="card p-4 space-y-2.5">
            <h2 className="text-sm font-semibold text-obsidian-text">Test Inbound Ad Comment</h2>
            <p className="text-[11px] text-obsidian-muted">
              Simulates a Meta/TikTok ad comment webhook and runs your auto-moderation rules immediately.
            </p>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={simComment.platform}
                onChange={(e) =>
                  setSimComment({ ...simComment, platform: e.target.value as 'facebook' | 'instagram' | 'tiktok' })
                }
                className="input-field text-xs"
              >
                <option value="instagram">Instagram Ad</option>
                <option value="facebook">Facebook Ad</option>
                <option value="tiktok">TikTok Ad</option>
              </select>
              <input
                value={simComment.author_handle}
                onChange={(e) => setSimComment({ ...simComment, author_handle: e.target.value })}
                placeholder="@handle"
                className="input-field text-xs"
              />
            </div>
            <textarea
              required
              rows={2}
              value={simComment.body}
              onChange={(e) => setSimComment({ ...simComment, body: e.target.value })}
              placeholder="Try: 'Check out cheapskincare.shop' or 'Is this fragrance-free for sensitive skin?'"
              className="input-field w-full text-xs"
            />
            <button type="submit" className="btn-secondary text-xs w-full">
              Ingest &amp; Evaluate Comment
            </button>
          </form>
        </div>
      </div>

      {/* Audit Log Table */}
      <div className="card p-4 space-y-3">
        <h2 className="text-sm font-semibold text-obsidian-text">Moderation Audit Log</h2>
        {logs.length === 0 ? (
          <p className="text-xs text-obsidian-muted">No moderation actions recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-obsidian-border text-obsidian-muted">
                  <th className="py-2 pr-3 font-medium">When</th>
                  <th className="py-2 pr-3 font-medium">Action</th>
                  <th className="py-2 pr-3 font-medium">Mode</th>
                  <th className="py-2 pr-3 font-medium">Rule</th>
                  <th className="py-2 font-medium">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-obsidian-border">
                {logs.slice(0, 20).map((log) => (
                  <tr key={log.id}>
                    <td className="py-2 pr-3 text-obsidian-muted whitespace-nowrap">
                      {formatRelativeTime(log.created_at)}
                    </td>
                    <td className="py-2 pr-3 font-mono uppercase text-[11px] text-indigo-400">
                      {log.action}
                    </td>
                    <td className="py-2 pr-3 uppercase text-[10px] text-obsidian-muted">{log.mode}</td>
                    <td className="py-2 pr-3 text-obsidian-text">{log.rule_name || 'Manual'}</td>
                    <td className="py-2 text-obsidian-muted">{log.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
