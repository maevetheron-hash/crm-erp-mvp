# app.py
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file, current_app
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
import re
from sqlalchemy import func
from models import db, Cliente, Servico, User, Agenda, Lancamento, Proposta
import os
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from app_core.i18n import translate
from app_core.filters import money

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'sua-chave-secreta-super-segura'

# Configurações para upload de arquivos

# Liga o db ao app
db.init_app(app)

# Configurar LoginManager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth_login'
login_manager.login_message = 'Você precisa fazer login para acessar esta página.'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Garante que as tabelas existem
with app.app_context():
    db.create_all()

# Adicionar função de tradução, money e variáveis globais ao contexto do template
@app.context_processor
def inject_translate():
    return dict(_=translate, money=money, moeda='BRL', locale='pt_BR')

# Timezone local (fallback seguro se não existir no sistema)
try:
    LOCAL_TZ = ZoneInfo("America/Sao_Paulo")
except Exception:
    LOCAL_TZ = None

@app.route('/')
def index():
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
@login_required
def dashboard():
    tz = LOCAL_TZ
    hoje = datetime.now(tz).date() if tz else date.today()
    
    # Contar clientes ativos
    try:
        clientes_ativos = Cliente.query.count()
    except:
        clientes_ativos = 0
    
    # Contar sessões hoje
    try:
        # Filtrar agenda por data de hoje
        sessoes_hoje = Agenda.query.filter(
            func.date(Agenda.inicio) == hoje
        ).count()
    except:
        sessoes_hoje = 0
    
    # Faturamento do mês atual
    try:
        faturamento_mes = db.session.query(func.sum(Lancamento.valor)).filter(
            Lancamento.status == 'pago',
            func.extract('month', Lancamento.data) == hoje.month,
            func.extract('year', Lancamento.data) == hoje.year
        ).scalar() or 0.0
    except:
        faturamento_mes = 0.0
    
    # Faturamento do mês anterior para calcular variação
    try:
        mes_anterior = hoje.month - 1 if hoje.month > 1 else 12
        ano_anterior = hoje.year if hoje.month > 1 else hoje.year - 1
        
        faturamento_mes_anterior = db.session.query(func.sum(Lancamento.valor)).filter(
            Lancamento.status == 'pago',
            func.extract('month', Lancamento.data) == mes_anterior,
            func.extract('year', Lancamento.data) == ano_anterior
        ).scalar() or 0.0
        
        # Calcular variação percentual
        if faturamento_mes_anterior > 0:
            variacao_receita = ((faturamento_mes - faturamento_mes_anterior) / faturamento_mes_anterior) * 100
        else:
            variacao_receita = 0.0 if faturamento_mes == 0 else 100.0
    except:
        variacao_receita = 0.0
    
    # Próximo agendamento
    try:
        proximo_agendamento = Agenda.query.filter(
            Agenda.inicio > datetime.now(),
            Agenda.status.in_(['pendente', 'confirmado'])
        ).order_by(Agenda.inicio.asc()).first()
    except:
        proximo_agendamento = None
    
    # Sessões do mês atual
    try:
        inicio_mes = hoje.replace(day=1)
        if hoje.month == 12:
            fim_mes = hoje.replace(year=hoje.year + 1, month=1, day=1) - timedelta(days=1)
        else:
            fim_mes = hoje.replace(month=hoje.month + 1, day=1) - timedelta(days=1)
        
        total_sessoes_mes = Agenda.query.filter(
            Agenda.inicio >= inicio_mes,
            Agenda.inicio <= fim_mes
        ).count()
        
        sessoes_realizadas_mes = Agenda.query.filter(
            Agenda.inicio >= inicio_mes,
            Agenda.inicio <= fim_mes,
            Agenda.status == 'realizado'
        ).count()
    except:
        total_sessoes_mes = 0
        sessoes_realizadas_mes = 0
    
    # Dados de satisfação (simulados por enquanto)
    satisfacao = {
        'excelente': 45,
        'bom': 35,
        'medio': 15,
        'ruim': 5
    }
    
    # Projetos ativos (simulados por enquanto)
    projetos_ativos = {
        'Em Andamento': 12,
        'Finalizados': 8,
        'Pendentes': 3,
        'Cancelados': 1
    }
    
    # Símbolo da moeda baseado no usuário
    moeda_simbolo = "R$" if current_user.moeda == "BRL" else "€"
    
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
                         moeda_simbolo=moeda_simbolo)

