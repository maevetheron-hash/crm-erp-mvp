from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, session
from app_core.i18n import to_babel_locale, to_flag_code, currency_for_lang, currency_symbol
from flask_login import login_required, current_user
from datetime import datetime
import os
from models import db, Cliente, Proposta, Agenda, Lancamento, Servico
from app_core.services.metrics import compute_propostas_metrics


bp = Blueprint('propostas', __name__)


@bp.route('/propostas', endpoint='propostas_list')
@login_required
def propostas_list():
    clientes = Cliente.query.order_by(Cliente.nome).all()
    propostas = Proposta.query.order_by(Proposta.criado_em.desc()).all()
    servicos = []
    try:
        servicos = Servico.query.order_by(Servico.nome).all()
    except Exception:
        servicos = []
    metrics = compute_propostas_metrics()
    # Contagem de negociações pendentes
    try:
        negociacoes_pendentes = Proposta.query.filter(Proposta.status == 'pendente').count()
    except Exception:
        negociacoes_pendentes = 0
    lang = request.args.get('lang') or request.cookies.get('lang') or session.get('lang') or 'pt'
    moeda = currency_for_lang(lang)
    moeda_simbolo = currency_symbol(moeda)
    locale = to_babel_locale(lang)
    return render_template('propostas.html', clientes=clientes, propostas=propostas, servicos=servicos, negociacoes_pendentes=metrics['negociacoes_pendentes'], moeda_simbolo=moeda_simbolo, moeda=moeda, locale=locale, current_lang=lang, current_flag=to_flag_code(lang))


@bp.route('/propostas/salvar', methods=['POST'], endpoint='propostas_salvar')
@login_required
def propostas_salvar():
    cliente_id = request.form.get('cliente_id')
    titulo = request.form.get('titulo')
    valor_str = request.form.get('valor')
    prazo = request.form.get('prazo')
    observacoes = request.form.get('observacoes')

    if not cliente_id or not titulo or not valor_str:
        flash('Cliente, título e valor são obrigatórios.', 'error')
        return redirect(url_for('propostas.propostas_list'))

    try:
        valor = float((valor_str or '0').replace(',', '.'))
        p = Proposta(
            cliente_id=int(cliente_id),
            titulo=titulo,
            valor=valor,
            prazo=prazo,
            observacoes=observacoes,
            criado_em=datetime.utcnow()
        )
        db.session.add(p)
        db.session.commit()
        flash('Proposta criada com sucesso!', 'success')
    except Exception:
        db.session.rollback()
        flash('Erro ao salvar proposta.', 'error')

    return redirect(url_for('propostas.propostas_list'))


@bp.route('/propostas/editar/<int:id>', methods=['POST'], endpoint='propostas_editar')
@login_required
def propostas_editar(id):
    try:
        p = Proposta.query.get_or_404(id)
        
        # Atualizar campos
        p.cliente_id = int(request.form.get('cliente_id'))
        p.titulo = request.form.get('titulo')
        p.valor = float(request.form.get('valor', 0))
        p.prazo = request.form.get('prazo')
        p.observacoes = request.form.get('observacoes')
        
        # Adicionar campo status se existir no modelo
        if hasattr(p, 'status'):
            p.status = request.form.get('status', 'pendente')
        
        db.session.commit()
        flash('Proposta atualizada com sucesso!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Erro ao atualizar proposta.', 'error')
    
    return redirect(url_for('propostas.propostas_list'))


@bp.route('/propostas/deletar/<int:id>', methods=['POST'], endpoint='propostas_deletar')
@login_required
def propostas_deletar(id):
    try:
        p = Proposta.query.get_or_404(id)
        db.session.delete(p)
        db.session.commit()
        flash('Proposta deletada com sucesso!', 'success')
    except Exception:
        db.session.rollback()
        flash('Erro ao deletar proposta.', 'error')
    return redirect(url_for('propostas.propostas_list'))


