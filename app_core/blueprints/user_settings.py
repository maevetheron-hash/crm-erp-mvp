from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
import os
from models import db, User
from flask import make_response
from app_core.i18n import SUPPORTED_LANGS


bp = Blueprint('settings', __name__)


@bp.route('/settings', methods=['GET'], endpoint='settings_view')
@login_required
def settings_view():
    return render_template('settings.html', user=current_user)


@bp.route('/settings/save', methods=['POST'], endpoint='settings_save')
@login_required
def settings_save():
    nome = request.form.get('nome', '').strip()
    email = request.form.get('email', '').strip()
    lang = request.form.get('lang', '').strip() or 'pt'
    moeda = request.form.get('moeda', '').strip() or current_user.moeda
    if nome:
        current_user.nome = nome
    if email:
        current_user.email = email
    current_user.lang = lang
    current_user.moeda = moeda
    # avatar upload opcional
    try:
        file = request.files.get('avatar')
        if file and file.filename:
            filename = secure_filename(file.filename)
            dest_dir = os.path.join('static', 'uploads', 'avatars')
            os.makedirs(dest_dir, exist_ok=True)
            path = os.path.join(dest_dir, filename)
            file.save(path)
            current_user.avatar_url = '/' + path.replace('\\', '/')
    except Exception:
        pass
    db.session.commit()
    # persistir preferência de idioma em cookie e sessão
    resp = make_response(redirect(url_for('settings.settings_view')))
    try:
        resp.set_cookie('lang', current_user.lang, max_age=60*60*24*365)
    except Exception:
        pass
    flash('Configurações atualizadas.', 'success')
    return resp


@bp.route('/lang/<code>', methods=['GET'], endpoint='set_lang')
def set_lang(code: str):
    lang = (code or 'pt')[:2]
    if lang not in SUPPORTED_LANGS:
        lang = 'pt'
    # Persiste em cookie e sessão
    resp = make_response(redirect(request.referrer or url_for('main.dashboard', lang=lang)))
    try:
        resp.set_cookie('lang', lang, max_age=60*60*24*365)
    except Exception:
        pass
    try:
        from flask import session as flask_session
        flask_session['lang'] = lang
    except Exception:
        pass
    if current_user.is_authenticated:
        try:
            current_user.lang = lang
            db.session.commit()
        except Exception:
            db.session.rollback()
    return resp


