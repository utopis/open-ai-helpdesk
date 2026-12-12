import { useCallback, useEffect, useState } from 'react';
import {
  ArrowLeft,
  Bot,
  Check,
  Download,
  Globe,
  MessageSquarePlus,
  Plus,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  Tag,
  Trash2,
  X,
} from 'lucide-react';
import { api } from '../api';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { ShopifyOrderSidebar } from '../components/ShopifyOrderSidebar';
import {
  CHANNEL_META,
  ChannelBadge,
  IntentBadge,
  PriorityBadge,
  SentimentBadge,
  StatusBadge,
  formatRelativeTime,
} from '../components/StatusBadges';
import type {
  ChannelType,
  Macro,
  ShopifySidebarData,
  Ticket,
  TicketPriority,
  TicketStatus,
} from '../types';

const CHANNELS: ChannelType[] = [
  'email',
  'live_chat',
  'whatsapp',
  'instagram_dm',
  'fb_ad_comment',
  'ig_ad_comment',
  'tiktok_ad_comment',
];

interface InboxPageProps {
  onRefreshGlobal: () => void;
}

export function InboxPage({ onRefreshGlobal }: InboxPageProps) {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [assignees, setAssignees] = useState<string[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState<string | null>(null);

  const [channelFilter, setChannelFilter] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [priorityFilter, setPriorityFilter] = useState<string>('');
  const [assigneeFilter, setAssigneeFilter] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState('');

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [activeTicket, setActiveTicket] = useState<Ticket | null>(null);
  const [shopifyData, setShopifyData] = useState<ShopifySidebarData | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const [macros, setMacros] = useState<Macro[]>([]);
  const [replyBody, setReplyBody] = useState('');
  const [isInternal, setIsInternal] = useState(false);
  const [sendingReply, setSendingReply] = useState(false);

  const [draftText, setDraftText] = useState('');
  const [draftBusy, setDraftBusy] = useState(false);

  const [newTag, setNewTag] = useState('');
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const [createOpen, setCreateOpen] = useState(false);
  const [createBusy, setCreateBusy] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [newTicket, setNewTicket] = useState({
    channel: 'email' as ChannelType,
    customer_name: '',
    customer_email: '',
    order_number: '',
    priority: 'normal' as TicketPriority,
    subject: '',
    body: '',
  });

  const loadList = useCallback(async () => {
    setListLoading(true);
    setListError(null);
    try {
      const res = await api.listTickets({
        channel: channelFilter || undefined,
        status: statusFilter || undefined,
        priority: priorityFilter || undefined,
        assignee: assigneeFilter || undefined,
        q: searchQuery.trim() || undefined,
      });
      setTickets(res.tickets);
      setAssignees(res.facets.assignees);
      setSelectedId((prev) => {
        if (prev && res.tickets.some((t) => t.id === prev)) return prev;
        return res.tickets[0]?.id ?? null;
      });
    } catch (err) {
      setListError(err instanceof Error ? err.message : 'Failed to load tickets');
    } finally {
      setListLoading(false);
    }
  }, [channelFilter, statusFilter, priorityFilter, assigneeFilter, searchQuery]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    api
      .listMacros()
      .then((res) => setMacros(res.macros))
      .catch(() => {});
  }, []);

  const loadDetail = useCallback(async (id: string) => {
    setDetailLoading(true);
    setDetailError(null);
    try {
      const res = await api.getTicket(id);
      setActiveTicket(res.ticket);
      setShopifyData(res.shopify);
      setDraftText(res.ticket.ai_draft ?? '');
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Failed to load conversation');
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    if (selectedId) {
      void loadDetail(selectedId);
    } else {
      setActiveTicket(null);
      setShopifyData(null);
    }
  }, [selectedId, loadDetail]);

  const handlePatchTicket = async (updates: Record<string, unknown>) => {
    if (!activeTicket) return;
    try {
      const res = await api.updateTicket(activeTicket.id, updates);
      setActiveTicket(res.ticket);
      setTickets((prev) =>
        prev.map((t) => (t.id === res.ticket.id ? { ...t, ...res.ticket } : t))
      );
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Update failed');
    }
  };

  const handleAddTag = async () => {
    if (!activeTicket || !newTag.trim()) return;
    const cleaned = newTag.trim().toLowerCase();
    const next = Array.from(new Set([...(activeTicket.tags ?? []), cleaned]));
    setNewTag('');
    await handlePatchTicket({ tags: next });
  };

  const handleRemoveTag = async (tag: string) => {
    if (!activeTicket) return;
    await handlePatchTicket({ tags: activeTicket.tags.filter((t) => t !== tag) });
  };

  const handleSendReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeTicket || !replyBody.trim()) return;
    setSendingReply(true);
    setDetailError(null);
    try {
      const res = await api.postMessage(activeTicket.id, {
        sender_type: 'agent',
        sender_name: 'Support Agent',
        body: replyBody.trim(),
        is_internal: isInternal,
        mark_status: isInternal ? undefined : 'pending',
      });
      setActiveTicket(res.ticket);
      setReplyBody('');
      void loadList();
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Failed to send reply');
    } finally {
      setSendingReply(false);
    }
  };

  const handleApplyMacro = async (macroId: string) => {
    if (!macroId || !activeTicket) return;
    try {
      const res = await api.renderMacro(macroId, activeTicket.id);
      setReplyBody(res.rendered);
      setIsInternal(false);
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Failed to render macro');
    }
  };

  const handleRegenerateDraft = async () => {
    if (!activeTicket) return;
    setDraftBusy(true);
    setDetailError(null);
    try {
      const res = await api.regenerateDraft(activeTicket.id);
      setActiveTicket(res.ticket);
      setDraftText(res.ticket.ai_draft ?? '');
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Failed to regenerate AI draft');
    } finally {
      setDraftBusy(false);
    }
  };

  const handleApproveDraft = async (markResolved: boolean) => {
    if (!activeTicket || !draftText.trim()) return;
    setDraftBusy(true);
    setDetailError(null);
    try {
      const res = await api.approveDraft(activeTicket.id, {
        body: draftText.trim(),
        sender_name: 'Support Agent',
        mark_resolved: markResolved,
      });
      setActiveTicket(res.ticket);
      setDraftText('');
      void loadList();
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Failed to approve draft');
    } finally {
      setDraftBusy(false);
    }
  };

  const handleDeleteTicket = async () => {
    if (!activeTicket) return;
    setDeleting(true);
    try {
      await api.deleteTicket(activeTicket.id);
      setDeleteDialogOpen(false);
      setSelectedId(null);
      setActiveTicket(null);
      await loadList();
      onRefreshGlobal();
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Delete failed');
    } finally {
      setDeleting(false);
    }
  };

  const handleCreateTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateBusy(true);
    setCreateError(null);
    try {
      const res = await api.createTicket({
        channel: newTicket.channel,
        customer_name: newTicket.customer_name,
        customer_email: newTicket.customer_email || null,
        order_number: newTicket.order_number || null,
        priority: newTicket.priority,
        subject: newTicket.subject,
        body: newTicket.body,
      });
      setCreateOpen(false);
      setNewTicket({
        channel: 'email',
        customer_name: '',
        customer_email: '',
        order_number: '',
        priority: 'normal',
        subject: '',
        body: '',
      });
      await loadList();
      setSelectedId(res.ticket.id);
      onRefreshGlobal();
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : 'Failed to create ticket');
    } finally {
      setCreateBusy(false);
    }
  };

  const exportUrl = (() => {
    const qs = new URLSearchParams();
    if (channelFilter) qs.set('channel', channelFilter);
    if (statusFilter) qs.set('status', statusFilter);
    return `/api/exports/tickets.csv${qs.toString() ? `?${qs.toString()}` : ''}`;
  })();

  return (
    <div className="space-y-4">
      {/* Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-obsidian-text">
            Unified Omnichannel Inbox
          </h1>
          <p className="text-xs text-obsidian-muted mt-0.5">
            Email, Live Chat, WhatsApp, Instagram DM, and FB/IG/TikTok ad comments with Shopify order actions &amp; AI drafts.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <a href={exportUrl} className="btn-secondary text-xs inline-flex items-center gap-1.5">
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </a>
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="btn-primary text-xs inline-flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" />
            New Ticket
          </button>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="card p-3 space-y-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-3.5 h-3.5 text-obsidian-muted absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search subject, customer, email, order #..."
              className="input-field w-full pl-8 text-xs"
            />
          </div>

          <select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="input-field text-xs"
          >
            <option value="">All Statuses</option>
            <option value="open">Open</option>
            <option value="pending">Pending</option>
            <option value="resolved">Resolved</option>
          </select>

          <select
            aria-label="Filter by priority"
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="input-field text-xs"
          >
            <option value="">All Priorities</option>
            <option value="urgent">Urgent</option>
            <option value="high">High</option>
            <option value="normal">Normal</option>
            <option value="low">Low</option>
          </select>

          <select
            aria-label="Filter by assignee"
            value={assigneeFilter}
            onChange={(e) => setAssigneeFilter(e.target.value)}
            className="input-field text-xs"
          >
            <option value="">All Assignees</option>
            <option value="__unassigned__">Unassigned</option>
            {assignees.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
        </div>

        {/* Channel Filter Pills */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setChannelFilter('')}
            className={`px-2.5 py-1 rounded-md text-xs font-medium border transition-colors ${
              channelFilter === ''
                ? 'bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border-indigo-500/40'
                : 'bg-obsidian-elevated text-obsidian-muted border-obsidian-border hover:text-obsidian-text'
            }`}
          >
            All Channels
          </button>
          {CHANNELS.map((ch) => (
            <button
              key={ch}
              type="button"
              onClick={() => setChannelFilter(channelFilter === ch ? '' : ch)}
              className={`px-2.5 py-1 rounded-md text-xs font-medium border transition-colors ${
                channelFilter === ch
                  ? 'bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border-indigo-500/40'
                  : 'bg-obsidian-elevated text-obsidian-muted border-obsidian-border hover:text-obsidian-text'
              }`}
            >
              {CHANNEL_META[ch].label}
            </button>
          ))}
        </div>
      </div>

      {listError && (
        <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-400 flex items-center justify-between">
          <span>{listError}</span>
          <button type="button" onClick={() => void loadList()} className="btn-secondary py-1 px-2.5 text-xs">
            Retry
          </button>
        </div>
      )}

      {/* 3-Column Responsive Workspace */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        {/* Left: Ticket List */}
        <div
          className={`xl:col-span-3 card overflow-hidden ${
            activeTicket ? 'hidden xl:block' : 'block'
          }`}
        >
          <div className="px-3.5 py-2.5 border-b border-obsidian-border flex items-center justify-between">
            <span className="text-xs font-semibold text-obsidian-text">
              Conversations ({tickets.length})
            </span>
            <button
              type="button"
              onClick={() => void loadList()}
              aria-label="Refresh tickets"
              className="p-1 rounded text-obsidian-muted hover:text-obsidian-text"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${listLoading ? 'animate-spin' : ''}`} />
            </button>
          </div>

          {listLoading ? (
            <div className="p-3 space-y-2.5 animate-pulse">
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="h-20 rounded-lg bg-obsidian-elevated" />
              ))}
            </div>
          ) : tickets.length === 0 ? (
            <div className="p-6 text-center space-y-2">
              <MessageSquarePlus className="w-7 h-7 text-obsidian-muted mx-auto" />
              <div className="text-sm font-medium text-obsidian-text">No tickets match these filters</div>
              <p className="text-xs text-obsidian-muted">
                Clear your search filters or create a new ticket to test AI triage.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-obsidian-border max-h-[72vh] overflow-y-auto">
              {tickets.map((t) => {
                const selected = t.id === selectedId;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setSelectedId(t.id)}
                    className={`w-full text-left p-3.5 transition-colors space-y-1.5 ${
                      selected
                        ? 'bg-indigo-500/10 border-l-2 border-l-indigo-500'
                        : 'hover:bg-obsidian-elevated/60'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-obsidian-text truncate">
                        {t.customer_name}
                      </span>
                      <span className="text-[10px] text-obsidian-muted shrink-0">
                        {formatRelativeTime(t.updated_at)}
                      </span>
                    </div>
                    <div className="text-xs text-obsidian-text/90 font-medium line-clamp-1">
                      {t.subject}
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                      <ChannelBadge channel={t.channel} />
                      <StatusBadge status={t.status} />
                      <IntentBadge intent={t.intent} />
                      {t.priority === 'urgent' || t.priority === 'high' ? (
                        <PriorityBadge priority={t.priority} />
                      ) : null}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Center: Thread + AI Draft + Composer */}
        <div
          className={`xl:col-span-6 space-y-3 ${
            activeTicket ? 'block' : 'hidden xl:block'
          }`}
        >
          {detailLoading && !activeTicket ? (
            <div className="card p-6 space-y-4 animate-pulse">
              <div className="h-5 w-1/2 bg-obsidian-elevated rounded" />
              <div className="h-24 bg-obsidian-elevated rounded" />
              <div className="h-24 bg-obsidian-elevated rounded" />
            </div>
          ) : !activeTicket ? (
            <div className="card p-10 text-center space-y-2">
              <div className="text-sm font-medium text-obsidian-text">Select a conversation</div>
              <p className="text-xs text-obsidian-muted">
                Choose any ticket from the left queue to view messages, AI draft suggestions, and Shopify order actions.
              </p>
            </div>
          ) : (
            <>
              {/* Conversation Header */}
              <div className="card p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-start gap-2 min-w-0">
                    <button
                      type="button"
                      onClick={() => setActiveTicket(null)}
                      className="xl:hidden p-1.5 rounded-md border border-obsidian-border bg-obsidian-elevated text-obsidian-text shrink-0"
                      aria-label="Back to ticket list"
                    >
                      <ArrowLeft className="w-4 h-4" />
                    </button>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <ChannelBadge channel={activeTicket.channel} />
                        <IntentBadge intent={activeTicket.intent} />
                        <span className="text-[11px] text-obsidian-muted font-mono uppercase">
                          {activeTicket.language}
                        </span>
                        <SentimentBadge sentiment={activeTicket.sentiment} />
                        {activeTicket.ai_deflected && (
                          <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-medium bg-indigo-500/15 text-indigo-400 border border-indigo-500/30">
                            <Bot className="w-3 h-3" /> AI Deflected
                          </span>
                        )}
                      </div>
                      <h2 className="text-base font-semibold text-obsidian-text mt-1.5 break-words">
                        {activeTicket.subject}
                      </h2>
                      <div className="text-xs text-obsidian-muted mt-0.5">
                        {activeTicket.customer_name}
                        {activeTicket.customer_email ? ` · ${activeTicket.customer_email}` : ''}
                        {activeTicket.customer_handle ? ` · ${activeTicket.customer_handle}` : ''}
                        {activeTicket.order_number ? ` · Order ${activeTicket.order_number}` : ''}
                      </div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setDeleteDialogOpen(true)}
                    aria-label="Delete ticket"
                    className="p-1.5 rounded-md text-obsidian-muted hover:text-rose-400 hover:bg-rose-500/10 transition-colors shrink-0"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>

                {/* Controls Row */}
                <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-obsidian-border">
                  <select
                    aria-label="Ticket status"
                    value={activeTicket.status}
                    onChange={(e) => void handlePatchTicket({ status: e.target.value as TicketStatus })}
                    className="input-field py-1 px-2 text-xs"
                  >
                    <option value="open">Status: Open</option>
                    <option value="pending">Status: Pending</option>
                    <option value="resolved">Status: Resolved</option>
                  </select>

                  <select
                    aria-label="Ticket priority"
                    value={activeTicket.priority}
                    onChange={(e) => void handlePatchTicket({ priority: e.target.value as TicketPriority })}
                    className="input-field py-1 px-2 text-xs"
                  >
                    <option value="low">Priority: Low</option>
                    <option value="normal">Priority: Normal</option>
                    <option value="high">Priority: High</option>
                    <option value="urgent">Priority: Urgent</option>
                  </select>

                  <input
                    type="text"
                    aria-label="Assignee"
                    defaultValue={activeTicket.assignee ?? ''}
                    key={`${activeTicket.id}-assignee`}
                    onBlur={(e) => {
                      const val = e.target.value.trim();
                      if (val !== (activeTicket.assignee ?? '')) {
                        void handlePatchTicket({ assignee: val || null });
                      }
                    }}
                    placeholder="Assign agent..."
                    className="input-field py-1 px-2 text-xs w-36"
                  />
                </div>

                {/* Tags */}
                <div className="flex flex-wrap items-center gap-1.5">
                  <Tag className="w-3 h-3 text-obsidian-muted" />
                  {activeTicket.tags.map((tag) => (
                    <span
                      key={tag}
                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] bg-obsidian-elevated border border-obsidian-border text-obsidian-text"
                    >
                      {tag}
                      <button
                        type="button"
                        onClick={() => void handleRemoveTag(tag)}
                        className="text-obsidian-muted hover:text-obsidian-text"
                        aria-label={`Remove tag ${tag}`}
                      >
                        <X className="w-2.5 h-2.5" />
                      </button>
                    </span>
                  ))}
                  <div className="inline-flex items-center gap-1">
                    <input
                      type="text"
                      value={newTag}
                      onChange={(e) => setNewTag(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault();
                          void handleAddTag();
                        }
                      }}
                      placeholder="+ tag"
                      className="input-field py-0.5 px-2 text-[11px] w-20"
                    />
                  </div>
                </div>
              </div>

              {detailError && (
                <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-400">
                  {detailError}
                </div>
              )}

              {/* Message Thread */}
              <div className="card p-4 space-y-3 max-h-[380px] overflow-y-auto">
                {(activeTicket.messages ?? []).length === 0 ? (
                  <div className="text-xs text-obsidian-muted text-center py-6">
                    No messages in this thread yet.
                  </div>
                ) : (
                  (activeTicket.messages ?? []).map((m) => {
                    const isCustomer = m.sender_type === 'customer';
                    return (
                      <div
                        key={m.id}
                        className={`p-3 rounded-lg border space-y-1.5 ${
                          m.is_internal
                            ? 'bg-amber-500/10 border-amber-500/30'
                            : isCustomer
                              ? 'bg-obsidian-elevated border-obsidian-border'
                              : 'bg-indigo-500/10 border-indigo-500/30'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 text-[11px]">
                          <span className="font-semibold text-obsidian-text flex items-center gap-1.5">
                            {m.sender_name}
                            {m.is_internal && (
                              <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-600 dark:text-amber-300 text-[10px]">
                                Internal Note
                              </span>
                            )}
                            {m.ai_generated && (
                              <span className="px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-600 dark:text-indigo-300 text-[10px]">
                                AI Reply
                              </span>
                            )}
                          </span>
                          <span className="text-obsidian-muted">{formatRelativeTime(m.created_at)}</span>
                        </div>
                        <p className="text-xs text-obsidian-text whitespace-pre-wrap leading-relaxed">
                          {m.body}
                        </p>
                        {m.translated_body && (
                          <div className="pt-1.5 mt-1.5 border-t border-obsidian-border/60 text-[11px] text-obsidian-muted flex items-start gap-1.5">
                            <Globe className="w-3.5 h-3.5 text-indigo-400 shrink-0 mt-0.5" />
                            <span>{m.translated_body}</span>
                          </div>
                        )}
                      </div>
                    );
                  })
                )}
              </div>

              {/* AI Draft Suggestion Box */}
              <div className="card p-4 border-indigo-500/35 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-indigo-400" />
                    <span className="text-xs font-semibold text-obsidian-text">
                      AI Draft Reply Suggestion
                    </span>
                    <span className="text-[10px] font-mono text-obsidian-muted">
                      Confidence {Math.round((activeTicket.ai_confidence ?? 0) * 100)}%
                    </span>
                  </div>
                  <button
                    type="button"
                    disabled={draftBusy}
                    onClick={() => void handleRegenerateDraft()}
                    className="btn-secondary py-1 px-2.5 text-[11px] inline-flex items-center gap-1"
                  >
                    <RefreshCw className={`w-3 h-3 ${draftBusy ? 'animate-spin' : ''}`} />
                    Regenerate Draft
                  </button>
                </div>

                {draftText ? (
                  <>
                    <textarea
                      rows={4}
                      value={draftText}
                      onChange={(e) => setDraftText(e.target.value)}
                      className="input-field w-full text-xs leading-relaxed"
                    />
                    {activeTicket.ai_draft_translated && (
                      <div className="text-[11px] text-obsidian-muted bg-obsidian-elevated p-2 rounded border border-obsidian-border">
                        <span className="font-semibold text-obsidian-text">English preview: </span>
                        {activeTicket.ai_draft_translated}
                      </div>
                    )}
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        disabled={draftBusy}
                        onClick={() => void handleApproveDraft(false)}
                        className="btn-primary py-1.5 px-3 text-xs inline-flex items-center gap-1.5"
                      >
                        <Check className="w-3.5 h-3.5" />
                        Approve &amp; Send
                      </button>
                      <button
                        type="button"
                        disabled={draftBusy}
                        onClick={() => void handleApproveDraft(true)}
                        className="btn-secondary py-1.5 px-3 text-xs"
                      >
                        Approve &amp; Resolve
                      </button>
                    </div>
                  </>
                ) : (
                  <p className="text-xs text-obsidian-muted">
                    No active draft on this ticket. Click &ldquo;Regenerate Draft&rdquo; to generate a fresh order-aware AI response.
                  </p>
                )}
              </div>

              {/* Manual Reply / Macro Composer */}
              <form onSubmit={(e) => void handleSendReply(e)} className="card p-4 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setIsInternal(false)}
                      className={`px-2.5 py-1 rounded text-xs font-medium border ${
                        !isInternal
                          ? 'bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border-indigo-500/40'
                          : 'bg-obsidian-elevated text-obsidian-muted border-obsidian-border'
                      }`}
                    >
                      Public Reply
                    </button>
                    <button
                      type="button"
                      onClick={() => setIsInternal(true)}
                      className={`px-2.5 py-1 rounded text-xs font-medium border ${
                        isInternal
                          ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/40'
                          : 'bg-obsidian-elevated text-obsidian-muted border-obsidian-border'
                      }`}
                    >
                      Internal Note
                    </button>
                  </div>

                  <select
                    aria-label="Insert saved macro"
                    defaultValue=""
                    onChange={(e) => {
                      if (e.target.value) {
                        void handleApplyMacro(e.target.value);
                        e.target.value = '';
                      }
                    }}
                    className="input-field py-1 px-2 text-xs max-w-[220px]"
                  >
                    <option value="">Insert Macro…</option>
                    {macros.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.shortcut} — {m.name}
                      </option>
                    ))}
                  </select>
                </div>

                <textarea
                  rows={3}
                  value={replyBody}
                  onChange={(e) => setReplyBody(e.target.value)}
                  placeholder={isInternal ? 'Write an internal note for teammates…' : 'Write a reply to the customer…'}
                  className="input-field w-full text-xs leading-relaxed"
                />

                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={sendingReply || !replyBody.trim()}
                    className="btn-primary text-xs inline-flex items-center gap-1.5"
                  >
                    <Send className="w-3.5 h-3.5" />
                    {sendingReply ? 'Sending…' : isInternal ? 'Add Internal Note' : 'Send Reply'}
                  </button>
                </div>
              </form>
            </>
          )}
        </div>

        {/* Right: Shopify Order Sidebar */}
        <div className={`xl:col-span-3 ${activeTicket ? 'block' : 'hidden xl:block'}`}>
          {activeTicket ? (
            <ShopifyOrderSidebar
              ticketId={activeTicket.id}
              data={shopifyData}
              loading={detailLoading && !shopifyData}
              onActionComplete={() => void loadDetail(activeTicket.id)}
            />
          ) : (
            <div className="card p-4 text-xs text-obsidian-muted">
              Shopify order details appear here when a ticket is selected.
            </div>
          )}
        </div>
      </div>

      {/* Delete Ticket Confirm */}
      <ConfirmDialog
        open={deleteDialogOpen}
        title="Delete Conversation?"
        description="This permanently removes the ticket and all messages in this thread from DuckDB."
        confirmLabel="Delete Ticket"
        danger
        busy={deleting}
        onCancel={() => setDeleteDialogOpen(false)}
        onConfirm={() => void handleDeleteTicket()}
      />

      {/* Create Ticket Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true">
          <div className="fixed inset-0 bg-black/70" onClick={() => setCreateOpen(false)} />
          <form
            onSubmit={(e) => void handleCreateTicket(e)}
            className="relative z-10 w-full max-w-lg card p-5 space-y-3"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-obsidian-text">Create Inbound Ticket</h3>
              <button type="button" onClick={() => setCreateOpen(false)} className="text-obsidian-muted">
                <X className="w-4 h-4" />
              </button>
            </div>
            {createError && (
              <div className="text-xs p-2.5 rounded bg-rose-500/15 border border-rose-500/35 text-rose-400">
                {createError}
              </div>
            )}
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">Channel</label>
                <select
                  value={newTicket.channel}
                  onChange={(e) => setNewTicket({ ...newTicket, channel: e.target.value as ChannelType })}
                  className="input-field w-full text-xs"
                >
                  {CHANNELS.map((c) => (
                    <option key={c} value={c}>
                      {CHANNEL_META[c].label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">Priority</label>
                <select
                  value={newTicket.priority}
                  onChange={(e) => setNewTicket({ ...newTicket, priority: e.target.value as TicketPriority })}
                  className="input-field w-full text-xs"
                >
                  <option value="low">Low</option>
                  <option value="normal">Normal</option>
                  <option value="high">High</option>
                  <option value="urgent">Urgent</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">Customer Name *</label>
                <input
                  required
                  value={newTicket.customer_name}
                  onChange={(e) => setNewTicket({ ...newTicket, customer_name: e.target.value })}
                  placeholder="Maya Patel"
                  className="input-field w-full text-xs"
                />
              </div>
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">Customer Email</label>
                <input
                  type="email"
                  value={newTicket.customer_email}
                  onChange={(e) => setNewTicket({ ...newTicket, customer_email: e.target.value })}
                  placeholder="maya.patel@example.com"
                  className="input-field w-full text-xs"
                />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-2.5">
              <div className="col-span-2">
                <label className="block text-xs text-obsidian-muted mb-1">Subject *</label>
                <input
                  required
                  value={newTicket.subject}
                  onChange={(e) => setNewTicket({ ...newTicket, subject: e.target.value })}
                  placeholder="Where is my order #1042?"
                  className="input-field w-full text-xs"
                />
              </div>
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">Order #</label>
                <input
                  value={newTicket.order_number}
                  onChange={(e) => setNewTicket({ ...newTicket, order_number: e.target.value })}
                  placeholder="#1042"
                  className="input-field w-full text-xs font-mono"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs text-obsidian-muted mb-1">Customer Message *</label>
              <textarea
                required
                rows={4}
                value={newTicket.body}
                onChange={(e) => setNewTicket({ ...newTicket, body: e.target.value })}
                placeholder="Paste customer message (auto-triaged for intent, language, sentiment & AI draft)…"
                className="input-field w-full text-xs"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2 border-t border-obsidian-border">
              <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary text-xs">
                Cancel
              </button>
              <button type="submit" disabled={createBusy} className="btn-primary text-xs">
                {createBusy ? 'Creating…' : 'Create & Run AI Triage'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
