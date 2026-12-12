import type { ChannelType, IntentType, SentimentType, TicketPriority, TicketStatus } from '../types';

export const CHANNEL_META: Record<ChannelType, { label: string; short: string; color: string }> = {
  email: {
    label: 'Email',
    short: 'Email',
    color: 'bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-500/30',
  },
  live_chat: {
    label: 'Live Chat',
    short: 'Chat',
    color: 'bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border-indigo-500/30',
  },
  whatsapp: {
    label: 'WhatsApp',
    short: 'WhatsApp',
    color: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
  },
  instagram_dm: {
    label: 'Instagram DM',
    short: 'IG DM',
    color: 'bg-pink-500/15 text-pink-700 dark:text-pink-300 border-pink-500/30',
  },
  fb_ad_comment: {
    label: 'FB Ad Comment',
    short: 'FB Ad',
    color: 'bg-blue-500/15 text-blue-700 dark:text-blue-300 border-blue-500/30',
  },
  ig_ad_comment: {
    label: 'IG Ad Comment',
    short: 'IG Ad',
    color: 'bg-fuchsia-500/15 text-fuchsia-700 dark:text-fuchsia-300 border-fuchsia-500/30',
  },
  tiktok_ad_comment: {
    label: 'TikTok Ad Comment',
    short: 'TikTok Ad',
    color: 'bg-violet-500/15 text-violet-700 dark:text-violet-300 border-violet-500/30',
  },
};

export const INTENT_LABELS: Record<IntentType, string> = {
  wismo: 'WISMO',
  return: 'Return',
  exchange: 'Exchange',
  refund: 'Refund',
  product_question: 'Product Q&A',
  complaint: 'Complaint',
  spam: 'Spam',
  general: 'General',
};

export function ChannelBadge({ channel }: { channel: ChannelType }) {
  const meta = CHANNEL_META[channel] ?? {
    label: channel,
    short: channel,
    color: 'bg-zinc-500/15 text-zinc-400 border-zinc-500/30',
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border ${meta.color}`}>
      {meta.short}
    </span>
  );
}

export function StatusBadge({ status }: { status: TicketStatus | string }) {
  const styles: Record<string, string> = {
    open: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
    pending: 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30',
    resolved: 'bg-zinc-500/15 text-zinc-600 dark:text-zinc-300 border-zinc-500/30',
    approved: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
    hidden: 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30',
    replied: 'bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border-indigo-500/30',
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border capitalize ${
        styles[status] ?? 'bg-zinc-500/15 text-zinc-400 border-zinc-500/30'
      }`}
    >
      {status}
    </span>
  );
}

export function PriorityBadge({ priority }: { priority: TicketPriority }) {
  const styles: Record<TicketPriority, string> = {
    low: 'text-obsidian-muted border-obsidian-border bg-obsidian-elevated',
    normal: 'text-sky-700 dark:text-sky-300 border-sky-500/30 bg-sky-500/10',
    high: 'text-amber-700 dark:text-amber-300 border-amber-500/30 bg-amber-500/15',
    urgent: 'text-rose-700 dark:text-rose-300 border-rose-500/40 bg-rose-500/15',
  };
  return (
    <span className={`inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wide border ${styles[priority]}`}>
      {priority}
    </span>
  );
}

export function IntentBadge({ intent }: { intent: IntentType }) {
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-mono bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 border border-indigo-500/25">
      {INTENT_LABELS[intent] ?? intent}
    </span>
  );
}

export function SentimentBadge({ sentiment }: { sentiment: SentimentType }) {
  const styles: Record<SentimentType, string> = {
    positive: 'text-emerald-700 dark:text-emerald-300',
    neutral: 'text-obsidian-muted',
    negative: 'text-amber-700 dark:text-amber-300',
    urgent: 'text-rose-700 dark:text-rose-300 font-semibold',
  };
  return <span className={`text-[11px] capitalize ${styles[sentiment]}`}>{sentiment}</span>;
}

export function formatRelativeTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  const diffMin = Math.round((Date.now() - dt.getTime()) / 60000);
  if (diffMin < 1) return 'just now';
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.round(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDay = Math.round(diffHr / 24);
  return `${diffDay}d ago`;
}
