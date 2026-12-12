export type ChannelType =
  | 'email'
  | 'live_chat'
  | 'whatsapp'
  | 'instagram_dm'
  | 'fb_ad_comment'
  | 'ig_ad_comment'
  | 'tiktok_ad_comment';

export type TicketStatus = 'open' | 'pending' | 'resolved';
export type TicketPriority = 'low' | 'normal' | 'high' | 'urgent';
export type IntentType =
  | 'wismo'
  | 'return'
  | 'exchange'
  | 'refund'
  | 'product_question'
  | 'complaint'
  | 'spam'
  | 'general';
export type SentimentType = 'positive' | 'neutral' | 'negative' | 'urgent';

export interface IntegrationStatus {
  id: string;
  name: string;
  mode: 'live' | 'demo';
  configured: boolean;
  detail: string;
}

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  port: number;
  brand_name: string;
  is_demo_data: boolean;
  has_live_keys: boolean;
  ticket_count: number;
  integrations: IntegrationStatus[];
}

export interface Message {
  id: string;
  ticket_id: string;
  sender_type: 'customer' | 'agent' | 'ai';
  sender_name: string;
  body: string;
  translated_body?: string | null;
  language: string;
  is_internal: boolean;
  ai_generated: boolean;
  created_at: string;
}

export interface Ticket {
  id: string;
  external_id?: string | null;
  channel: ChannelType;
  subject: string;
  status: TicketStatus;
  priority: TicketPriority;
  assignee?: string | null;
  customer_name: string;
  customer_email?: string | null;
  customer_handle?: string | null;
  order_number?: string | null;
  tags: string[];
  intent: IntentType;
  sentiment: SentimentType;
  language: string;
  ai_draft?: string | null;
  ai_draft_translated?: string | null;
  ai_confidence: number;
  ai_deflected: boolean;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
  first_response_at?: string | null;
  resolved_at?: string | null;
  messages?: Message[];
  message_count?: number;
  last_message_preview?: string;
  last_sender_type?: string;
}

export interface ShopifyAddress {
  name?: string;
  address1?: string;
  city?: string;
  province?: string;
  zip?: string;
  country?: string;
}

export interface ShopifyLineItem {
  title: string;
  quantity: number;
  price: number;
}

export interface ShopifyOrder {
  id: string;
  order_number: string;
  customer_email: string;
  customer_name: string;
  financial_status: string;
  fulfillment_status: string;
  total_price: number;
  currency: string;
  carrier?: string | null;
  tracking_number?: string | null;
  tracking_url?: string | null;
  shipping_address: ShopifyAddress;
  line_items: ShopifyLineItem[];
  created_at: string;
  updated_at: string;
  is_demo: boolean;
}

export interface OrderActionLog {
  id: string;
  ticket_id?: string | null;
  order_id: string;
  order_number: string;
  action_type: 'refund' | 'cancel' | 'edit_address';
  mode: 'demo' | 'live';
  actor: string;
  payload: Record<string, unknown>;
  result_status: string;
  result_message: string;
  created_at: string;
}

export interface ShopifySidebarData {
  mode: 'demo' | 'live';
  is_demo: boolean;
  warning?: string | null;
  customer: {
    name: string;
    email?: string | null;
    handle?: string | null;
    orders_count: number;
    lifetime_value: number;
    currency: string;
  };
  orders: ShopifyOrder[];
  action_logs: OrderActionLog[];
}

export interface Macro {
  id: string;
  name: string;
  shortcut: string;
  intent: IntentType;
  body: string;
  variables: string[];
  created_at: string;
  updated_at: string;
}

export interface AIConfig {
  id: string;
  brand_voice: string;
  tone: 'friendly_concise' | 'luxury_concierge' | 'direct_operational' | 'playful_dtc';
  return_window_days: number;
  signature: string;
  policy_notes: string;
  auto_send_intents: IntentType[];
  auto_translate_enabled: boolean;
  updated_at: string;
}

export interface AdComment {
  id: string;
  external_comment_id?: string | null;
  platform: 'facebook' | 'instagram' | 'tiktok';
  ad_name: string;
  campaign_name: string;
  post_id: string;
  author_name: string;
  author_handle: string;
  body: string;
  intent: IntentType;
  sentiment: SentimentType;
  status: 'pending' | 'approved' | 'hidden' | 'replied';
  matched_rule?: string | null;
  reply_text?: string | null;
  ticket_id?: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface ModerationRule {
  id: string;
  name: string;
  rule_type: 'keyword' | 'regex' | 'link_domain';
  pattern: string;
  action: 'auto_hide' | 'auto_reply' | 'flag';
  reply_template?: string | null;
  enabled: boolean;
  hits_count: number;
  created_at: string;
  updated_at: string;
}

export interface ModerationAuditLog {
  id: string;
  comment_id: string;
  action: string;
  actor: string;
  mode: string;
  rule_name?: string | null;
  detail: string;
  created_at: string;
}

export interface AnalyticsReport {
  window_days: number | null;
  kpis: {
    total_tickets: number;
    open_tickets: number;
    pending_tickets: number;
    resolved_tickets: number;
    avg_first_response_min: number;
    median_first_response_min: number;
    avg_resolution_min: number;
    sla_frt_target_min: number;
    sla_resolution_target_min: number;
    sla_breach_rate_pct: number;
    sla_breaches: number;
    ai_deflection_rate_pct: number;
    ai_deflected_count: number;
    ad_comments_total: number;
    ad_comments_hidden: number;
    ad_comments_replied: number;
    ad_comments_pending: number;
  };
  volume_by_channel: Array<{ channel: string; count: number }>;
  volume_by_intent: Array<{ intent: string; count: number }>;
  sla_by_priority: Array<{
    priority: string;
    avg_first_response_min: number;
    target_min: number;
    count: number;
  }>;
  daily_series: Array<{
    date: string;
    tickets: number;
    resolved: number;
    ai_deflected: number;
    sla_breaches: number;
  }>;
}

export interface MaskedSetting {
  key: string;
  group: string;
  label: string;
  secret: boolean;
  placeholder: string;
  help: string;
  configured: boolean;
  masked_value: string;
}
