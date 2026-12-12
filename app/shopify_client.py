"""Shopify Admin GraphQL client + clearly-labeled demo order sidebar provider."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import get_env, has_live_shopify
from app.db import HelpdeskDB, utc_now_iso

logger = logging.getLogger(__name__)


def _shopify_graphql(query: str, variables: dict[str, Any]) -> dict[str, Any]:
    shop = get_env("SHOPIFY_SHOP_DOMAIN", "").strip()
    token = get_env("SHOPIFY_ACCESS_TOKEN", "").strip()
    version = get_env("SHOPIFY_API_VERSION", "2025-01").strip() or "2025-01"
    url = f"https://{shop}/admin/api/{version}/graphql.json"
    headers = {
        "X-Shopify-Access-Token": token,
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(url, headers=headers, json={"query": query, "variables": variables})
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("errors"):
            raise RuntimeError(f"Shopify GraphQL error: {payload['errors']}")
        return payload.get("data") or {}


def _fetch_live_orders(customer_email: str | None, order_number: str | None) -> list[dict[str, Any]]:
    search_parts: list[str] = []
    if customer_email:
        search_parts.append(f"email:{customer_email}")
    elif order_number:
        search_parts.append(f"name:{order_number}")
    if not search_parts:
        return []

    query = """
    query LookupCustomerOrders($q: String!) {
      orders(first: 10, query: $q, sortKey: CREATED_AT, reverse: true) {
        edges {
          node {
            id
            name
            createdAt
            updatedAt
            displayFinancialStatus
            displayFulfillmentStatus
            totalPriceSet { shopMoney { amount currencyCode } }
            customer { displayName email }
            shippingAddress { name address1 city province zip country }
            fulfillments(first: 3) {
              trackingInfo { company number url }
            }
            lineItems(first: 10) {
              edges {
                node {
                  title
                  quantity
                  originalUnitPriceSet { shopMoney { amount } }
                }
              }
            }
          }
        }
      }
    }
    """
    data = _shopify_graphql(query, {"q": " ".join(search_parts)})
    edges = (data.get("orders") or {}).get("edges") or []
    results: list[dict[str, Any]] = []
    for edge in edges:
        node = edge.get("node") or {}
        fulfillments = node.get("fulfillments") or []
        tinfo = (fulfillments[0].get("trackingInfo") or [{}])[0] if fulfillments else {}
        money = (node.get("totalPriceSet") or {}).get("shopMoney") or {}
        cust = node.get("customer") or {}
        line_items = []
        for li in (node.get("lineItems") or {}).get("edges") or []:
            lnode = li.get("node") or {}
            price = ((lnode.get("originalUnitPriceSet") or {}).get("shopMoney") or {}).get("amount", "0")
            line_items.append(
                {
                    "title": lnode.get("title", "Item"),
                    "quantity": int(lnode.get("quantity", 1)),
                    "price": float(price),
                }
            )
        results.append(
            {
                "id": node.get("id", ""),
                "order_number": node.get("name", ""),
                "customer_email": cust.get("email", customer_email or ""),
                "customer_name": cust.get("displayName", ""),
                "financial_status": str(node.get("displayFinancialStatus", "PAID")).lower(),
                "fulfillment_status": str(node.get("displayFulfillmentStatus", "UNFULFILLED")).lower(),
                "total_price": float(money.get("amount", 0.0)),
                "currency": money.get("currencyCode", "USD"),
                "carrier": tinfo.get("company"),
                "tracking_number": tinfo.get("number"),
                "tracking_url": tinfo.get("url"),
                "shipping_address": node.get("shippingAddress") or {},
                "line_items": line_items,
                "created_at": node.get("createdAt", utc_now_iso()),
                "updated_at": node.get("updatedAt", utc_now_iso()),
                "is_demo": False,
            }
        )
    return results


def get_shopify_sidebar_data(db: HelpdeskDB, ticket: dict[str, Any]) -> dict[str, Any]:
    """Return customer profile, orders, mode (live/demo), and logged actions for a ticket."""
    email = ticket.get("customer_email")
    order_number = ticket.get("order_number")
    mode = "demo"
    warning: str | None = None
    orders: list[dict[str, Any]] = []

    if has_live_shopify():
        try:
            orders = _fetch_live_orders(email, order_number)
            mode = "live"
        except Exception as exc:
            logger.warning("Live Shopify order lookup failed (%s); falling back to demo orders.", exc)
            warning = f"Live Shopify lookup unavailable ({exc}); displaying local demo orders."
            orders = db.find_demo_orders(customer_email=email, order_number=order_number)
            mode = "demo"
    else:
        orders = db.find_demo_orders(customer_email=email, order_number=order_number)

    ltv = round(sum(float(o.get("total_price", 0.0)) for o in orders), 2)
    action_logs = db.list_order_action_logs(ticket_id=ticket["id"], limit=30)

    return {
        "mode": mode,
        "is_demo": mode == "demo",
        "warning": warning,
        "customer": {
            "name": ticket.get("customer_name", ""),
            "email": email,
            "handle": ticket.get("customer_handle"),
            "orders_count": len(orders),
            "lifetime_value": ltv,
            "currency": orders[0].get("currency", "USD") if orders else "USD",
        },
        "orders": orders,
        "action_logs": action_logs,
    }


def execute_shopify_order_action(
    db: HelpdeskDB,
    *,
    order_id: str,
    action_type: str,
    ticket_id: str | None,
    actor: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute refund, cancel, or edit_address in live Shopify or demo mode and log the action."""
    if action_type not in ("refund", "cancel", "edit_address"):
        raise ValueError("Unsupported Shopify action. Must be refund, cancel, or edit_address.")

    if has_live_shopify() and order_id.startswith("gid://shopify/Order/"):
        return _execute_live_action(
            db,
            order_id=order_id,
            action_type=action_type,
            ticket_id=ticket_id,
            actor=actor,
            payload=payload,
        )

    order = db.get_demo_order(order_id)
    if not order:
        raise LookupError(f"Order '{order_id}' not found.")

    if action_type == "refund":
        amount = payload.get("amount")
        reason = str(payload.get("reason") or "Customer support refund").strip()
        if amount is not None:
            amount_f = float(amount)
            if amount_f <= 0 or amount_f > float(order["total_price"]):
                raise ValueError(
                    f"Refund amount must be between $0.01 and ${order['total_price']:.2f}."
                )
            new_fin = "partially_refunded" if amount_f < float(order["total_price"]) else "refunded"
            msg = f"[DEMO] Refunded ${amount_f:.2f} {order['currency']} on {order['order_number']} ({reason})."
        else:
            new_fin = "refunded"
            msg = f"[DEMO] Issued full refund (${order['total_price']:.2f} {order['currency']}) on {order['order_number']} ({reason})."
        order["financial_status"] = new_fin
        order["updated_at"] = utc_now_iso()
        updated = db.upsert_demo_order(order)

    elif action_type == "cancel":
        if order["fulfillment_status"] == "delivered":
            raise ValueError("Cannot cancel an already delivered order; issue a return or refund instead.")
        reason = str(payload.get("reason") or "CUSTOMER").strip()
        order["fulfillment_status"] = "cancelled"
        order["financial_status"] = "refunded"
        order["updated_at"] = utc_now_iso()
        updated = db.upsert_demo_order(order)
        msg = f"[DEMO] Cancelled order {order['order_number']} (reason: {reason}, restock: {bool(payload.get('restock', True))})."

    else:  # edit_address
        addr = dict(order.get("shipping_address") or {})
        for field in ("name", "address1", "city", "province", "zip", "country"):
            if field in payload and str(payload[field]).strip():
                addr[field] = str(payload[field]).strip()
        if not addr.get("address1") or not addr.get("city"):
            raise ValueError("Shipping address requires at least address1 and city.")
        order["shipping_address"] = addr
        order["updated_at"] = utc_now_iso()
        updated = db.upsert_demo_order(order)
        msg = f"[DEMO] Updated shipping address on {order['order_number']} to {addr.get('address1')}, {addr.get('city')}."

    log_entry = db.log_order_action(
        ticket_id=ticket_id,
        order_id=updated["id"],
        order_number=updated["order_number"],
        action_type=action_type,
        mode="demo",
        actor=actor,
        payload=payload,
        result_status="success",
        result_message=msg,
    )
    return {"mode": "demo", "order": updated, "log": log_entry, "message": msg}


