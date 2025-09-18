# app.py
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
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

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'sua-chave-secreta-super-segura'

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
    
    # Símbolo da moeda baseado no usuário
    moeda_simbolo = "R$" if current_user.moeda == "BRL" else "€"
    
    return render_template('dashboard.html', 
                         user=current_user,
                         clientes_ativos=clientes_ativos,
                         sessoes_hoje=sessoes_hoje,
                         faturamento_mes=faturamento_mes,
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
    clientes = Cliente.query.order_by(Cliente.id.desc()).all()
    return render_template('clientes.html', clientes=clientes)

@app.route('/clientes/salvar', methods=['POST'])
@login_required
def clientes_salvar():
    nome = request.form.get('nome')
    telefone = request.form.get('telefone')
    email = request.form.get('email')
    observacoes = request.form.get('observacoes')
    if nome:
        novo = Cliente(nome=nome, telefone=telefone, email=email, observacoes=observacoes)
        db.session.add(novo)
        db.session.commit()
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

