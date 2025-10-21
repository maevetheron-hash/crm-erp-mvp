import os
from datetime import datetime
from typing import Dict, Any, Tuple, Optional, List

import stripe
from flask import current_app
from models import db, Organization


def _get_stripe() -> stripe:
    api_key = os.environ.get('STRIPE_API_KEY') or current_app.config.get('STRIPE_API_KEY')
    if not api_key:
        raise RuntimeError('Stripe API key not configured')
    stripe.api_key = api_key
    return stripe


def _fmt_br(ts: Optional[int]) -> Optional[str]:
    try:
        if not ts:
            return None
        return datetime.utcfromtimestamp(int(ts)).strftime('%d/%m/%Y %H:%M')
    except Exception:
        return None


def _translate_subscription_status(status: str, locale: str) -> Tuple[str, bool]:
    st = (status or 'inactive').lower()
    maps = {
        'pt': {
            'active': 'Ativo',
            'trialing': 'Em avaliação',
            'past_due': 'Em atraso',
            'canceled': 'Cancelada',
            'incomplete': 'Incompleta',
            'incomplete_expired': 'Expirada',
            'unpaid': 'Não paga',
            'paused': 'Pausada',
            'inactive': 'Inativa',
        },
        'en': {
            'active': 'Active',
            'trialing': 'Trialing',
            'past_due': 'Past due',
            'canceled': 'Canceled',
            'incomplete': 'Incomplete',
            'incomplete_expired': 'Incomplete expired',
            'unpaid': 'Unpaid',
            'paused': 'Paused',
            'inactive': 'Inactive',
        }
    }
    m = maps.get((locale or 'pt')[:2], maps['en'])
    return m.get(st, st.capitalize()), st in ('active', 'trialing')


def _translate_invoice_status(status: str, locale: str) -> str:
    st = (status or '').lower()
    maps = {
        'pt': {
            'paid': 'Pago',
            'open': 'Aberta',
            'draft': 'Rascunho',
            'uncollectible': 'Incoletável',
            'void': 'Anulada',
        },
        'en': {
            'paid': 'Paid',
            'open': 'Open',
            'draft': 'Draft',
            'uncollectible': 'Uncollectible',
            'void': 'Void',
        }
    }
    m = maps.get((locale or 'pt')[:2], maps['en'])
    return m.get(st, st.capitalize())


def _translate_payment_status(raw: str, locale: str) -> str:
    st = (raw or '').lower()
    maps = {
        'pt': {
            'succeeded': 'Pago',
            'requires_payment_method': 'Precisa de método de pagamento',
            'requires_action': 'Ação necessária',
            'processing': 'Processando',
            'canceled': 'Cancelado',
            'requires_confirmation': 'Aguardando confirmação',
            'paid': 'Pago',
            'open': 'Aberta',
            'draft': 'Rascunho',
            'uncollectible': 'Incoletável',
            'void': 'Anulada',
        },
        'en': {
            'succeeded': 'Paid',
            'requires_payment_method': 'Requires payment method',
            'requires_action': 'Action required',
            'processing': 'Processing',
            'canceled': 'Canceled',
            'requires_confirmation': 'Awaiting confirmation',
            'paid': 'Paid',
            'open': 'Open',
            'draft': 'Draft',
            'uncollectible': 'Uncollectible',
            'void': 'Void',
        }
    }
    m = maps.get((locale or 'pt')[:2], maps['en'])
    return m.get(st, st.capitalize())


