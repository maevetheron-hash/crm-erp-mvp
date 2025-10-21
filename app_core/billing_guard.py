from functools import wraps
from flask import redirect, url_for, flash, request
from flask_login import current_user
from models import Organization


def is_org_active(org: Organization | None) -> bool:
    if not org:
        return False
    status = (org.subscription_status or '').lower()
    return status in ('active', 'trialing')


def require_active_subscription(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        try:
            org = None
            if getattr(current_user, 'organization_id', None):
                org = Organization.query.get(current_user.organization_id)
            if not is_org_active(org):
                # Para AJAX, retorna 402-like via redirect para billing
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    # Front já lida com redirects como erro; melhor redirecionar páginas normais
                    pass
                flash('Sua assinatura não está ativa. Acesse a página de cobrança para ativar.', 'error')
                return redirect(url_for('billing.billing_view'))
        except Exception:
            flash('Não foi possível validar a assinatura. Tente novamente.', 'error')
            return redirect(url_for('billing.billing_view'))
        return view_func(*args, **kwargs)
    return wrapper