# --------- AUTENTICACAO ----------
@app.route('/auth/registrar', methods=['GET', 'POST'])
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
        
        # Verificar se email já existe
        if User.query.filter_by(email=email).first():
            flash('Este email já está cadastrado.', 'error')
            return render_template('auth_registrar.html')
        
        # Criar novo usuário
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
        return redirect(url_for('auth_login'))
    
    return render_template('auth_registrar.html')

@app.route('/auth/login', methods=['GET', 'POST'])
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
            return redirect(url_for('dashboard'))
        else:
            flash('Email ou senha incorretos.', 'error')
    
    return render_template('auth_login.html')

@app.route('/auth/logout')
@login_required
def auth_logout():
    logout_user()
    flash('Você foi desconectado.', 'success')
    return redirect(url_for('auth_login'))

# --------- CLIENTES ----------
@app.route('/clientes')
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
            try:
                query = query.order_by(Cliente.criado_em.desc())
            except:
                query = query.order_by(Cliente.id.desc())
        elif ordenacao == 'status':
            query = query.order_by(Cliente.status_crm.asc())
        else:
            query = query.order_by(Cliente.nome.asc())
        
        # Paginação
        try:
            total_clientes = query.count()
        except Exception as e:
            print(f"Erro no count: {e}")
            # Fallback: contar sem problemas de coluna
            query_simple = Cliente.query
            if pesquisa:
                query_simple = query_simple.filter(
                    Cliente.nome.ilike(f'%{pesquisa}%') |
                    Cliente.email.ilike(f'%{pesquisa}%') |
                    Cliente.telefone.ilike(f'%{pesquisa}%') |
                    Cliente.empresa.ilike(f'%{pesquisa}%')
                )
            if status_filter != 'todos':
                query_simple = query_simple.filter(Cliente.status_crm == status_filter)
            total_clientes = query_simple.count()
        
        total_paginas = (total_clientes + itens_por_pagina - 1) // itens_por_pagina
        
        # Ajustar página se necessário
        if pagina < 1:
            pagina = 1
        elif pagina > total_paginas and total_paginas > 0:
            pagina = total_paginas
        
        # Aplicar paginação
        offset = (pagina - 1) * itens_por_pagina
        try:
            clientes = query.offset(offset).limit(itens_por_pagina).all()
        except Exception as e:
            print(f"Erro na query principal: {e}")
            # Fallback: query simples sem problemas de coluna
            query_simple = Cliente.query
            if pesquisa:
                query_simple = query_simple.filter(
                    Cliente.nome.ilike(f'%{pesquisa}%') |
                    Cliente.email.ilike(f'%{pesquisa}%') |
                    Cliente.telefone.ilike(f'%{pesquisa}%') |
                    Cliente.empresa.ilike(f'%{pesquisa}%')
                )
            if status_filter != 'todos':
                query_simple = query_simple.filter(Cliente.status_crm == status_filter)
            
            # Aplicar ordenação
            if ordenacao == 'nome':
                query_simple = query_simple.order_by(Cliente.nome.asc())
            elif ordenacao == 'data_criacao':
                try:
                    query_simple = query_simple.order_by(Cliente.criado_em.desc())
                except:
                    query_simple = query_simple.order_by(Cliente.id.desc())
            elif ordenacao == 'status':
                query_simple = query_simple.order_by(Cliente.status_crm.asc())
            else:
                query_simple = query_simple.order_by(Cliente.nome.asc())
            
            clientes = query_simple.offset(offset).limit(itens_por_pagina).all()
        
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
        
        # Nome do mês atual
        current_month_name = agora.strftime('%B')
        
        return render_template('clientes.html', 
                             clientes=clientes, 
                             dashboard_data=dashboard_data,
                             current_month_name=current_month_name,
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
                             current_month_name='Janeiro',
                             pesquisa='',
                             status_filter='todos',
                             ordenacao='nome',
                             pagina=1,
                             total_paginas=0,
                             total_clientes=0,
                             itens_por_pagina=15)

@app.route('/clientes/salvar', methods=['POST'])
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
        return redirect(url_for('clientes_list'))
    
    if not telefone:
        flash('Telefone é obrigatório!', 'error')
        return redirect(url_for('clientes_list'))
    
    if not email:
        flash('E-mail é obrigatório!', 'error')
        return redirect(url_for('clientes_list'))
    
    if not data_nascimento:
        flash('Data de nascimento é obrigatória!', 'error')
        return redirect(url_for('clientes_list'))
    
    if not status_crm:
        flash('Status CRM é obrigatório!', 'error')
        return redirect(url_for('clientes_list'))
    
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
    
    return redirect(url_for('clientes_list'))

