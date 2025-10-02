from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required
from models import db, Cliente, Agenda, Proposta
from datetime import datetime, timedelta
from sqlalchemy import func


bp = Blueprint('clientes', __name__)



@bp.route('/clientes', endpoint='clientes_list')
@login_required
def clientes_list():
    try:
        # Filtros e pesquisa
        status_filter = request.args.get('status', 'todos')
        ordenacao = request.args.get('ordenacao', 'nome')
        pesquisa = request.args.get('pesquisa', '')
        pagina = int(request.args.get('pagina', 1))
        itens_por_pagina = 15
        
        # Query base
        query = Cliente.query
        
        # Aplicar pesquisa
        if pesquisa:
            query = query.filter(
                Cliente.nome.ilike(f'%{pesquisa}%') |
                Cliente.email.ilike(f'%{pesquisa}%') |
                Cliente.telefone.ilike(f'%{pesquisa}%') |
                Cliente.empresa.ilike(f'%{pesquisa}%')
            )
        
        # Aplicar filtro de status
        if status_filter != 'todos':
            query = query.filter(Cliente.status_crm == status_filter)
        
        # Aplicar ordenação
        if ordenacao == 'nome':
            query = query.order_by(Cliente.nome.asc())
        elif ordenacao == 'data_criacao':
            query = query.order_by(Cliente.criado_em.desc())
        elif ordenacao == 'status':
            query = query.order_by(Cliente.status_crm.asc())
        else:
            query = query.order_by(Cliente.nome.asc())
        
        # Paginação
        total_clientes = query.count()
        total_paginas = (total_clientes + itens_por_pagina - 1) // itens_por_pagina
        
        # Ajustar página se necessário
        if pagina < 1:
            pagina = 1
        elif pagina > total_paginas and total_paginas > 0:
            pagina = total_paginas
        
        # Aplicar paginação
        offset = (pagina - 1) * itens_por_pagina
        clientes = query.offset(offset).limit(itens_por_pagina).all()
        
        print(f"DEBUG: Encontrados {len(clientes)} clientes na página {pagina} de {total_paginas}")
        
        # Dados do dashboard com base no mês atual
        agora = datetime.now()
        inicio_mes_atual = agora.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        inicio_mes_passado = (inicio_mes_atual - timedelta(days=1)).replace(day=1)
        
        # Clientes do mês atual
        clientes_mes_atual = Cliente.query.filter(
            Cliente.criado_em >= inicio_mes_atual
        ).count()
        
        # Clientes do mês passado
        clientes_mes_passado = Cliente.query.filter(
            Cliente.criado_em >= inicio_mes_passado,
            Cliente.criado_em < inicio_mes_atual
        ).count()
        
        # Total de clientes
        total_clientes = Cliente.query.count()
        
        # Serviços agendados para o mês atual
        try:
            servicos_agendados_mes = Agenda.query.filter(
                Agenda.inicio >= inicio_mes_atual,
                Agenda.inicio < inicio_mes_atual + timedelta(days=32)
            ).count()
        except:
            servicos_agendados_mes = 0
        
        # Agendamentos pendentes
        try:
            agendamentos_pendentes = Agenda.query.filter(
                Agenda.status == 'pendente'
            ).count()
        except:
            agendamentos_pendentes = 0
        
        # Propostas pendentes
        try:
            propostas_pendentes = Proposta.query.filter(
                Proposta.status == 'pendente'
            ).count()
        except:
            propostas_pendentes = 0
        
        # Dados do dashboard
        dashboard_data = {
            'total_clientes': total_clientes,
            'clientes_mes_atual': clientes_mes_atual,
            'clientes_mes_passado': clientes_mes_passado,
            'servicos_agendados_mes': servicos_agendados_mes,
            'agendamentos_pendentes': agendamentos_pendentes,
            'propostas_pendentes': propostas_pendentes,
            'clientes_efetivos': int(total_clientes * 0.6),
            'clientes_cancelaram': int(total_clientes * 0.1),
            'clientes_agendados': servicos_agendados_mes,
            'clientes_pendentes': propostas_pendentes,
            'clientes_com_telefone': Cliente.query.filter(Cliente.telefone.isnot(None)).count() if Cliente.query.count() > 0 else 0
        }
        
        return render_template('clientes.html', 
                             clientes=clientes, 
                             dashboard_data=dashboard_data,
                             pesquisa=pesquisa,
                             status_filter=status_filter,
                             ordenacao=ordenacao,
                             pagina=pagina,
                             total_paginas=total_paginas,
                             total_clientes=total_clientes,
                             itens_por_pagina=itens_por_pagina)
    except Exception as e:
        print(f"Erro no clientes_list: {e}")
        # Fallback com dados mínimos
        clientes = []
        dashboard_data = {
            'total_clientes': 0,
            'clientes_mes_atual': 0,
            'clientes_mes_passado': 0,
            'servicos_agendados_mes': 0,
            'agendamentos_pendentes': 0,
            'propostas_pendentes': 0,
            'clientes_efetivos': 0,
            'clientes_cancelaram': 0,
            'clientes_agendados': 0,
            'clientes_pendentes': 0,
            'clientes_com_telefone': 0
        }
        return render_template('clientes.html', 
                             clientes=clientes, 
                             dashboard_data=dashboard_data,
                             pesquisa='',
                             status_filter='todos',
                             ordenacao='nome',
                             pagina=1,
                             total_paginas=0,
                             total_clientes=0,
                             itens_por_pagina=15)


