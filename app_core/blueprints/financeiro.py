from flask import Blueprint, render_template, request, redirect, url_for, jsonify, flash, session
from app_core.i18n import to_babel_locale, to_flag_code, currency_for_lang, currency_symbol
from flask_login import login_required, current_user
from datetime import datetime, timedelta, date
from sqlalchemy import func
from models import db, Cliente, Lancamento


bp = Blueprint('financeiro', __name__)


@bp.route('/financeiro', endpoint='financeiro')
@login_required
def financeiro():
    clientes = Cliente.query.filter(Cliente.status_crm.in_(['ativo','cliente'])).order_by(Cliente.nome).all()
    lancamentos = Lancamento.query.order_by(Lancamento.data.desc(), Lancamento.id.desc()).all()

    hoje = date.today()
    inicio_mes = date(hoje.year, hoje.month, 1)
    if hoje.month == 12:
        fim_mes = date(hoje.year + 1, 1, 1) - timedelta(days=1)
    else:
        fim_mes = date(hoje.year, hoje.month + 1, 1) - timedelta(days=1)

    lancamentos_mes = Lancamento.query.filter(
        Lancamento.data >= inicio_mes,
        Lancamento.data <= fim_mes
    ).all()

    total_pago_mes = sum(l.valor for l in lancamentos_mes if l.status == 'pago')
    total_pendente_mes = sum(l.valor for l in lancamentos_mes if l.status == 'pendente')

    lang = request.args.get('lang') or request.cookies.get('lang') or session.get('lang') or 'pt'
    moeda = currency_for_lang(lang)
    moeda_simbolo = currency_symbol(moeda)
    locale = to_babel_locale(lang)

    return render_template('financeiro.html',
                           clientes=clientes,
                           lancamentos=lancamentos,
                           total_pago_mes=total_pago_mes,
                           total_pendente_mes=total_pendente_mes,
                           moeda_simbolo=moeda_simbolo,
                           moeda=moeda,
                           locale=locale,
                           current_lang=lang,
                           current_flag=to_flag_code(lang))


@bp.route('/financeiro/salvar', methods=['POST'], endpoint='financeiro_salvar')
@login_required
def financeiro_salvar():
    cliente_id = request.form.get('cliente_id')
    data_str = request.form.get('data')
    valor_str = request.form.get('valor')
    status = request.form.get('status', 'pendente')
    forma_pagamento = request.form.get('forma_pagamento')
    descricao = request.form.get('descricao')

    if not cliente_id or not data_str or not valor_str:
        flash('Cliente, data e valor são obrigatórios.', 'error')
        return redirect(url_for('financeiro.financeiro'))

    try:
        data_obj = datetime.strptime(data_str, '%Y-%m-%d').date()
        valor_float = float(valor_str.replace(',', '.'))

        # Validar cliente ativo
        try:
            cliente = Cliente.query.get(int(cliente_id))
            if not cliente or cliente.status_crm not in ['ativo','cliente']:
                flash('Apenas clientes ativos podem ter lançamentos financeiros.', 'error')
                return redirect(url_for('financeiro.financeiro'))
        except Exception:
            flash('Erro ao validar cliente.', 'error')
            return redirect(url_for('financeiro.financeiro'))

        novo_lancamento = Lancamento(
            cliente_id=int(cliente_id),
            data=data_obj,
            valor=valor_float,
            status=status,
            forma_pagamento=forma_pagamento,
            descricao=descricao
        )

        db.session.add(novo_lancamento)
        db.session.commit()
        link = f"<a class='text-white text-decoration-underline' href='{url_for('financeiro.financeiro')}'>ver no financeiro</a>"
        flash(f"Lançamento #{novo_lancamento.id} criado com sucesso — {link}", 'success')
    except ValueError:
        flash('Erro nos dados fornecidos. Verifique data e valor.', 'error')
    except Exception:
        db.session.rollback()
        flash('Erro ao criar lançamento.', 'error')

    return redirect(url_for('financeiro.financeiro'))


@bp.route('/financeiro/deletar/<int:id>', methods=['POST'], endpoint='financeiro_deletar')
@login_required
def financeiro_deletar(id):
    try:
        lancamento = Lancamento.query.get_or_404(id)
        db.session.delete(lancamento)
        db.session.commit()
        flash('Lançamento deletado com sucesso!', 'success')
    except Exception:
        db.session.rollback()
        flash('Erro ao deletar lançamento.', 'error')

    return redirect(url_for('financeiro.financeiro'))


@bp.route('/api/financeiro/mensal', endpoint='api_financeiro_mensal')
@login_required
def api_financeiro_mensal():
    hoje = date.today()
    inicio_mes = date(hoje.year, hoje.month, 1)
    if hoje.month == 12:
        fim_mes = date(hoje.year + 1, 1, 1) - timedelta(days=1)
    else:
        fim_mes = date(hoje.year, hoje.month + 1, 1) - timedelta(days=1)

    lancamentos_pagos = Lancamento.query.filter(
        Lancamento.data >= inicio_mes,
        Lancamento.data <= fim_mes,
        Lancamento.status == 'pago'
    ).all()

    totais_por_dia = {}
    for lancamento in lancamentos_pagos:
        dia_str = lancamento.data.strftime('%Y-%m-%d')
        if dia_str not in totais_por_dia:
            totais_por_dia[dia_str] = 0.0
        totais_por_dia[dia_str] += lancamento.valor

    resultado = [
        {"dia": dia, "total": total}
        for dia, total in sorted(totais_por_dia.items())
    ]

    return jsonify(resultado)


@bp.route('/api/financeiro/semanal', endpoint='api_financeiro_semanal')
@login_required
def api_financeiro_semanal():
    hoje = date.today()
    resultado = []
    for i in range(5, -1, -1):
        dias_atras = i * 7 + hoje.weekday()
        segunda_feira = hoje - timedelta(days=dias_atras)
        domingo = segunda_feira + timedelta(days=6)

        ano, semana, _ = segunda_feira.isocalendar()
        semana_label = f"{ano}-W{semana:02d}"

        total_semana = db.session.query(func.sum(Lancamento.valor)).filter(
            Lancamento.status == 'pago',
            Lancamento.data >= segunda_feira,
            Lancamento.data <= domingo
        ).scalar() or 0.0

        resultado.append({
            "semana_label": semana_label,
            "total": total_semana
        })

    return jsonify(resultado)