@bp.route('/propostas/exportar/<int:id>', endpoint='propostas_exportar')
@login_required
def propostas_exportar(id):
    # Importações lazy para evitar falha de inicialização quando reportlab não estiver instalado
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.lib.units import mm
        from reportlab.lib.utils import ImageReader
    except Exception:
        flash('Recurso de exportação em PDF indisponível. Instale a dependência reportlab.', 'error')
        return redirect(url_for('propostas.propostas_list'))
    p = Proposta.query.get_or_404(id)
    c = Cliente.query.get(p.cliente_id)
    cliente_nome = c.nome if c else f"Cliente #{p.cliente_id}"
    lang = request.args.get('lang') or request.cookies.get('lang') or session.get('lang') or 'pt'
    moeda = currency_for_lang(lang)
    moeda_simbolo = currency_symbol(moeda)

    os.makedirs('exports', exist_ok=True)
    pdf_path = os.path.join('exports', f'proposta_{id}.pdf')

    cnv = canvas.Canvas(pdf_path, pagesize=A4)
    width, height = A4

    logo_path = os.path.join('static', 'logo.png')
    y = height - 20*mm
    if os.path.exists(logo_path):
        try:
            img = ImageReader(logo_path)
            cnv.drawImage(img, 15*mm, y - 20*mm, 20*mm, 20*mm, preserveAspectRatio=True, mask='auto')
        except Exception:
            pass

    cnv.setFont('Helvetica-Bold', 20)
    cnv.drawString(40*mm, y - 5*mm, 'Proposta')

    cnv.setFont('Helvetica', 11)
    y2 = y - 30*mm
    cnv.drawString(20*mm, y2, f'Cliente: {cliente_nome}')
    y2 -= 7*mm
    cnv.drawString(20*mm, y2, f'Título: {p.titulo}')
    y2 -= 7*mm
    cnv.drawString(20*mm, y2, f'Valor: {moeda_simbolo} {p.valor:.2f}')
    y2 -= 7*mm
    if p.prazo:
        cnv.drawString(20*mm, y2, f'Prazo: {p.prazo}')
        y2 -= 7*mm
    cnv.drawString(20*mm, y2, f'Data: {p.criado_em.strftime("%d/%m/%Y")}')
    y2 -= 10*mm

    cnv.setFont('Helvetica', 11)
    cnv.drawString(20*mm, y2, 'Observações:')
    y2 -= 7*mm
    if p.observacoes:
        for linha in str(p.observacoes).split('\n'):
            cnv.drawString(25*mm, y2, linha[:100])
            y2 -= 6*mm
            if y2 < 20*mm:
                cnv.showPage()
                y2 = height - 30*mm
    else:
        cnv.drawString(25*mm, y2, '-')
        y2 -= 6*mm

    cnv.setFont('Helvetica-Oblique', 10)
    cnv.drawString(20*mm, 15*mm, 'Assinado digitalmente')

    cnv.showPage()
    cnv.save()

    return send_file(pdf_path, as_attachment=True)


@bp.route('/propostas/aceitar', methods=['POST'], endpoint='propostas_aceitar')
@login_required
def propostas_aceitar():
    try:
        proposta_id = int(request.form.get('proposta_id'))
        servico_id = int(request.form.get('servico_id'))
        agenda_data = request.form.get('agenda_data')
        agenda_hora = request.form.get('agenda_hora')
        agenda_duracao = int(request.form.get('agenda_duracao', 0) or 0)
        agenda_status = request.form.get('agenda_status', 'pendente')
        agenda_observacoes = request.form.get('agenda_observacoes')

        pagamento_data = request.form.get('pagamento_data')
        pagamento_valor = request.form.get('pagamento_valor')
        pagamento_status = request.form.get('pagamento_status', 'pendente')
        forma_pagamento = request.form.get('forma_pagamento')
        pagamento_descricao = request.form.get('pagamento_descricao')

        p = Proposta.query.get_or_404(proposta_id)
        if hasattr(p, 'status') and p.status == 'aprovada':
            flash('Proposta já aprovada anteriormente.', 'info')
            return redirect(url_for('propostas.propostas_list'))
        cliente = Cliente.query.get_or_404(p.cliente_id)

        # Atualizar status do cliente para ativo
        cliente.status_crm = 'ativo'

        # Marcar proposta como aprovada
        if hasattr(p, 'status'):
            p.status = 'aprovada'

        # Criar agenda
        inicio = None
        fim = None
        if agenda_data and agenda_hora:
            try:
                from datetime import datetime, timedelta
                inicio = datetime.strptime(f"{agenda_data} {agenda_hora}", '%Y-%m-%d %H:%M')
                if agenda_duracao and agenda_duracao > 0:
                    fim = inicio + timedelta(minutes=agenda_duracao)
            except Exception:
                pass

        if inicio is not None:
            ag = Agenda(
                cliente_id=cliente.id,
                servico_id=servico_id,
                inicio=inicio,
                fim=fim,
                status=agenda_status,
                observacoes=agenda_observacoes
            )
            db.session.add(ag)

        # Criar lançamento financeiro
        try:
            from datetime import datetime as dt
            data_pag = dt.strptime(pagamento_data, '%Y-%m-%d').date() if pagamento_data else None
        except Exception:
            data_pag = None

        try:
            valor_float = float((pagamento_valor or '0').replace(',', '.'))
        except Exception:
            valor_float = 0.0

        if data_pag and valor_float > 0:
            lanc = Lancamento(
                cliente_id=cliente.id,
                data=data_pag,
                valor=valor_float,
                status=pagamento_status,
                forma_pagamento=forma_pagamento,
                descricao=pagamento_descricao or f"Proposta #{p.id} - {p.titulo}"
            )
            db.session.add(lanc)

        db.session.commit()
        link_prop = url_for('propostas.propostas_list')
        extra = []
        if inicio is not None:
            extra.append(f"<a class='text-white text-decoration-underline' href='{url_for('agenda_bp.agenda')}#compromissos'>agenda</a>")
        if (data_pag and valor_float>0):
            extra.append(f"<a class='text-white text-decoration-underline' href='{url_for('financeiro.financeiro')}'>financeiro</a>")
        extra_txt = (" — " + ", ".join(extra)) if extra else ""
        flash(f"Proposta #{p.id} aceita. Cliente marcado como ativo{extra_txt}.", 'success')
    except Exception as e:
        db.session.rollback()
        flash('Erro ao aceitar proposta. Verifique os dados.', 'error')

    return redirect(url_for('propostas.propostas_list'))