@app.route('/clientes/editar/<int:id>', methods=['POST'])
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
    
    return redirect(url_for('clientes_list'))

@app.route('/clientes/deletar/<int:id>', methods=['POST'])
@login_required
def clientes_deletar(id):
    c = Cliente.query.get_or_404(id)
    db.session.delete(c)
    db.session.commit()
    return redirect(url_for('clientes_list'))

# --------- SERVICOS ----------
@app.route('/servicos')
@login_required
def servicos_list():
    servicos = Servico.query.order_by(Servico.id.desc()).all()
    return render_template('servicos.html', servicos=servicos)

@app.route('/servicos/salvar', methods=['POST'])
@login_required
def servicos_salvar():
    nome = request.form.get('nome')
    preco = request.form.get('preco')
    descricao = request.form.get('descricao')
    if nome and preco:
        novo = Servico(nome=nome, preco=float(preco), descricao=descricao)
        db.session.add(novo)
        db.session.commit()
    return redirect(url_for('servicos_list'))

@app.route('/servicos/deletar/<int:id>', methods=['POST'])
@login_required
def servicos_deletar(id):
    s = Servico.query.get_or_404(id)
    db.session.delete(s)
    db.session.commit()
    return redirect(url_for('servicos_list'))

# --------- AGENDA ----------
@app.route('/agenda')
@login_required
def agenda():
    clientes = Cliente.query.order_by(Cliente.nome).all()
    try:
        servicos = Servico.query.order_by(Servico.nome).all()
    except:
        servicos = []
    eventos = Agenda.query.order_by(Agenda.inicio.desc()).all()
    
    # Preparar eventos detalhados para a tabela
    eventos_detalhados = []
    for evento in eventos:
        # Buscar cliente
        cliente = Cliente.query.get(evento.cliente_id)
        cliente_nome = cliente.nome if cliente else f"Cliente #{evento.cliente_id}"
        cliente_email = cliente.email if cliente else None
        
        # Limpar telefone (somente dígitos)
        cliente_telefone_so_numeros = None
        if cliente and cliente.telefone:
            cliente_telefone_so_numeros = re.sub(r'[^0-9]', '', cliente.telefone)
        
        # Buscar serviço
        try:
            servico = Servico.query.get(evento.servico_id)
            servico_nome = servico.nome if servico else f"Serviço #{evento.servico_id}"
        except:
            servico_nome = f"Serviço #{evento.servico_id}"
        
        # Formatear data/hora (timezone America/Sao_Paulo)
        data_hora_formatada = evento.inicio.strftime('%d/%m/%Y %H:%M')
        
        # Montar objeto detalhado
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
    
    return render_template('agenda.html', 
                         clientes=clientes, 
                         servicos=servicos, 
                         eventos=eventos, 
                         eventos_detalhados=eventos_detalhados)

@app.route('/agenda/salvar', methods=['POST'])
@login_required
def agenda_salvar():
    cliente_id = request.form.get('cliente_id')
    servico_id = request.form.get('servico_id')
    data = request.form.get('data')  # YYYY-MM-DD
    hora = request.form.get('hora')  # HH:MM
    duracao_min = request.form.get('duracao_min', 0)
    status = request.form.get('status', 'pendente')
    observacoes = request.form.get('observacoes')
    
    if not cliente_id or not servico_id or not data or not hora:
        flash('Todos os campos obrigatórios devem ser preenchidos.', 'error')
        return redirect(url_for('agenda'))
    
    try:
        # Combinar data e hora para criar datetime de início
        data_hora_str = f"{data} {hora}"
        inicio = datetime.strptime(data_hora_str, '%Y-%m-%d %H:%M')
        
        # Calcular fim se duracao_min > 0
        fim = None
        if duracao_min and int(duracao_min) > 0:
            fim = inicio + timedelta(minutes=int(duracao_min))
        
        # Criar agendamento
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
        
        flash('Agendamento criado com sucesso!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Erro ao criar agendamento. Verifique os dados informados.', 'error')
    
    return redirect(url_for('agenda'))

@app.route('/agenda/deletar/<int:id>', methods=['POST'])
@login_required
def agenda_deletar(id):
    try:
        agendamento = Agenda.query.get_or_404(id)
        db.session.delete(agendamento)
        db.session.commit()
        flash('Agendamento deletado com sucesso!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Erro ao deletar agendamento.', 'error')
    
    return redirect(url_for('agenda'))

