import os
import types
import pytest

from app_core import create_app
from models import db, User, Cliente, Proposta
from werkzeug.security import generate_password_hash


@pytest.fixture(scope="module")
def app():
    os.environ['FLASK_ENV'] = 'test'
    app = create_app()
    app.config.update(TESTING=True)
    with app.app_context():
        db.drop_all()
        db.create_all()
        user = User(
            nome='Tester',
            email='tester3@example.com',
            senha_hash=generate_password_hash('secret'),
            profissao='QA',
            moeda='BRL'
        )
        db.session.add(user)
        c = Cliente(nome='Cliente PDF', email='pdf@example.com', telefone='11911112222', status_crm='ativo')
        db.session.add(c)
        db.session.flush()
        p = Proposta(cliente_id=c.id, titulo='PDF Test', valor=123.45, prazo='10 dias', observacoes='Obs')
        db.session.add(p)
        db.session.commit()
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth_client(client):
    resp = client.post('/auth/login', data={'email': 'tester3@example.com', 'senha': 'secret'}, follow_redirects=False)
    assert resp.status_code in (302, 303)
    return client


def test_propostas_exportar_pdf_with_mock(auth_client, monkeypatch):
    # Mockar reportlab para não depender da lib real
    fake_canvas_calls = {"saved": False}

    class FakeCanvas:
        def __init__(self, *args, **kwargs):
            pass
        def setFont(self, *args, **kwargs):
            pass
        def drawString(self, *args, **kwargs):
            pass
        def drawImage(self, *args, **kwargs):
            pass
        def showPage(self):
            pass
        def save(self):
            fake_canvas_calls["saved"] = True

    fake_reportlab = types.SimpleNamespace(
        lib=types.SimpleNamespace(pagesizes=types.SimpleNamespace(A4=(595.27, 841.89)), units=types.SimpleNamespace(mm=2.8346), utils=types.SimpleNamespace(ImageReader=lambda x: x)),
        pdfgen=types.SimpleNamespace(canvas=types.SimpleNamespace(Canvas=FakeCanvas)),
    )

    # Injetar no namespace usado pela view
    import builtins
    def fake_import(name, *args, **kwargs):
        if name.startswith('reportlab'):
            return fake_reportlab
        return original_import(name, *args, **kwargs)

    original_import = builtins.__import__
    monkeypatch.setattr(builtins, '__import__', fake_import)

    # Obter id da proposta
    with auth_client.application.app_context():
        p = Proposta.query.filter_by(titulo='PDF Test').first()
        pid = p.id

    r = auth_client.get(f'/propostas/exportar/{pid}')
    assert r.status_code == 200
    # Deve retornar bytes de um arquivo; como mockamos, pelo menos esperamos que passou pelo fluxo e chamou save
    assert fake_canvas_calls["saved"] is True