def _execute_live_action(
    db: HelpdeskDB,
    *,
    order_id: str,
    action_type: str,
    ticket_id: str | None,
    actor: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    order_num = str(payload.get("order_number") or order_id)
    try:
        if action_type == "cancel":
            mutation = """
            mutation CancelOrder($orderId: ID!, $reason: OrderCancelReason!, $restock: Boolean!, $refund: Boolean!) {
              orderCancel(orderId: $orderId, reason: $reason, restock: $restock, refund: $refund) {
                orderCancelUserErrors { field message }
              }
            }
            """
            reason = str(payload.get("reason") or "CUSTOMER").upper()
            if reason not in ("CUSTOMER", "FRAUD", "INVENTORY", "DECLINED", "OTHER"):
                reason = "CUSTOMER"
            data = _shopify_graphql(
                mutation,
                {
                    "orderId": order_id,
                    "reason": reason,
                    "restock": bool(payload.get("restock", True)),
                    "refund": True,
                },
            )
            errs = (data.get("orderCancel") or {}).get("orderCancelUserErrors") or []
            if errs:
                raise RuntimeError(errs[0].get("message", "Shopify orderCancel rejected"))
            msg = f"Cancelled live Shopify order {order_num}."

        elif action_type == "edit_address":
            mutation = """
            mutation UpdateOrderAddress($input: OrderInput!) {
              orderUpdate(input: $input) {
                order { id name }
                userErrors { field message }
              }
            }
            """
            shipping_input = {
                k: str(payload[k]).strip()
                for k in ("address1", "city", "province", "zip", "country")
                if payload.get(k)
            }
            data = _shopify_graphql(
                mutation,
                {"input": {"id": order_id, "shippingAddress": shipping_input}},
            )
            errs = (data.get("orderUpdate") or {}).get("userErrors") or []
            if errs:
                raise RuntimeError(errs[0].get("message", "Shopify orderUpdate rejected"))
            msg = f"Updated shipping address on live Shopify order {order_num}."

        else:  # refund
            mutation = """
            mutation CreateRefund($input: RefundInput!) {
              refundCreate(input: $input) {
                refund { id }
                userErrors { field message }
              }
            }
            """
            note = str(payload.get("reason") or "Support refund")
            refund_input: dict[str, Any] = {"orderId": order_id, "note": note, "notify": True}
            data = _shopify_graphql(mutation, {"input": refund_input})
            errs = (data.get("refundCreate") or {}).get("userErrors") or []
            if errs:
                raise RuntimeError(errs[0].get("message", "Shopify refundCreate rejected"))
            msg = f"Submitted live Shopify refund on order {order_num}."

        log_entry = db.log_order_action(
            ticket_id=ticket_id,
            order_id=order_id,
            order_number=order_num,
            action_type=action_type,
            mode="live",
            actor=actor,
            payload=payload,
            result_status="success",
            result_message=msg,
        )
        return {"mode": "live", "order": None, "log": log_entry, "message": msg}
    except Exception as exc:
        db.log_order_action(
            ticket_id=ticket_id,
            order_id=order_id,
            order_number=order_num,
            action_type=action_type,
            mode="live",
            actor=actor,
            payload=payload,
            result_status="error",
            result_message=str(exc),
        )
        raise RuntimeError(f"Shopify live action failed: {exc}") from exc
