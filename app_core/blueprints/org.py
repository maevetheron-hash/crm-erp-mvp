from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, Organization, User


bp = Blueprint('org', __name__)


@bp.route('/org', methods=['GET'], endpoint='org_view')
@login_required
def org_view():
    org = None
    try:
        if getattr(current_user, 'organization_id', None):
            org = Organization.query.get(current_user.organization_id)
    except Exception:
        org = None
    return render_template('org.html', org=org)


@bp.route('/org/salvar', methods=['POST'], endpoint='org_salvar')
@login_required
def org_salvar():
    nome = (request.form.get('nome') or '').strip()
    if not nome:
        flash('Nome da organização é obrigatório.', 'error')
        return redirect(url_for('org.org_view'))
    try:
        org = None
        # Atualiza ou cria
        if getattr(current_user, 'organization_id', None):
            org = Organization.query.get(current_user.organization_id)
            if org:
                org.nome = nome
        if not org:
            org = Organization(nome=nome)
            db.session.add(org)
            db.session.flush()
            # vincula usuário atual
            u = User.query.get(current_user.id)
            if u:
                u.organization_id = org.id
        db.session.commit()
        flash('Organização salva com sucesso.', 'success')
    except Exception:
        db.session.rollback()
        flash('Erro ao salvar organização.', 'error')
    return redirect(url_for('org.org_view'))



