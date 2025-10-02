from flask import Blueprint, redirect, url_for, render_template, request, session, make_response
from app_core.i18n import to_babel_locale, SUPPORTED_LANGS, to_flag_code, currency_for_lang, currency_symbol
from flask_login import login_required, current_user
from datetime import date
from sqlalchemy import func
from models import Cliente, Agenda, Lancamento


bp = Blueprint('main', __name__)


@bp.route('/')
def index():
    return redirect(url_for('main.dashboard'))


@bp.route('/lang/<lang_code>')
def set_language(lang_code: str):
    if lang_code not in SUPPORTED_LANGS:
        lang_code = 'pt'
    session['lang'] = lang_code
    resp = make_response(redirect(request.referrer or url_for('main.dashboard')))
    resp.set_cookie('lang', lang_code, max_age=60*60*24*365)
    return resp


@bp.route('/dashboard')
@login_required
def dashboard():
    from datetime import datetime, timedelta
    
    hoje = date.today()
    inicio_mes = date(hoje.year, hoje.month, 1)
    if hoje.month == 12:
        fim_mes = date(hoje.year + 1, 1, 1) - timedelta(days=1)
    else:
        fim_mes = date(hoje.year, hoje.month + 1, 1) - timedelta(days=1)
    
    # Mês anterior para comparação
    if hoje.month == 1:
        inicio_mes_anterior = date(hoje.year - 1, 12, 1)
        fim_mes_anterior = date(hoje.year - 1, 12, 31)
    else:
        inicio_mes_anterior = date(hoje.year, hoje.month - 1, 1)
        fim_mes_anterior = date(hoje.year, hoje.month, 1) - timedelta(days=1)

    try:
        clientes_ativos = Cliente.query.count()
    except:
        clientes_ativos = 0

    try:
        sessoes_hoje = Agenda.query.filter(
            func.date(Agenda.inicio) == hoje
        ).count()
    except:
        sessoes_hoje = 0

    try:
        # Receita do mês atual
        faturamento_mes = Lancamento.query.with_entities(func.sum(Lancamento.valor)).filter(
            Lancamento.status == 'pago',
            Lancamento.data >= inicio_mes,
            Lancamento.data <= fim_mes
        ).scalar() or 0.0
        
        # Receita do mês anterior para comparação
        faturamento_mes_anterior = Lancamento.query.with_entities(func.sum(Lancamento.valor)).filter(
            Lancamento.status == 'pago',
            Lancamento.data >= inicio_mes_anterior,
            Lancamento.data <= fim_mes_anterior
        ).scalar() or 0.0
        
        # Calcular variação percentual
        if faturamento_mes_anterior > 0:
            variacao_receita = ((faturamento_mes - faturamento_mes_anterior) / faturamento_mes_anterior) * 100
        else:
            variacao_receita = 0.0
            
    except:
        faturamento_mes = 0.0
        variacao_receita = 0.0

    try:
        # Próximo agendamento
        proximo_agendamento = Agenda.query.filter(
            Agenda.inicio >= datetime.now()
        ).order_by(Agenda.inicio.asc()).first()
    except:
        proximo_agendamento = None

    try:
        # Total de sessões do mês
        total_sessoes_mes = Agenda.query.filter(
            Agenda.inicio >= datetime.combine(inicio_mes, datetime.min.time()),
            Agenda.inicio <= datetime.combine(fim_mes, datetime.max.time())
        ).count()
        
        # Total de sessões realizadas (com status concluído)
        sessoes_realizadas_mes = Agenda.query.filter(
            Agenda.inicio >= datetime.combine(inicio_mes, datetime.min.time()),
            Agenda.inicio <= datetime.combine(fim_mes, datetime.max.time()),
            Agenda.status == 'concluida'
        ).count()
    except:
        total_sessoes_mes = 0
        sessoes_realizadas_mes = 0

    try:
        # Dados de satisfação (simulados por enquanto)
        satisfacao = {
            'excelente': 15,
            'bom': 25,
            'medio': 8,
            'ruim': 2
        }
    except:
        satisfacao = {'excelente': 0, 'bom': 0, 'medio': 0, 'ruim': 0}

    try:
        # Projetos ativos (simulados por enquanto)
        projetos_ativos = {
            'Planejamento': 5,
            'Execução': 8,
            'Revisão': 3,
            'Finalização': 2
        }
    except:
        projetos_ativos = {'Planejamento': 0, 'Execução': 0, 'Revisão': 0, 'Finalização': 0}

    # Define locale/moeda com base em lang vindo de query, cookie ou sessão
    lang = request.args.get('lang') or request.cookies.get('lang') or session.get('lang') or 'pt'
    locale = to_babel_locale(lang)
    moeda = currency_for_lang(lang)

    return render_template('dashboard.html',
                           user=current_user,
                           clientes_ativos=clientes_ativos,
                           sessoes_hoje=sessoes_hoje,
                           faturamento_mes=faturamento_mes,
                           variacao_receita=variacao_receita,
                           proximo_agendamento=proximo_agendamento,
                           total_sessoes_mes=total_sessoes_mes,
                           sessoes_realizadas_mes=sessoes_realizadas_mes,
                           satisfacao=satisfacao,
                           projetos_ativos=projetos_ativos,
                           moeda_simbolo=currency_symbol(moeda),
                           moeda=moeda,
                           locale=locale,
                           current_lang=lang,
                           current_flag=to_flag_code(lang))