def build_billing_snapshot(org: Organization, session_id: Optional[str] = None, locale: Optional[str] = None) -> Dict[str, Any]:
    s = _get_stripe()
    customer_name = None
    customer_email = None

    # Try enrich from checkout session (nome/email do comprador)
    if session_id:
        try:
            chk = s.checkout.Session.retrieve(session_id, expand=['customer'])
            cust = chk.get('customer')
            cust_id = None
            if isinstance(cust, dict):
                cust_id = cust.get('id')
                customer_name = cust.get('name') or customer_name
                customer_email = cust.get('email') or customer_email
            elif isinstance(cust, str):
                cust_id = cust
            if cust_id and cust_id != org.stripe_customer_id:
                org.stripe_customer_id = cust_id
                db.session.commit()
        except Exception:
            pass

    # Load subscription
    sub = None
    try:
        if org.stripe_subscription_id:
            sub = s.Subscription.retrieve(org.stripe_subscription_id, expand=['latest_invoice.payment_intent', 'items.data.price', 'plan.product'])
        else:
            subs = s.Subscription.list(customer=org.stripe_customer_id, limit=1, expand=['data.latest_invoice.payment_intent', 'data.items.data.price', 'data.plan.product'])
            sub = subs.data[0] if subs and subs.data else None
            if sub and sub.get('id') and not org.stripe_subscription_id:
                org.stripe_subscription_id = sub.get('id')
                db.session.commit()
    except Exception:
        sub = None

    # Status / datas no modelo (fallback ao webhook)
    try:
        if sub:
            org.subscription_status = sub.get('status') or org.subscription_status or 'inactive'
            cpe = sub.get('current_period_end')
            if cpe:
                org.current_period_end = datetime.utcfromtimestamp(int(cpe))
            db.session.commit()
    except Exception:
        db.session.rollback()

    status_label, status_is_active = _translate_subscription_status(org.subscription_status or 'inactive', locale or 'pt')

    # Customer details (final)
    try:
        cust = s.Customer.retrieve(org.stripe_customer_id)
        customer_name = cust.get('name') or customer_name
        customer_email = cust.get('email') or customer_email
    except Exception:
        pass

    # Plan details
    plan_amount = None
    plan_currency = None
    price_nickname = None
    product_name = None
    display_plan_name = None
    interval_label = None
    cycle_anchor_fmt = None
    start_date_fmt = None
    payment_status_pt = None

    if sub:
        try:
            cycle_anchor_fmt = _fmt_br(sub.get('current_period_start'))
            # preferir desde já o fim do período atual como "renova em"
            if not locals().get('renewal_fmt'):
                renewal_candidate = sub.get('current_period_end')
                if renewal_candidate:
                    renewal_fmt = _fmt_br(renewal_candidate)
            sd = sub.get('start_date')
            if sd:
                start_date_fmt = _fmt_br(sd)
            items = sub.get('items', {}).get('data', [])
            if items:
                price = items[0].get('price') or {}
                plan_amount = price.get('unit_amount')
                if plan_amount is None:
                    try:
                        uad = price.get('unit_amount_decimal')
                        if uad is not None:
                            plan_amount = int(float(uad))
                    except Exception:
                        pass
                plan_currency = price.get('currency')
                price_nickname = price.get('nickname')
                prod_id = price.get('product')
                rec = price.get('recurring') or {}
                interval = (rec.get('interval') or '').lower()
                interval_count = int(rec.get('interval_count') or 1)
                if interval:
                    base = {'month': 'mês', 'year': 'ano', 'week': 'semana', 'day': 'dia'}.get(interval, interval)
                    interval_label = f"{interval_count} {base}" if interval_count > 1 else base
                try:
                    if prod_id:
                        prod = s.Product.retrieve(prod_id)
                        product_name = prod.get('name') or product_name
                except Exception:
                    pass
            latest = sub.get('latest_invoice')
            if isinstance(latest, dict):
                pi = latest.get('payment_intent') or {}
                raw = (pi.get('status') or latest.get('status') or '').lower()
                payment_status_pt = _translate_payment_status(raw, locale or 'pt')
        except Exception:
            pass

    display_plan_name = price_nickname or product_name

    # Próxima fatura (upcoming) e faturas pagas
    invoices_rows: List[Dict[str, Any]] = []
    renewal_fmt = None
    try:
        up = None
        if org.stripe_subscription_id:
            up = s.Invoice.upcoming(customer=org.stripe_customer_id, subscription=org.stripe_subscription_id)
        else:
            up = s.Invoice.upcoming(customer=org.stripe_customer_id)
        if up:
            up_ts = up.get('next_payment_attempt') or up.get('due_date') or up.get('created')
            up_dt = _fmt_br(up_ts)
            if up_dt:
                renewal_fmt = up_dt
            invoices_rows.append({
                'created_fmt': up_dt,
                'total_amount': (up.get('total') or 0) / 100.0,
                'currency': (up.get('currency') or '').upper(),
                'status': 'Prevista',
                'hosted_invoice_url': up.get('hosted_invoice_url')
            })
    except Exception:
        pass

    try:
        invs = s.Invoice.list(customer=org.stripe_customer_id, status='paid', limit=5)
        for inv in (invs.data or []):
            invoices_rows.append({
                'created_fmt': _fmt_br(inv.get('created')),
                'total_amount': (inv.get('total') or 0) / 100.0,
                'currency': (inv.get('currency') or '').upper(),
                'status': inv.get('status'),
                'status_label': _translate_invoice_status(inv.get('status'), locale or 'pt'),
                'hosted_invoice_url': inv.get('hosted_invoice_url')
            })
    except Exception:
        pass

    # Caso não tenha upcoming, usar current_period_end da assinatura
    if not renewal_fmt and getattr(org, 'current_period_end', None):
        try:
            renewal_fmt = _fmt_br(int(org.current_period_end.timestamp()))
        except Exception:
            renewal_fmt = None

    snapshot = dict(
        customer_name=customer_name,
        customer_email=customer_email,
        plan_amount=plan_amount,
        plan_currency=plan_currency,
        interval_label=interval_label,
        status_label=status_label,
        status_is_active=status_is_active,
        renewal_fmt=renewal_fmt,
        start_date_fmt=start_date_fmt,
        cycle_anchor_fmt=cycle_anchor_fmt,
        invoices=invoices_rows,
        display_plan_name=display_plan_name,
        product_name=product_name,
        price_nickname=price_nickname,
        payment_status=payment_status_pt or None,
    )
    return snapshot