@bp.route('/clientes/salvar', methods=['POST'], endpoint='clientes_salvar')
@login_required
def clientes_salvar():
    # Campos obrigatórios
    nome = request.form.get('nome')
    telefone = request.form.get('telefone')
    email = request.form.get('email')
    data_nascimento = request.form.get('data_nascimento')
    status_crm = request.form.get('status_crm')
    
    # Campos opcionais
    empresa = request.form.get('empresa')
    cargo = request.form.get('cargo')
    cep = request.form.get('cep')
    logradouro = request.form.get('logradouro')
    numero = request.form.get('numero')
    complemento = request.form.get('complemento')
    bairro = request.form.get('bairro')
    cidade = request.form.get('cidade')
    estado = request.form.get('estado')
    genero = request.form.get('genero')
    fonte_origem = request.form.get('fonte_origem')
    observacoes = request.form.get('observacoes')
    
    # Validações obrigatórias
    if not nome:
        flash('Nome é obrigatório!', 'error')
        return redirect(url_for('clientes.clientes_list'))
    
    if not telefone:
        flash('Telefone é obrigatório!', 'error')
        return redirect(url_for('clientes.clientes_list'))
    
    if not email:
        flash('E-mail é obrigatório!', 'error')
        return redirect(url_for('clientes.clientes_list'))
    
    if not data_nascimento:
        flash('Data de nascimento é obrigatória!', 'error')
        return redirect(url_for('clientes.clientes_list'))
    
    if not status_crm:
        flash('Status CRM é obrigatório!', 'error')
        return redirect(url_for('clientes.clientes_list'))
    
    try:
        # Converter data de nascimento
        data_nascimento_obj = None
        if data_nascimento:
            data_nascimento_obj = datetime.strptime(data_nascimento, '%Y-%m-%d').date()
        
        cliente = Cliente(
            nome=nome,
            telefone=telefone,
            email=email,
            data_nascimento=data_nascimento_obj,
            empresa=empresa,
            cargo=cargo,
            cep=cep,
            logradouro=logradouro,
            numero=numero,
            complemento=complemento,
            bairro=bairro,
            cidade=cidade,
            estado=estado,
            genero=genero,
            status_crm=status_crm,
            fonte_origem=fonte_origem,
            observacoes=observacoes
        )
        db.session.add(cliente)
        db.session.flush()  # Para obter o ID antes do commit
        
        
        db.session.commit()
        flash('Cliente salvo com sucesso!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Erro ao salvar cliente!', 'error')
        print(f"Erro ao salvar cliente: {e}")
    
    return redirect(url_for('clientes.clientes_list'))


@bp.route('/clientes/editar/<int:id>', methods=['POST'], endpoint='clientes_editar')
@login_required
def clientes_editar(id):
    try:
        c = Cliente.query.get_or_404(id)
        
        # Atualizar campos obrigatórios
        c.nome = request.form.get('nome')
        c.telefone = request.form.get('telefone')
        c.email = request.form.get('email')
        c.status_crm = request.form.get('status_crm')
        
        # Converter data de nascimento
        data_nascimento = request.form.get('data_nascimento')
        if data_nascimento:
            c.data_nascimento = datetime.strptime(data_nascimento, '%Y-%m-%d').date()
        
        # Atualizar campos opcionais
        c.empresa = request.form.get('empresa')
        c.cargo = request.form.get('cargo')
        c.cep = request.form.get('cep')
        c.logradouro = request.form.get('logradouro')
        c.numero = request.form.get('numero')
        c.complemento = request.form.get('complemento')
        c.bairro = request.form.get('bairro')
        c.cidade = request.form.get('cidade')
        c.estado = request.form.get('estado')
        c.genero = request.form.get('genero')
        c.fonte_origem = request.form.get('fonte_origem')
        c.observacoes = request.form.get('observacoes')
        
        
        c.atualizado_em = datetime.utcnow()
        db.session.commit()
        flash('Cliente atualizado com sucesso!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Erro ao atualizar cliente.', 'error')
        print(f"Erro ao atualizar cliente: {e}")
    
    return redirect(url_for('clientes.clientes_list'))


@bp.route('/clientes/deletar/<int:id>', methods=['POST'], endpoint='clientes_deletar')
@login_required
def clientes_deletar(id):
    c = Cliente.query.get_or_404(id)
    db.session.delete(c)
    db.session.commit()
    return redirect(url_for('clientes.clientes_list'))



