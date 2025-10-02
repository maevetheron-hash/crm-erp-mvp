from flask import Blueprint, render_template, request, redirect, url_for, jsonify, flash, session
from app_core.i18n import to_babel_locale, to_fc_locale, to_js_intl_locale, to_flag_code, currency_for_lang, currency_symbol
from flask_login import login_required
from datetime import datetime, timedelta
import re
from models import db, Cliente, Servico, Agenda
from app_core.services.metrics import compute_agenda_metrics


bp = Blueprint('agenda_bp', __name__)


@bp.route('/agenda', endpoint='agenda')
@login_required
def agenda():
    clientes = Cliente.query.filter(Cliente.status_crm.in_(['ativo','cliente'])).order_by(Cliente.nome).all()
    try:
        servicos = Servico.query.order_by(Servico.nome).all()
    except:
        servicos = []
    status_filter = request.args.get('status')
    eventos_query = Agenda.query
    if status_filter in ['pendente', 'confirmado', 'concluido']:
        eventos_query = eventos_query.filter(Agenda.status == status_filter)
    eventos = eventos_query.order_by(Agenda.inicio.desc()).all()

    eventos_detalhados = []
    for evento in eventos:
        cliente = Cliente.query.get(evento.cliente_id)
        cliente_nome = cliente.nome if cliente else f"Cliente #{evento.cliente_id}"
        cliente_email = cliente.email if cliente else None

        cliente_telefone_so_numeros = None
        if cliente and cliente.telefone:
            cliente_telefone_so_numeros = re.sub(r'[^0-9]', '', cliente.telefone)

        try:
            servico = Servico.query.get(evento.servico_id)
            servico_nome = servico.nome if servico else f"Serviço #{evento.servico_id}"
        except:
            servico_nome = f"Serviço #{evento.servico_id}"

        data_hora_formatada = evento.inicio.strftime('%d/%m/%Y %H:%M')

        evento_detalhado = {
            'id': evento.id,
            'cliente_id': evento.cliente_id,
            'servico_id': evento.servico_id,
            'inicio': evento.inicio,
            'fim': evento.fim,
            'status': evento.status,
            'observacoes': evento.observacoes,
            'cliente_nome': cliente_nome,
            'cliente_email': cliente_email,
            'cliente_telefone_so_numeros': cliente_telefone_so_numeros,
            'servico_nome': servico_nome,
            'data_hora_formatada': data_hora_formatada
        }
        eventos_detalhados.append(evento_detalhado)

    # Contagens para cards (via serviço de métricas)
    metrics = compute_agenda_metrics()
    servicos_agendados_mes = metrics.get('servicos_agendados_mes', 0)
    agendamentos_pendentes = metrics.get('agendamentos_pendentes', 0)
    agendamentos_confirmados = metrics.get('agendamentos_confirmados', 0)
    agendamentos_concluidos = metrics.get('agendamentos_concluidos', 0)

    lang = request.args.get('lang') or request.cookies.get('lang') or session.get('lang') or 'pt'
    locale = to_babel_locale(lang)
    moeda = currency_for_lang(lang)
    moeda_simbolo = currency_symbol(moeda)
    return render_template('agenda.html',
                           clientes=clientes,
                           servicos=servicos,
                           eventos=eventos,
                           eventos_detalhados=eventos_detalhados,
                           servicos_agendados_mes=servicos_agendados_mes,
                           agendamentos_pendentes=agendamentos_pendentes,
                           agendamentos_confirmados=agendamentos_confirmados,
                           agendamentos_concluidos=agendamentos_concluidos,
                           locale=locale,
                           fc_locale=to_fc_locale(lang),
                           js_intl_locale=to_js_intl_locale(lang),
                           current_lang=lang,
                           current_flag=to_flag_code(lang),
                           moeda=moeda,
                           moeda_simbolo=moeda_simbolo,
                           status_filter=status_filter)


@bp.route('/agenda/salvar', methods=['POST'], endpoint='agenda_salvar')
@login_required
def agenda_salvar():
    cliente_id = request.form.get('cliente_id')
    servico_id = request.form.get('servico_id')
    data = request.form.get('data')
    hora = request.form.get('hora')
    duracao_min = request.form.get('duracao_min', 0)
    status = request.form.get('status', 'pendente')
    observacoes = request.form.get('observacoes')

    if not cliente_id or not servico_id or not data or not hora:
        flash('Todos os campos obrigatórios devem ser preenchidos.', 'error')
        return redirect(url_for('agenda_bp.agenda'))

    try:
        data_hora_str = f"{data} {hora}"
        inicio = datetime.strptime(data_hora_str, '%Y-%m-%d %H:%M')

        fim = None
        if duracao_min and int(duracao_min) > 0:
            fim = inicio + timedelta(minutes=int(duracao_min))

        # Validar cliente ativo
        try:
            cliente = Cliente.query.get(int(cliente_id))
            if not cliente or cliente.status_crm not in ['ativo','cliente']:
                flash('Apenas clientes ativos podem receber agendamentos.', 'error')
                return redirect(url_for('agenda_bp.agenda'))
        except Exception:
            flash('Erro ao validar cliente.', 'error')
            return redirect(url_for('agenda_bp.agenda'))

        novo_agendamento = Agenda(
            cliente_id=int(cliente_id),
            servico_id=int(servico_id),
            inicio=inicio,
            fim=fim,
            status=status,
            observacoes=observacoes
        )

        db.session.add(novo_agendamento)
        db.session.commit()
        link = f"<a class='text-white text-decoration-underline' href='{url_for('agenda_bp.agenda')}#compromissos'>ver na agenda</a>"
        flash(f"Agendamento #{novo_agendamento.id} criado com sucesso — {link}", 'success')
    except Exception:
        db.session.rollback()
        flash('Erro ao criar agendamento. Verifique os dados informados.', 'error')

    return redirect(url_for('agenda_bp.agenda'))


