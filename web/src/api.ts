import type {
  AdComment,
  AIConfig,
  AnalyticsReport,
  HealthResponse,
  IntegrationStatus,
  Macro,
  MaskedSetting,
  ModerationAuditLog,
  ModerationRule,
  ShopifySidebarData,
  Ticket,
} from './types';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (typeof err.detail === 'string') {
        msg = err.detail;
      } else if (Array.isArray(err.detail) && err.detail[0]?.msg) {
        msg = err.detail.map((d: { msg?: string }) => d.msg).join('; ');
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<HealthResponse>('/api/health'),

  listTickets: (params: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<{
      tickets: Ticket[];
      total: number;
      facets: {
        channels: Record<string, number>;
        statuses: Record<string, number>;
        assignees: string[];
      };
    }>(`/api/tickets${suffix}`);
  },

  getTicket: (id: string) =>
    request<{ ticket: Ticket; shopify: ShopifySidebarData }>(`/api/tickets/${encodeURIComponent(id)}`),

  createTicket: (payload: Record<string, unknown>) =>
    request<{ ticket: Ticket }>('/api/tickets', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateTicket: (id: string, payload: Record<string, unknown>) =>
    request<{ ticket: Ticket }>(`/api/tickets/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteTicket: (id: string) =>
    request<{ status: string }>(`/api/tickets/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  postMessage: (ticketId: string, payload: Record<string, unknown>) =>
    request<{ ticket: Ticket }>(`/api/tickets/${encodeURIComponent(ticketId)}/messages`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  regenerateDraft: (ticketId: string) =>
    request<{ ticket: Ticket }>(`/api/tickets/${encodeURIComponent(ticketId)}/ai-draft`, {
      method: 'POST',
    }),

  approveDraft: (ticketId: string, payload: { body?: string; sender_name?: string; mark_resolved?: boolean }) =>
    request<{ ticket: Ticket }>(`/api/tickets/${encodeURIComponent(ticketId)}/approve-draft`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  shopifyOrderAction: (orderId: string, payload: Record<string, unknown>) =>
    request<{ mode: string; message: string }>(`/api/shopify/orders/${encodeURIComponent(orderId)}/action`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getAIConfig: () => request<{ config: AIConfig }>('/api/ai/config'),

  updateAIConfig: (payload: Partial<AIConfig>) =>
    request<{ config: AIConfig }>('/api/ai/config', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  translateText: (text: string, target_language = 'en') =>
    request<{ source_language: string; target_language: string; translated_text: string; mode: string }>(
      '/api/ai/translate',
      {
        method: 'POST',
        body: JSON.stringify({ text, target_language }),
      }
    ),

  listMacros: () => request<{ macros: Macro[] }>('/api/macros'),

  createMacro: (payload: Record<string, unknown>) =>
    request<{ macro: Macro }>('/api/macros', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateMacro: (id: string, payload: Record<string, unknown>) =>
    request<{ macro: Macro }>(`/api/macros/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteMacro: (id: string) =>
    request<{ status: string }>(`/api/macros/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  renderMacro: (id: string, ticketId?: string) =>
    request<{ rendered: string }>(`/api/macros/${encodeURIComponent(id)}/render`, {
      method: 'POST',
      body: JSON.stringify({ ticket_id: ticketId ?? null }),
    }),

  listModerationComments: (params: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<{ comments: AdComment[]; total: number }>(`/api/moderation/comments${suffix}`);
  },

  ingestModerationComment: (payload: Record<string, unknown>) =>
    request<{ comment: AdComment }>('/api/moderation/comments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  moderateComment: (id: string, payload: { action: string; actor?: string; reply_text?: string }) =>
    request<{ comment: AdComment }>(`/api/moderation/comments/${encodeURIComponent(id)}/action`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  runModerationRules: () => request<{ evaluated: number }>('/api/moderation/run-rules', { method: 'POST' }),

  listModerationRules: () => request<{ rules: ModerationRule[] }>('/api/moderation/rules'),

  createModerationRule: (payload: Record<string, unknown>) =>
    request<{ rule: ModerationRule }>('/api/moderation/rules', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateModerationRule: (id: string, payload: Record<string, unknown>) =>
    request<{ rule: ModerationRule }>(`/api/moderation/rules/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteModerationRule: (id: string) =>
    request<{ status: string }>(`/api/moderation/rules/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  listModerationAuditLogs: () => request<{ logs: ModerationAuditLog[] }>('/api/moderation/audit-logs'),

  getAnalytics: (days: number) => request<AnalyticsReport>(`/api/analytics?days=${days}`),

  getSettings: () =>
    request<{
      settings: MaskedSetting[];
      integrations: IntegrationStatus[];
      is_demo_data: boolean;
    }>('/api/settings'),

  updateSettings: (values: Record<string, string>) =>
    request<{
      status: string;
      updated_keys: string[];
      count: number;
      settings: MaskedSetting[];
      integrations: IntegrationStatus[];
      is_demo_data: boolean;
    }>('/api/settings', {
      method: 'POST',
      body: JSON.stringify({ values }),
    }),

  resetDemo: () => request<{ status: string }>('/api/demo/reset', { method: 'POST' }),

  sendLiveChatTest: (payload: { customer_name: string; customer_email?: string; body: string }) =>
    request<{ ticket: Ticket }>('/api/webhooks/live-chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};