@app.route('/api/agenda')
@login_required
def api_agenda():
    eventos = Agenda.query.all()
    resultado = []
    
    for evento in eventos:
        # Buscar nome do cliente
        try:
            cliente = Cliente.query.get(evento.cliente_id)
            nome_cliente = cliente.nome if cliente else f"Cliente #{evento.cliente_id}"
        except:
            nome_cliente = f"Cliente #{evento.cliente_id}"
        
        # Buscar nome do serviço
        try:
            servico = Servico.query.get(evento.servico_id)
            nome_servico = servico.nome if servico else f"Serviço #{evento.servico_id}"
        except:
            nome_servico = f"Serviço #{evento.servico_id}"
        
        # Montar evento para FullCalendar
        evento_calendar = {
            "id": evento.id,
            "title": f"{nome_cliente} - {nome_servico}",
            "start": evento.inicio.isoformat(),
            "end": evento.fim.isoformat() if evento.fim else None,
            "extendedProps": {
                "status": evento.status,
                "observacoes": evento.observacoes
            }
        }
        resultado.append(evento_calendar)
    
    return jsonify(resultado)

# --------- FINANCEIRO ----------
@app.route('/financeiro')
@login_required
def financeiro():
    clientes = Cliente.query.order_by(Cliente.nome).all()
    lancamentos = Lancamento.query.order_by(Lancamento.data.desc(), Lancamento.id.desc()).all()
    
    # Calcular totais do mês atual
    hoje = date.today()
    inicio_mes = date(hoje.year, hoje.month, 1)
    if hoje.month == 12:
        fim_mes = date(hoje.year + 1, 1, 1) - timedelta(days=1)
    else:
        fim_mes = date(hoje.year, hoje.month + 1, 1) - timedelta(days=1)
    
    # Filtrar lançamentos do mês atual
    lancamentos_mes = Lancamento.query.filter(
        Lancamento.data >= inicio_mes,
        Lancamento.data <= fim_mes
    ).all()
    
    # Calcular totais
    total_pago_mes = sum(l.valor for l in lancamentos_mes if l.status == 'pago')
    total_pendente_mes = sum(l.valor for l in lancamentos_mes if l.status == 'pendente')
    
    # Símbolo da moeda baseado no usuário
    moeda_simbolo = "R$" if current_user.moeda == "BRL" else "€"
    
    return render_template('financeiro.html', 
                         clientes=clientes,
                         lancamentos=lancamentos,
                         total_pago_mes=total_pago_mes,
                         total_pendente_mes=total_pendente_mes,
                         moeda_simbolo=moeda_simbolo)

@app.route('/financeiro/salvar', methods=['POST'])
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
        return redirect(url_for('financeiro'))
    
    try:
        # Converter data string para date
        data_obj = datetime.strptime(data_str, '%Y-%m-%d').date()
        
        # Converter valor string para float com segurança
        valor_float = float(valor_str.replace(',', '.'))
        
        # Criar lançamento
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
        
        flash('Lançamento criado com sucesso!', 'success')
    except ValueError as e:
        flash('Erro nos dados fornecidos. Verifique data e valor.', 'error')
    except Exception as e:
        db.session.rollback()
        flash('Erro ao criar lançamento.', 'error')
    
    return redirect(url_for('financeiro'))

@app.route('/financeiro/deletar/<int:id>', methods=['POST'])
@login_required
def financeiro_deletar(id):
    try:
        lancamento = Lancamento.query.get_or_404(id)
        db.session.delete(lancamento)
        db.session.commit()
        flash('Lançamento deletado com sucesso!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Erro ao deletar lançamento.', 'error')
    
    return redirect(url_for('financeiro'))

@app.route('/api/financeiro/mensal')
@login_required
def api_financeiro_mensal():
    # Obter mês atual
    hoje = date.today()
    inicio_mes = date(hoje.year, hoje.month, 1)
    if hoje.month == 12:
        fim_mes = date(hoje.year + 1, 1, 1) - timedelta(days=1)
    else:
        fim_mes = date(hoje.year, hoje.month + 1, 1) - timedelta(days=1)
    
    # Buscar lançamentos pagos do mês atual
    lancamentos_pagos = Lancamento.query.filter(
        Lancamento.data >= inicio_mes,
        Lancamento.data <= fim_mes,
        Lancamento.status == 'pago'
    ).all()
    
    # Agrupar por dia e somar valores
    totais_por_dia = {}
    for lancamento in lancamentos_pagos:
        dia_str = lancamento.data.strftime('%Y-%m-%d')
        if dia_str not in totais_por_dia:
            totais_por_dia[dia_str] = 0.0
        totais_por_dia[dia_str] += lancamento.valor
    
    # Converter para lista de dicionários
    resultado = [
        {"dia": dia, "total": total}
        for dia, total in sorted(totais_por_dia.items())
    ]
    
    return jsonify(resultado)

