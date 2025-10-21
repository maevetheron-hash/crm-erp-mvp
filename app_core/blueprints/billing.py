from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, jsonify
from app_core.services.billing_service import build_billing_snapshot
from flask_login import login_required, current_user
from models import db, Organization
import os
import stripe
from datetime import datetime


bp = Blueprint('billing', __name__)


def get_stripe():
    api_key = os.environ.get('STRIPE_API_KEY') or current_app.config.get('STRIPE_API_KEY')
    if not api_key:
        raise RuntimeError('Stripe API key not configured')
    stripe.api_key = api_key
    return stripe


def _sync_org_from_stripe(org: Organization):
    """Sincroniza status de assinatura da organização a partir do Stripe.
    Fallback quando o webhook não chegou ainda."""
    try:
        s = get_stripe()
    except Exception:
        return
    if not org or not org.stripe_customer_id:
        return
    try:
        subs = s.Subscription.list(customer=org.stripe_customer_id, limit=1)
        data = subs.data if getattr(subs, 'data', None) else []
        sub = data[0] if data else None
        if sub:
            org.stripe_subscription_id = sub.get('id')
            org.subscription_status = sub.get('status') or org.subscription_status or 'inactive'
            try:
                ts = sub.get('current_period_end')
                if ts:
                    org.current_period_end = datetime.utcfromtimestamp(int(ts))
            except Exception:
                pass
            db.session.commit()
    except Exception as e:
        try:
            current_app.logger.warning(f"[billing] sync fallback failed: {e}")
        except Exception:
            pass


@bp.route('/billing', methods=['GET'], endpoint='billing_view')
@login_required
def billing_view():
    org = Organization.query.get(getattr(current_user, 'organization_id', None))
    price_id = current_app.config.get('STRIPE_PRICE_ID') or os.environ.get('STRIPE_PRICE_ID')
    # Fallback: ao retornar do checkout (?success=1) ou quando solicitado (?refresh=1), sincroniza status
    if org and (request.args.get('success') or request.args.get('refresh') or (org.subscription_status or 'inactive') in ('inactive','past_due','canceled')):
        _sync_org_from_stripe(org)
    portal_enabled = bool(current_app.config.get('STRIPE_PORTAL', True))
    snapshot = {}
    try:
        if org and org.stripe_customer_id:
            # tenta obter a preferência de idioma do usuário atual (pt como fallback)
            user_locale = getattr(current_user, 'lang', None) or current_app.config.get('BABEL_DEFAULT_LOCALE', 'pt')
            snapshot = build_billing_snapshot(org, session_id=request.args.get('session_id'), locale=user_locale)
    except Exception:
        snapshot = {}
    return render_template('billing.html', org=org, price_id=price_id, portal_enabled=portal_enabled, **snapshot)


@bp.route('/billing/manage', methods=['GET'], endpoint='billing_manage')
@login_required
def billing_manage():
    """Página interna de gerenciamento: mostra assinatura, permite cancelar/retomar e atualizar cartão via SetupIntent."""
    org = Organization.query.get(getattr(current_user, 'organization_id', None))
    if not org or not org.stripe_customer_id:
        flash('Cliente de cobrança não encontrado.', 'error')
        return redirect(url_for('billing.billing_view'))
    s = get_stripe()
    sub = None
    payment_methods = []
    try:
        if org.stripe_subscription_id:
            sub = s.Subscription.retrieve(org.stripe_subscription_id, expand=['latest_invoice.payment_intent','items.data.price'])
        else:
            subs = s.Subscription.list(customer=org.stripe_customer_id, limit=1, expand=['data.items.data.price'])
            sub = subs.data[0] if subs and subs.data else None
        pms = s.PaymentMethod.list(customer=org.stripe_customer_id, type='card')
        payment_methods = pms.data if getattr(pms, 'data', None) else []
        setup_intent = s.SetupIntent.create(customer=org.stripe_customer_id)
        client_secret = setup_intent.client_secret
    except Exception:
        flash('Não foi possível carregar dados de cobrança.', 'error')
        return redirect(url_for('billing.billing_view'))
    publishable_key = current_app.config.get('STRIPE_PUBLISHABLE_KEY') or os.environ.get('STRIPE_PUBLISHABLE_KEY')
    return render_template('billing_manage.html', org=org, sub=sub, payment_methods=payment_methods, client_secret=client_secret, pk=publishable_key)


@bp.route('/billing/cancel', methods=['POST'], endpoint='billing_cancel')
@login_required
def billing_cancel():
    s = get_stripe()
    org = Organization.query.get(getattr(current_user, 'organization_id', None))
    if not (org and org.stripe_subscription_id):
        flash('Assinatura não encontrada.', 'error')
        return redirect(url_for('billing.billing_manage'))
    try:
        s.Subscription.update(org.stripe_subscription_id, cancel_at_period_end=True)
        flash('Assinatura será cancelada ao fim do ciclo atual.', 'success')
    except Exception:
        flash('Não foi possível solicitar cancelamento.', 'error')
    return redirect(url_for('billing.billing_manage'))


