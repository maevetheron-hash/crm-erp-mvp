import os
import pytest

from app_core import create_app
from models import db, User, Cliente, Proposta, Servico
from werkzeug.security import generate_password_hash


@pytest.fixture(scope="module")
def app():
    os.environ['FLASK_ENV'] = 'test'
    app = create_app()
    app.config.update(TESTING=True)
    with app.app_context():
        db.drop_all()
        db.create_all()
        # Usuário
        user = User(
            nome='Tester',
            email='tester2@example.com',
            senha_hash=generate_password_hash('secret'),
            profissao='QA',
            moeda='BRL'
        )
        db.session.add(user)
        # Serviço base para propostas/agenda
        s = Servico(nome='Plano Básico', preco=200.00, descricao='Desc')
        db.session.add(s)
        db.session.commit()
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth_client(client):
    resp = client.post('/auth/login', data={'email': 'tester2@example.com', 'senha': 'secret'}, follow_redirects=False)
    assert resp.status_code in (302, 303)
    return client


def test_clientes_crud(auth_client):
    # Create
    resp = auth_client.post('/clientes/salvar', data={
        'nome': 'Cliente Z',
        'telefone': '11988887777',
        'email': 'z@example.com',
        'data_nascimento': '1990-01-01',
        'status_crm': 'ativo'
    }, follow_redirects=True)
    assert resp.status_code == 200

    # Read (list)
    resp = auth_client.get('/clientes')
    assert resp.status_code == 200
    assert b'Cliente Z' in resp.data

    # Update
    with auth_client.application.app_context():
        c = Cliente.query.filter_by(email='z@example.com').first()
        cid = c.id
    resp = auth_client.post(f'/clientes/editar/{cid}', data={
        'nome': 'Cliente Z Editado',
        'telefone': '11900000000',
        'email': 'z@example.com',
        'status_crm': 'ativo'
    }, follow_redirects=True)
    assert resp.status_code == 200
    resp = auth_client.get('/clientes')
    assert b'Cliente Z Editado' in resp.data

    # Delete
    resp = auth_client.post(f'/clientes/deletar/{cid}', follow_redirects=True)
    assert resp.status_code == 200
    resp = auth_client.get('/clientes')
    assert b'Cliente Z Editado' not in resp.data


def test_propostas_crud(auth_client):
    # Prepare a cliente
    resp = auth_client.post('/clientes/salvar', data={
        'nome': 'Cliente P',
        'telefone': '11933334444',
        'email': 'p@example.com',
        'data_nascimento': '1992-02-02',
        'status_crm': 'ativo'
    }, follow_redirects=True)
    assert resp.status_code == 200
    with auth_client.application.app_context():
        cliente = Cliente.query.filter_by(email='p@example.com').first()
        cliente_id = cliente.id

    # Create proposta
    resp = auth_client.post('/propostas/salvar', data={
        'cliente_id': str(cliente_id),
        'titulo': 'Projeto X',
        'valor': '5000',
        'prazo': '30 dias',
        'observacoes': 'Obs'
    }, follow_redirects=True)
    assert resp.status_code == 200

    # Read list
    resp = auth_client.get('/propostas')
    assert resp.status_code == 200
    assert b'Projeto X' in resp.data

    # Update proposta
    with auth_client.application.app_context():
        p = Proposta.query.filter_by(titulo='Projeto X').first()
        pid = p.id
    resp = auth_client.post(f'/propostas/editar/{pid}', data={
        'cliente_id': str(cliente_id),
        'titulo': 'Projeto X v2',
        'valor': '7500',
        'prazo': '45 dias',
        'observacoes': 'Rev'
    }, follow_redirects=True)
    assert resp.status_code == 200
    resp = auth_client.get('/propostas')
    assert b'Projeto X v2' in resp.data

    # Delete
    resp = auth_client.post(f'/propostas/deletar/{pid}', follow_redirects=True)
    assert resp.status_code == 200
    resp = auth_client.get('/propostas')
    assert b'Projeto X v2' not in resp.data


