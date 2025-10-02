from flask import Blueprint, render_template, request, redirect, url_for, session
from flask_login import login_required
from models import db, Servico
from app_core.i18n import to_babel_locale, currency_for_lang, currency_symbol


bp = Blueprint('servicos', __name__)


@bp.route('/servicos', endpoint='servicos_list')
@login_required
def servicos_list():
    servicos = Servico.query.order_by(Servico.id.desc()).all()
    lang = request.args.get('lang') or request.cookies.get('lang') or session.get('lang') or 'pt'
    locale = to_babel_locale(lang)
    moeda = currency_for_lang(lang)
    moeda_simbolo = currency_symbol(moeda)
    return render_template('servicos.html', servicos=servicos, locale=locale, moeda=moeda, moeda_simbolo=moeda_simbolo)


@bp.route('/servicos/salvar', methods=['POST'], endpoint='servicos_salvar')
@login_required
def servicos_salvar():
    nome = request.form.get('nome')
    preco = request.form.get('preco')
    descricao = request.form.get('descricao')
    if nome and preco:
        novo = Servico(nome=nome, preco=float(preco), descricao=descricao)
        db.session.add(novo)
        db.session.commit()
    return redirect(url_for('servicos.servicos_list'))


@bp.route('/servicos/deletar/<int:id>', methods=['POST'], endpoint='servicos_deletar')
@login_required
def servicos_deletar(id):
    s = Servico.query.get_or_404(id)
    db.session.delete(s)
    db.session.commit()
    return redirect(url_for('servicos.servicos_list'))