@bp.route('/billing/resume', methods=['POST'], endpoint='billing_resume')
@login_required
def billing_resume():
    s = get_stripe()
    org = Organization.query.get(getattr(current_user, 'organization_id', None))
    if not (org and org.stripe_subscription_id):
        flash('Assinatura não encontrada.', 'error')
        return redirect(url_for('billing.billing_manage'))
    try:
        s.Subscription.update(org.stripe_subscription_id, cancel_at_period_end=False)
        flash('Assinatura retomada.', 'success')
    except Exception:
        flash('Não foi possível retomar a assinatura.', 'error')
    return redirect(url_for('billing.billing_manage'))


@bp.route('/billing/checkout', methods=['POST'], endpoint='billing_checkout')
@login_required
def billing_checkout():
    s = get_stripe()
    org = Organization.query.get(getattr(current_user, 'organization_id', None))
    if not org:
        flash('Organização não encontrada.', 'error')
        return redirect(url_for('billing.billing_view'))
    # Sempre confiar no valor do servidor para evitar cache do navegador/form antigo
    price_id = current_app.config.get('STRIPE_PRICE_ID') or os.environ.get('STRIPE_PRICE_ID')
    if price_id:
        price_id = price_id.strip()
    try:
        masked_key = (current_app.config.get('STRIPE_API_KEY') or os.environ.get('STRIPE_API_KEY') or '')
        if masked_key:
            masked_key = f"***{masked_key[-6:]}"
        current_app.logger.info(f"[billing_checkout] Using PRICE_ID='{price_id}' with API='{masked_key}'")
    except Exception:
        pass
    if not price_id:
        flash('Plano não configurado.', 'error')
        return redirect(url_for('billing.billing_view'))
    # validar price_id
    try:
        s.Price.retrieve(price_id)
    except Exception:
        flash('Preço do plano inválido ou inexistente. Verifique STRIPE_PRICE_ID.', 'error')
        return redirect(url_for('billing.billing_view'))
    # criar customer se faltar
    if not org.stripe_customer_id:
        cust = s.Customer.create(name=org.nome)
        org.stripe_customer_id = cust.id
        db.session.commit()
    session = s.checkout.Session.create(
        mode='subscription',
        customer=org.stripe_customer_id,
        line_items=[{ 'price': price_id, 'quantity': 1 }],
        customer_update={'name':'auto','address':'auto'},
        success_url=url_for('billing.billing_view', _external=True) + '?success=1&session_id={CHECKOUT_SESSION_ID}',
        cancel_url=url_for('billing.billing_view', _external=True) + '?canceled=1'
    )
    return redirect(session.url)


@bp.route('/billing/portal', methods=['POST'], endpoint='billing_portal')
@login_required
def billing_portal():
    s = get_stripe()
    org = Organization.query.get(getattr(current_user, 'organization_id', None))
    if not (org and org.stripe_customer_id):
        flash('Cliente de cobrança não encontrado.', 'error')
        return redirect(url_for('billing.billing_view'))
    try:
        # Verifica se há configuração do Portal no modo atual (ex.: Test)
        cfgs = s.billing_portal.Configuration.list(limit=1)
        cfg = cfgs.data[0] if getattr(cfgs, 'data', None) else None
        if not cfg:
            flash('Portal do cliente não configurado no Stripe (modo Test). Configure e salve nas configurações do Portal.', 'error')
            return redirect(url_for('billing.billing_view'))
        sess = s.billing_portal.Session.create(
            customer=org.stripe_customer_id,
            return_url=url_for('billing.billing_view', _external=True),
            configuration=cfg.id
        )
    except stripe.error.InvalidRequestError:
        flash('Portal do cliente não está pronto no Stripe (modo Test). Abra o Dashboard e salve a configuração do Portal.', 'error')
        return redirect(url_for('billing.billing_view'))
    except Exception:
        flash('Não foi possível abrir o Portal do cliente no momento.', 'error')
        return redirect(url_for('billing.billing_view'))
    return redirect(sess.url)


@bp.route('/billing/webhook', methods=['POST'], endpoint='billing_webhook')
def billing_webhook():
    s = get_stripe()
    payload = request.get_data(as_text=True)
    sig_header = request.headers.get('Stripe-Signature')
    secret = os.environ.get('STRIPE_WEBHOOK_SECRET') or current_app.config.get('STRIPE_WEBHOOK_SECRET')
    if not secret:
        return ('', 400)
    try:
        event = s.Webhook.construct_event(payload, sig_header, secret)
    except Exception:
        return ('', 400)
    # tratar eventos de assinatura
    if event['type'] in ('checkout.session.completed', 'customer.subscription.created', 'customer.subscription.updated', 'customer.subscription.deleted'):
        data = event['data']['object']
        sub = None
        cust_id = None
        if 'object' in data and data['object'] == 'checkout.session':
            cust_id = data.get('customer')
            sub_id = data.get('subscription')
            if sub_id:
                sub = s.Subscription.retrieve(sub_id)
        elif data.get('object') == 'subscription':
            sub = data
            cust_id = data.get('customer')
        if cust_id:
            org = Organization.query.filter_by(stripe_customer_id=cust_id).first()
            if org and sub:
                org.stripe_subscription_id = sub.get('id')
                org.subscription_status = sub.get('status') or 'inactive'
                try:
                    ts = sub.get('current_period_end')
                    if ts:
                        org.current_period_end = datetime.utcfromtimestamp(int(ts))
                except Exception:
                    pass
                db.session.commit()
    return ('', 200)

 