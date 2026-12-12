import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  Clock,
  Download,
  Inbox,
  ShieldCheck,
  Timer,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api';
import { CHANNEL_META, INTENT_LABELS } from '../components/StatusBadges';
import type { AnalyticsReport, ChannelType, IntentType } from '../types';

export function AnalyticsPage() {
  const [days, setDays] = useState<number>(30);
  const [data, setData] = useState<AnalyticsReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const report = await api.getAnalytics(days);
      setData(report);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load analytics');
    } finally {
      setLoading(false);
    }
  }, [days]);

  useEffect(() => {
    void load();
  }, [load]);

  const tooltipStyle = {
    backgroundColor: 'var(--tooltip-bg)',
    border: '1px solid var(--tooltip-border)',
    borderRadius: '0.5rem',
    fontSize: '12px',
    color: 'var(--text-primary)',
  };

  const channelChartData = (data?.volume_by_channel ?? []).map((row) => ({
    name: CHANNEL_META[row.channel as ChannelType]?.short ?? row.channel,
    count: row.count,
  }));

  const intentChartData = (data?.volume_by_intent ?? []).map((row) => ({
    name: INTENT_LABELS[row.intent as IntentType] ?? row.intent,
    count: row.count,
  }));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-obsidian-text">
            SLA &amp; AI Deflection Analytics
          </h1>
          <p className="text-xs text-obsidian-muted mt-0.5">
            First-response speed, resolution time, SLA breach rate, AI deflection share, and channel/intent mix.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Analytics date window"
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="input-field text-xs"
          >
            <option value={7}>Last 7 days</option>
            <option value={14}>Last 14 days</option>
            <option value={30}>Last 30 days</option>
            <option value={0}>All time</option>
          </select>
          <a
            href={`/api/exports/analytics.csv?days=${days}`}
            className="btn-secondary text-xs inline-flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" />
            Analytics CSV
          </a>
          <a href="/api/exports/tickets.csv" className="btn-secondary text-xs inline-flex items-center gap-1.5">
            <Download className="w-3.5 h-3.5" />
            Tickets CSV
          </a>
        </div>
      </div>

      {error && (
        <div className="card p-4 border-rose-500/40 bg-rose-500/10 text-xs text-rose-400 flex items-center justify-between">
          <span>{error}</span>
          <button type="button" onClick={() => void load()} className="btn-secondary text-xs py-1 px-2.5">
            Retry
          </button>
        </div>
      )}

      {loading || !data ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4 animate-pulse">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="card h-28 bg-obsidian-elevated" />
          ))}
        </div>
      ) : (
        <>
          {/* KPI Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
            <div className="card p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-obsidian-muted">
                <span>Avg First-Response Time</span>
                <Clock className="w-4 h-4 text-indigo-400" />
              </div>
              <div className="text-2xl font-semibold font-mono text-obsidian-text">
                {data.kpis.avg_first_response_min}m
              </div>
              <div className="text-[11px] text-obsidian-muted">
                Median {data.kpis.median_first_response_min}m · SLA target {data.kpis.sla_frt_target_min}m
              </div>
            </div>

            <div className="card p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-obsidian-muted">
                <span>Avg Resolution Time</span>
                <Timer className="w-4 h-4 text-sky-400" />
              </div>
              <div className="text-2xl font-semibold font-mono text-obsidian-text">
                {data.kpis.avg_resolution_min}m
              </div>
              <div className="text-[11px] text-obsidian-muted">
                Resolution SLA target {data.kpis.sla_resolution_target_min}m
              </div>
            </div>

            <div className="card p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-obsidian-muted">
                <span>AI Deflection Rate</span>
                <Bot className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="text-2xl font-semibold font-mono text-obsidian-text">
                {data.kpis.ai_deflection_rate_pct}%
              </div>
              <div className="text-[11px] text-obsidian-muted">
                {data.kpis.ai_deflected_count} of {data.kpis.total_tickets} tickets assisted / deflected by AI
              </div>
            </div>

            <div className="card p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-obsidian-muted">
                <span>SLA Breach Rate</span>
                <AlertTriangle className="w-4 h-4 text-amber-400" />
              </div>
              <div className="text-2xl font-semibold font-mono text-obsidian-text">
                {data.kpis.sla_breach_rate_pct}%
              </div>
              <div className="text-[11px] text-obsidian-muted">
                {data.kpis.sla_breaches} ticket{data.kpis.sla_breaches === 1 ? '' : 's'} outside target SLA
              </div>
            </div>

            <div className="card p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-obsidian-muted">
                <span>Queue Breakdown</span>
                <Inbox className="w-4 h-4 text-indigo-400" />
              </div>
              <div className="text-2xl font-semibold font-mono text-obsidian-text">
                {data.kpis.total_tickets}
              </div>
              <div className="text-[11px] text-obsidian-muted">
                {data.kpis.open_tickets} open · {data.kpis.pending_tickets} pending · {data.kpis.resolved_tickets} resolved
              </div>
            </div>

            <div className="card p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-obsidian-muted">
                <span>Ad Comments Moderated</span>
                <ShieldCheck className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="text-2xl font-semibold font-mono text-obsidian-text">
                {data.kpis.ad_comments_hidden + data.kpis.ad_comments_replied}
              </div>
              <div className="text-[11px] text-obsidian-muted">
                {data.kpis.ad_comments_hidden} hidden · {data.kpis.ad_comments_replied} replied · {data.kpis.ad_comments_pending} pending
              </div>
            </div>
          </div>

          {/* Charts Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* Volume by Channel */}
            <div className="card p-4 space-y-3">
              <h2 className="text-sm font-semibold text-obsidian-text">Ticket Volume by Channel</h2>
              {channelChartData.length === 0 ? (
                <div className="h-56 flex items-center justify-center text-xs text-obsidian-muted">
                  No tickets recorded in this window.
                </div>
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={channelChartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                      <XAxis dataKey="name" tick={{ fill: 'var(--chart-axis)', fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fill: 'var(--chart-axis)', fontSize: 11 }} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Bar dataKey="count" name="Tickets" fill="#6366f1" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            {/* Volume by Intent */}
            <div className="card p-4 space-y-3">
              <h2 className="text-sm font-semibold text-obsidian-text">Ticket Volume by AI Intent</h2>
              {intentChartData.length === 0 ? (
                <div className="h-56 flex items-center justify-center text-xs text-obsidian-muted">
                  No intent classifications recorded in this window.
                </div>
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={intentChartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                      <XAxis dataKey="name" tick={{ fill: 'var(--chart-axis)', fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fill: 'var(--chart-axis)', fontSize: 11 }} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Bar dataKey="count" name="Tickets" fill="#818cf8" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            {/* Daily Ticket Volume & AI Deflection */}
            <div className="card p-4 space-y-3">
              <h2 className="text-sm font-semibold text-obsidian-text">Daily Volume &amp; AI Deflection</h2>
              {data.daily_series.length === 0 ? (
                <div className="h-56 flex items-center justify-center text-xs text-obsidian-muted">
                  No daily time series available yet.
                </div>
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={data.daily_series} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                      <XAxis dataKey="date" tick={{ fill: 'var(--chart-axis)', fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fill: 'var(--chart-axis)', fontSize: 11 }} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Area
                        type="monotone"
                        dataKey="tickets"
                        name="Total Tickets"
                        stroke="#6366f1"
                        fill="#6366f1"
                        fillOpacity={0.2}
                      />
                      <Area
                        type="monotone"
                        dataKey="ai_deflected"
                        name="AI Deflected"
                        stroke="#10b981"
                        fill="#10b981"
                        fillOpacity={0.2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            {/* SLA by Priority */}
            <div className="card p-4 space-y-3">
              <h2 className="text-sm font-semibold text-obsidian-text">First-Response Time vs SLA Target (min)</h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.sla_by_priority} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                    <XAxis dataKey="priority" tick={{ fill: 'var(--chart-axis)', fontSize: 11 }} />
                    <YAxis tick={{ fill: 'var(--chart-axis)', fontSize: 11 }} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Bar dataKey="avg_first_response_min" name="Avg FRT (min)" fill="#6366f1" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="target_min" name="SLA Target (min)" fill="#3f3f46" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
