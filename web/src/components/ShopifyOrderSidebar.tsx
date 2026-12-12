import { useState } from 'react';
import {
  Ban,
  ExternalLink,
  MapPin,
  Package,
  RotateCcw,
  ShoppingBag,
  Truck,
} from 'lucide-react';
import { api } from '../api';
import type { ShopifyOrder, ShopifySidebarData } from '../types';
import { ConfirmDialog } from './ConfirmDialog';
import { formatRelativeTime } from './StatusBadges';

interface ShopifyOrderSidebarProps {
  ticketId: string;
  data: ShopifySidebarData | null;
  loading: boolean;
  onActionComplete: () => void;
}

type PendingAction =
  | { type: 'refund'; order: ShopifyOrder }
  | { type: 'cancel'; order: ShopifyOrder }
  | { type: 'edit_address'; order: ShopifyOrder }
  | null;

export function ShopifyOrderSidebar({
  ticketId,
  data,
  loading,
  onActionComplete,
}: ShopifyOrderSidebarProps) {
  const [pendingAction, setPendingAction] = useState<PendingAction>(null);
  const [amount, setAmount] = useState('');
  const [reason, setReason] = useState('');
  const [restock, setRestock] = useState(true);
  const [addr1, setAddr1] = useState('');
  const [city, setCity] = useState('');
  const [province, setProvince] = useState('');
  const [zip, setZip] = useState('');
  const [country, setCountry] = useState('');
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);

  const openAction = (type: 'refund' | 'cancel' | 'edit_address', order: ShopifyOrder) => {
    setActionError(null);
    setActionNotice(null);
    setReason(type === 'cancel' ? 'CUSTOMER' : 'Customer support request');
    setAmount(order.total_price.toFixed(2));
    setRestock(true);
    setAddr1(order.shipping_address?.address1 ?? '');
    setCity(order.shipping_address?.city ?? '');
    setProvince(order.shipping_address?.province ?? '');
    setZip(order.shipping_address?.zip ?? '');
    setCountry(order.shipping_address?.country ?? 'US');
    setPendingAction({ type, order });
  };

  const executeAction = async () => {
    if (!pendingAction) return;
    setBusy(true);
    setActionError(null);
    try {
      const payload: Record<string, unknown> = {
        action_type: pendingAction.type,
        ticket_id: ticketId,
        actor: 'Support Agent',
        confirmed: true,
        order_number: pendingAction.order.order_number,
      };
      if (pendingAction.type === 'refund') {
        const parsed = parseFloat(amount);
        if (!Number.isFinite(parsed) || parsed <= 0) {
          throw new Error('Enter a valid positive refund amount.');
        }
        payload.amount = parsed;
        payload.reason = reason;
      } else if (pendingAction.type === 'cancel') {
        payload.reason = reason;
        payload.restock = restock;
      } else {
        payload.address1 = addr1;
        payload.city = city;
        payload.province = province;
        payload.zip = zip;
        payload.country = country;
      }
      const res = await api.shopifyOrderAction(pendingAction.order.id, payload);
      setActionNotice(res.message);
      setPendingAction(null);
      onActionComplete();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Shopify action failed.');
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="card p-4 space-y-3 animate-pulse">
        <div className="h-4 w-32 bg-obsidian-elevated rounded" />
        <div className="h-20 bg-obsidian-elevated rounded" />
        <div className="h-24 bg-obsidian-elevated rounded" />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="card p-4 text-xs text-obsidian-muted">
        Select a ticket to inspect Shopify customer orders and actions.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Customer Header */}
      <div className="card p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShoppingBag className="w-4 h-4 text-indigo-500" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-obsidian-text">
              Shopify Sidebar
            </h3>
          </div>
          {data.is_demo ? (
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-500/15 text-amber-700 dark:text-amber-400 border border-amber-500/30">
              DEMO ORDERS
            </span>
          ) : (
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border border-emerald-500/30">
              LIVE SHOPIFY
            </span>
          )}
        </div>

        {data.warning && (
          <div className="text-[11px] p-2 rounded bg-amber-500/10 border border-amber-500/30 text-amber-700 dark:text-amber-300">
            {data.warning}
          </div>
        )}

        {actionNotice && (
          <div className="text-[11px] p-2 rounded bg-emerald-500/10 border border-emerald-500/30 text-emerald-700 dark:text-emerald-300">
            {actionNotice}
          </div>
        )}

        <div className="space-y-1">
          <div className="text-sm font-semibold text-obsidian-text">{data.customer.name}</div>
          <div className="text-xs text-obsidian-muted truncate">
            {data.customer.email || data.customer.handle || 'No email on ticket'}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2 pt-1">
          <div className="p-2.5 rounded-lg bg-obsidian-elevated border border-obsidian-border">
            <div className="text-[10px] uppercase tracking-wider text-obsidian-muted">Orders</div>
            <div className="text-base font-semibold font-mono text-obsidian-text mt-0.5">
              {data.customer.orders_count}
            </div>
          </div>
          <div className="p-2.5 rounded-lg bg-obsidian-elevated border border-obsidian-border">
            <div className="text-[10px] uppercase tracking-wider text-obsidian-muted">LTV</div>
            <div className="text-base font-semibold font-mono text-obsidian-text mt-0.5">
              ${data.customer.lifetime_value.toFixed(2)}
            </div>
          </div>
        </div>
      </div>

      {/* Orders List */}
      <div className="card p-4 space-y-3">
        <h4 className="text-xs font-semibold uppercase tracking-wider text-obsidian-muted">
          Customer Orders
        </h4>

        {data.orders.length === 0 ? (
          <div className="text-xs text-obsidian-muted py-4 text-center border border-dashed border-obsidian-border rounded-lg">
            No matching Shopify orders found for this customer. Link an order number on the ticket or connect Shopify in Settings.
          </div>
        ) : (
          <div className="space-y-3">
            {data.orders.map((ord) => (
              <div
                key={ord.id}
                className="p-3 rounded-lg bg-obsidian-elevated border border-obsidian-border space-y-2.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <Package className="w-3.5 h-3.5 text-indigo-400" />
                    <span className="text-xs font-mono font-semibold text-obsidian-text">
                      {ord.order_number}
                    </span>
                    {ord.is_demo && (
                      <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-600 dark:text-amber-400 font-semibold">
                        DEMO
                      </span>
                    )}
                  </div>
                  <span className="text-xs font-mono font-semibold text-obsidian-text">
                    ${ord.total_price.toFixed(2)} {ord.currency}
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5 text-[10px]">
                  <span className="px-1.5 py-0.5 rounded bg-obsidian-surface border border-obsidian-border capitalize text-obsidian-text">
                    Payment: {ord.financial_status.replace('_', ' ')}
                  </span>
                  <span className="px-1.5 py-0.5 rounded bg-obsidian-surface border border-obsidian-border capitalize text-obsidian-text">
                    Fulfillment: {ord.fulfillment_status.replace('_', ' ')}
                  </span>
                </div>

                {ord.tracking_number && (
                  <div className="flex items-center justify-between gap-2 text-[11px] p-2 rounded bg-obsidian-surface border border-obsidian-border">
                    <span className="flex items-center gap-1.5 min-w-0">
                      <Truck className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                      <span className="font-mono truncate">
                        {ord.carrier ? `${ord.carrier} · ` : ''}
                        {ord.tracking_number}
                      </span>
                    </span>
                    {ord.tracking_url && (
                      <a
                        href={ord.tracking_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-indigo-500 hover:underline shrink-0"
                        aria-label="Open tracking link"
                      >
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                )}

                {ord.line_items.length > 0 && (
                  <ul className="space-y-1 text-[11px] text-obsidian-muted">
                    {ord.line_items.map((item, idx) => (
                      <li key={idx} className="flex justify-between gap-2">
                        <span className="truncate">
                          {item.quantity}x {item.title}
                        </span>
                        <span className="font-mono shrink-0">${item.price.toFixed(2)}</span>
                      </li>
                    ))}
                  </ul>
                )}

                {ord.shipping_address?.address1 && (
                  <div className="text-[11px] text-obsidian-muted flex items-start gap-1.5">
                    <MapPin className="w-3 h-3 mt-0.5 shrink-0 text-obsidian-muted" />
                    <span>
                      {ord.shipping_address.address1}, {ord.shipping_address.city}{' '}
                      {ord.shipping_address.province} {ord.shipping_address.zip}{' '}
                      {ord.shipping_address.country}
                    </span>
                  </div>
                )}

                <div className="grid grid-cols-3 gap-1.5 pt-1">
                  <button
                    type="button"
                    onClick={() => openAction('refund', ord)}
                    className="btn-secondary py-1.5 px-2 text-[11px] flex items-center justify-center gap-1"
                  >
                    <RotateCcw className="w-3 h-3" />
                    Refund
                  </button>
                  <button
                    type="button"
                    onClick={() => openAction('edit_address', ord)}
                    className="btn-secondary py-1.5 px-2 text-[11px] flex items-center justify-center gap-1"
                  >
                    <MapPin className="w-3 h-3" />
                    Address
                  </button>
                  <button
                    type="button"
                    onClick={() => openAction('cancel', ord)}
                    className="btn-danger py-1.5 px-2 text-[11px] flex items-center justify-center gap-1"
                  >
                    <Ban className="w-3 h-3" />
                    Cancel
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Logged Order Actions */}
      <div className="card p-4 space-y-2.5">
        <h4 className="text-xs font-semibold uppercase tracking-wider text-obsidian-muted">
          Order Action Audit Log
        </h4>
        {data.action_logs.length === 0 ? (
          <div className="text-[11px] text-obsidian-muted">
            No order actions logged on this ticket yet.
          </div>
        ) : (
          <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
            {data.action_logs.map((log) => (
              <div
                key={log.id}
                className="text-[11px] p-2 rounded bg-obsidian-elevated border border-obsidian-border space-y-0.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold uppercase text-[10px] text-indigo-400">
                    {log.action_type} · {log.order_number}
                  </span>
                  <span className="text-[10px] text-obsidian-muted">
                    {formatRelativeTime(log.created_at)}
                  </span>
                </div>
                <p className="text-obsidian-text leading-snug">{log.result_message}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Confirmation Dialog for Shopify Order Actions */}
      <ConfirmDialog
        open={Boolean(pendingAction)}
        title={
          pendingAction?.type === 'refund'
            ? `Confirm Refund — ${pendingAction.order.order_number}`
            : pendingAction?.type === 'cancel'
              ? `Confirm Cancel Order — ${pendingAction.order.order_number}`
              : `Confirm Shipping Address Edit — ${pendingAction?.order.order_number ?? ''}`
        }
        description={
          data.is_demo
            ? 'Running in DEMO mode: this action updates the local demo order and writes a permanent audit log entry.'
            : 'LIVE SHOPIFY MODE: this mutation executes directly against your Shopify Admin GraphQL API and is logged.'
        }
        confirmLabel={
          pendingAction?.type === 'refund'
            ? 'Issue Refund'
            : pendingAction?.type === 'cancel'
              ? 'Cancel Order'
              : 'Save Address'
        }
        danger={pendingAction?.type === 'cancel' || pendingAction?.type === 'refund'}
        busy={busy}
        onCancel={() => setPendingAction(null)}
        onConfirm={() => void executeAction()}
      >
        {actionError && (
          <div className="text-xs p-2.5 rounded bg-rose-500/15 border border-rose-500/35 text-rose-400">
            {actionError}
          </div>
        )}

        {pendingAction?.type === 'refund' && (
          <div className="space-y-2.5">
            <div>
              <label className="block text-xs text-obsidian-muted mb-1">
                Refund Amount ({pendingAction.order.currency})
              </label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                max={pendingAction.order.total_price}
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="input-field w-full font-mono"
              />
            </div>
            <div>
              <label className="block text-xs text-obsidian-muted mb-1">Reason</label>
              <input
                type="text"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="input-field w-full"
              />
            </div>
          </div>
        )}

        {pendingAction?.type === 'cancel' && (
          <div className="space-y-2.5">
            <div>
              <label className="block text-xs text-obsidian-muted mb-1">Cancellation Reason</label>
              <select value={reason} onChange={(e) => setReason(e.target.value)} className="input-field w-full">
                <option value="CUSTOMER">Customer Request</option>
                <option value="INVENTORY">Inventory Issue</option>
                <option value="FRAUD">Fraud Prevention</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
            <label className="flex items-center gap-2 text-xs text-obsidian-text cursor-pointer">
              <input
                type="checkbox"
                checked={restock}
                onChange={(e) => setRestock(e.target.checked)}
                className="rounded border-obsidian-border"
              />
              Restock items to Shopify inventory
            </label>
          </div>
        )}

        {pendingAction?.type === 'edit_address' && (
          <div className="space-y-2">
            <div>
              <label className="block text-xs text-obsidian-muted mb-1">Street Address</label>
              <input
                type="text"
                value={addr1}
                onChange={(e) => setAddr1(e.target.value)}
                className="input-field w-full"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">City</label>
                <input
                  type="text"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  className="input-field w-full"
                />
              </div>
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">State / Province</label>
                <input
                  type="text"
                  value={province}
                  onChange={(e) => setProvince(e.target.value)}
                  className="input-field w-full"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">Postal Code</label>
                <input
                  type="text"
                  value={zip}
                  onChange={(e) => setZip(e.target.value)}
                  className="input-field w-full"
                />
              </div>
              <div>
                <label className="block text-xs text-obsidian-muted mb-1">Country</label>
                <input
                  type="text"
                  value={country}
                  onChange={(e) => setCountry(e.target.value)}
                  className="input-field w-full"
                />
              </div>
            </div>
          </div>
        )}
      </ConfirmDialog>
    </div>
  );
}