@bp.route('/agenda/deletar/<int:id>', methods=['POST'], endpoint='agenda_deletar')
@login_required
def agenda_deletar(id):
    try:
        agendamento = Agenda.query.get_or_404(id)
        db.session.delete(agendamento)
        db.session.commit()
        flash('Agendamento deletado com sucesso!', 'success')
    except Exception:
        db.session.rollback()
        flash('Erro ao deletar agendamento.', 'error')

    return redirect(url_for('agenda_bp.agenda'))


@bp.route('/api/agenda', endpoint='api_agenda')
@login_required
def api_agenda():
    status_filter = request.args.get('status')
    query = Agenda.query
    if status_filter in ['pendente', 'confirmado', 'concluido']:
        query = query.filter(Agenda.status == status_filter)
    eventos = query.all()
    resultado = []

    for evento in eventos:
        try:
            cliente = Cliente.query.get(evento.cliente_id)
            nome_cliente = cliente.nome if cliente else f"Cliente #{evento.cliente_id}"
        except:
            nome_cliente = f"Cliente #{evento.cliente_id}"

        try:
            servico = Servico.query.get(evento.servico_id)
            nome_servico = servico.nome if servico else f"Serviço #{evento.servico_id}"
        except:
            nome_servico = f"Serviço #{evento.servico_id}"

        # Determinar fim para visualização (fallback 30min quando não houver fim)
        try:
            from datetime import timedelta
            fim_vis = evento.fim if evento.fim else (evento.inicio + timedelta(minutes=30))
        except Exception:
            fim_vis = evento.fim

        evento_calendar = {
            "id": evento.id,
            "title": f"{nome_cliente} - {nome_servico}",
            "start": evento.inicio.isoformat(),
            "end": fim_vis.isoformat() if fim_vis else None,
            "extendedProps": {
                "status": evento.status,
                "observacoes": evento.observacoes,
                "cliente_nome": nome_cliente,
                "servico_nome": nome_servico
            }
        }
        resultado.append(evento_calendar)

    return jsonify(resultado)


@bp.route('/agenda/rows', endpoint='agenda_rows')
@login_required
def agenda_rows():
    status_filter = request.args.get('status')
    eventos_query = Agenda.query
    if status_filter in ['pendente', 'confirmado', 'concluido']:
        eventos_query = eventos_query.filter(Agenda.status == status_filter)
    eventos = eventos_query.order_by(Agenda.inicio.desc()).all()

    eventos_detalhados = []
    for evento in eventos:
        cliente = Cliente.query.get(evento.cliente_id)
        cliente_nome = cliente.nome if cliente else f"Cliente #{evento.cliente_id}"
        cliente_email = cliente.email if cliente else None

        cliente_telefone_so_numeros = None
        if cliente and cliente.telefone:
            cliente_telefone_so_numeros = re.sub(r'[^0-9]', '', cliente.telefone)

        try:
            servico = Servico.query.get(evento.servico_id)
            servico_nome = servico.nome if servico else f"Serviço #{evento.servico_id}"
        except:
            servico_nome = f"Serviço #{evento.servico_id}"

        data_hora_formatada = evento.inicio.strftime('%d/%m/%Y %H:%M')

        evento_detalhado = {
            'id': evento.id,
            'cliente_id': evento.cliente_id,
            'servico_id': evento.servico_id,
            'inicio': evento.inicio,
            'fim': evento.fim,
            'status': evento.status,
            'observacoes': evento.observacoes,
            'cliente_nome': cliente_nome,
            'cliente_email': cliente_email,
            'cliente_telefone_so_numeros': cliente_telefone_so_numeros,
            'servico_nome': servico_nome,
            'data_hora_formatada': data_hora_formatada
        }
        eventos_detalhados.append(evento_detalhado)

    return render_template('partials/agenda_table_rows.html', eventos_detalhados=eventos_detalhados)


@bp.route('/agenda/concluir/<int:id>', methods=['POST'], endpoint='agenda_concluir')
@login_required
def agenda_concluir(id):
    try:
        agendamento = Agenda.query.get_or_404(id)
        agendamento.status = 'concluido'
        db.session.commit()
        flash('Agendamento marcado como concluído.', 'success')
    except Exception:
        db.session.rollback()
        flash('Erro ao concluir agendamento.', 'error')
    return redirect(url_for('agenda_bp.agenda'))


@bp.route('/agenda/status/<int:id>/<status>', methods=['POST'], endpoint='agenda_status')
@login_required
def agenda_status(id, status):
    if status not in ['pendente', 'confirmado', 'concluido']:
        flash('Status inválido.', 'error')
        return redirect(url_for('agenda_bp.agenda'))
    try:
        agendamento = Agenda.query.get_or_404(id)
        agendamento.status = status
        db.session.commit()
        flash(f'Status do agendamento atualizado para {status}.', 'success')
    except Exception:
        db.session.rollback()
        flash('Erro ao atualizar status do agendamento.', 'error')
    return redirect(url_for('agenda_bp.agenda'))


