from flask import Blueprint, render_template, request, redirect, url_for, flash, make_response
from flask_login import login_user, logout_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User


bp = Blueprint('auth', __name__)


@bp.route('/auth/registrar', methods=['GET', 'POST'], endpoint='auth_registrar')
def auth_registrar():
    if request.method == 'POST':
        nome = request.form.get('nome')
        email = request.form.get('email')
        senha = request.form.get('senha')
        profissao = request.form.get('profissao')
        moeda = request.form.get('moeda', 'BRL')

        if not nome or not email or not senha:
            flash('Todos os campos obrigatórios devem ser preenchidos.', 'error')
            return render_template('auth_registrar.html')

        if User.query.filter_by(email=email).first():
            flash('Este email já está cadastrado.', 'error')
            return render_template('auth_registrar.html')

        senha_hash = generate_password_hash(senha)
        novo_user = User(
            nome=nome,
            email=email,
            senha_hash=senha_hash,
            profissao=profissao,
            moeda=moeda
        )

        db.session.add(novo_user)
        db.session.commit()

        flash('Usuário cadastrado com sucesso! Faça login.', 'success')
        return redirect(url_for('auth.auth_login'))

    return render_template('auth_registrar.html')


@bp.route('/auth/login', methods=['GET', 'POST'], endpoint='auth_login')
def auth_login():
    if request.method == 'POST':
        email = request.form.get('email')
        senha = request.form.get('senha')

        if not email or not senha:
            flash('Email e senha são obrigatórios.', 'error')
            return render_template('auth_login.html')

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.senha_hash, senha):
            login_user(user)
            flash(f'Bem-vindo(a), {user.nome}!', 'success')
            # Persiste idioma em cookie se já estiver na session
            from flask import make_response
            resp = make_response(redirect(url_for('main.dashboard')))
            lang = getattr(request, 'args', {}).get('lang') or request.cookies.get('lang') or 'pt'
            if lang in {'pt', 'en'}:
                resp.set_cookie('lang', lang, max_age=60*60*24*365)
            return resp
        else:
            flash('Email ou senha incorretos.', 'error')

    return render_template('auth_login.html')


@bp.route('/auth/logout', endpoint='auth_logout')
@login_required
def auth_logout():
    logout_user()
    flash('Você foi desconectado.', 'success')
    resp = make_response(redirect(url_for('auth.auth_login')))
    # Limpa cookie de idioma ao sair (opcional)
    resp.set_cookie('lang', '', expires=0)
    return resp