# --------- PROPOSTAS ----------
@app.route('/propostas')
@login_required
def propostas_list():
    clientes = Cliente.query.order_by(Cliente.nome).all()
    propostas = Proposta.query.order_by(Proposta.criado_em.desc()).all()
    moeda_simbolo = "R$" if current_user.moeda == "BRL" else "€"
    return render_template('propostas.html', clientes=clientes, propostas=propostas, moeda_simbolo=moeda_simbolo)

@app.route('/propostas/salvar', methods=['POST'])
@login_required
def propostas_salvar():
    cliente_id = request.form.get('cliente_id')
    titulo = request.form.get('titulo')
    valor_str = request.form.get('valor')
    prazo = request.form.get('prazo')
    observacoes = request.form.get('observacoes')

    if not cliente_id or not titulo or not valor_str:
        flash('Cliente, título e valor são obrigatórios.', 'error')
        return redirect(url_for('propostas_list'))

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

    return redirect(url_for('propostas_list'))

@app.route('/propostas/deletar/<int:id>', methods=['POST'])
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
    return redirect(url_for('propostas_list'))

@app.route('/propostas/exportar/<int:id>')
@login_required
def propostas_exportar(id):
    p = Proposta.query.get_or_404(id)
    c = Cliente.query.get(p.cliente_id)
    cliente_nome = c.nome if c else f"Cliente #{p.cliente_id}"
    moeda_simbolo = "R$" if current_user.moeda == "BRL" else "€"

    os.makedirs('exports', exist_ok=True)
    pdf_path = os.path.join('exports', f'proposta_{id}.pdf')

    cnv = canvas.Canvas(pdf_path, pagesize=A4)
    width, height = A4

    # Cabeçalho com logotipo (opcional)
    logo_path = os.path.join('static', 'logo.png')
    y = height - 20*mm
    if os.path.exists(logo_path):
        try:
            img = ImageReader(logo_path)
            cnv.drawImage(img, 15*mm, y - 20*mm, 20*mm, 20*mm, preserveAspectRatio=True, mask='auto')
        except Exception:
            pass

    # Título
    cnv.setFont('Helvetica-Bold', 20)
    cnv.drawString(40*mm, y - 5*mm, 'Proposta')

    # Dados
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

    # Observações (quebra simples)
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

    # Rodapé
    cnv.setFont('Helvetica-Oblique', 10)
    cnv.drawString(20*mm, 15*mm, 'Assinado digitalmente')

    cnv.showPage()
    cnv.save()

    return send_file(pdf_path, as_attachment=True)
@app.route('/api/financeiro/semanal')
@login_required
def api_financeiro_semanal():
    tz = LOCAL_TZ
    hoje = datetime.now(tz).date() if tz else date.today()
    
    # Calcular as últimas 6 semanas (incluindo a atual)
    resultado = []
    
    for i in range(5, -1, -1):  # 5, 4, 3, 2, 1, 0 (6 semanas)
        # Calcular a segunda-feira da semana (i semanas atrás)
        dias_atras = i * 7 + hoje.weekday()  # hoje.weekday(): 0=segunda, 6=domingo
        segunda_feira = hoje - timedelta(days=dias_atras)
        domingo = segunda_feira + timedelta(days=6)
        
        # Label da semana no formato YYYY-Www
        ano, semana, _ = segunda_feira.isocalendar()
        semana_label = f"{ano}-W{semana:02d}"
        
        # Somar lançamentos pagos da semana
        try:
            total_semana = db.session.query(func.sum(Lancamento.valor)).filter(
                Lancamento.status == 'pago',
                Lancamento.data >= segunda_feira,
                Lancamento.data <= domingo
            ).scalar() or 0.0
        except:
            total_semana = 0.0
        
        resultado.append({
            "semana_label": semana_label,
            "total": total_semana
        })
    
    return jsonify(resultado)

if __name__ == '__main__':
    app.run(debug=True)

