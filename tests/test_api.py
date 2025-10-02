import os
import pytest

from app_core import create_app
from models import db, User, Cliente, Servico, Agenda, Lancamento
from werkzeug.security import generate_password_hash
from datetime import datetime, date, timedelta


@pytest.fixture(scope="module")
def app():
    os.environ['FLASK_ENV'] = 'test'
    app = create_app()
    app.config.update(TESTING=True)
    with app.app_context():
        db.drop_all()
        db.create_all()
        # Usuário para autenticação
        user = User(
            nome='Tester',
            email='tester@example.com',
            senha_hash=generate_password_hash('secret'),
            profissao='QA',
            moeda='BRL'
        )
        db.session.add(user)
        # Dados para API
        c = Cliente(nome='Cliente A', email='a@example.com', telefone='(11) 99999-0000', status_crm='ativo')
        s = Servico(nome='Serviço X', preco=100.00, descricao='Desc')
        db.session.add_all([c, s])
        db.session.flush()
        ag = Agenda(
            cliente_id=c.id,
            servico_id=s.id,
            inicio=datetime.now(),
            fim=datetime.now() + timedelta(minutes=30),
            status='pendente',
            observacoes='Teste'
        )
        db.session.add(ag)
        l = Lancamento(
            cliente_id=c.id,
            data=date.today(),
            valor=150.0,
            status='pago',
            forma_pagamento='pix',
            descricao='Teste'
        )
        db.session.add(l)
        db.session.commit()
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth_client(client):
    resp = client.post('/auth/login', data={'email': 'tester@example.com', 'senha': 'secret'}, follow_redirects=False)
    assert resp.status_code in (302, 303)
    return client


def test_api_agenda_requires_auth(client):
    r = client.get('/api/agenda')
    assert r.status_code in (301, 302)


def test_api_agenda_ok_json(auth_client):
    r = auth_client.get('/api/agenda')
    assert r.status_code == 200
    data = r.get_json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert set(['id', 'title', 'start']).issubset(set(data[0].keys()))


def test_api_financeiro_mensal_requires_auth(client):
    r = client.get('/api/financeiro/mensal')
    assert r.status_code in (301, 302)


def test_api_financeiro_mensal_ok_json(auth_client):
    r = auth_client.get('/api/financeiro/mensal')
    assert r.status_code == 200
    data = r.get_json()
    assert isinstance(data, list)
    if data:
        assert set(['dia', 'total']).issubset(set(data[0].keys()))


def test_api_financeiro_semanal_ok_json(auth_client):
    r = auth_client.get('/api/financeiro/semanal')
    assert r.status_code == 200
    data = r.get_json()
    assert isinstance(data, list)
    if data:
        assert set(['semana_label', 'total']).issubset(set(data[0].keys()))


