import os
import pytest

from app_core import create_app
from models import db, User
from werkzeug.security import generate_password_hash


@pytest.fixture(scope="module")
def app():
    os.environ['FLASK_ENV'] = 'test'
    app = create_app()
    app.config.update(TESTING=True)
    with app.app_context():
        db.drop_all()
        db.create_all()
        if not User.query.filter_by(email='test@example.com').first():
            user = User(
                nome='Test User',
                email='test@example.com',
                senha_hash=generate_password_hash('password'),
                profissao='QA',
                moeda='BRL'
            )
            db.session.add(user)
            db.session.commit()
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth_client(client):
    resp = client.post('/auth/login', data={'email': 'test@example.com', 'senha': 'password'}, follow_redirects=False)
    assert resp.status_code in (302, 303)
    return client


def test_auth_login_page(client):
    resp = client.get('/auth/login')
    assert resp.status_code == 200


def test_login_success_redirects_to_dashboard(client):
    resp = client.post('/auth/login', data={'email': 'test@example.com', 'senha': 'password'}, follow_redirects=False)
    assert resp.status_code in (302, 303)
    assert '/dashboard' in (resp.headers.get('Location') or '')


def test_login_failure_shows_error(client):
    resp = client.post('/auth/login', data={'email': 'test@example.com', 'senha': 'wrong'}, follow_redirects=True)
    assert resp.status_code == 200
    assert b"Email ou senha incorretos." in resp.data


def test_logout_redirects_to_login(auth_client):
    resp = auth_client.get('/auth/logout', follow_redirects=False)
    assert resp.status_code in (302, 303)
    assert '/auth/login' in (resp.headers.get('Location') or '')


def test_redirect_root_to_dashboard_or_login(client):
    resp = client.get('/')
    assert resp.status_code in (302, 301)


def test_blueprints_registered(client):
    assert client.get('/auth/login').status_code == 200
    for path in ['/dashboard', '/clientes', '/servicos', '/agenda', '/financeiro', '/propostas']:
        r = client.get(path)
        assert r.status_code in (302, 301)


@pytest.mark.parametrize("path", ['/dashboard', '/clientes', '/servicos', '/agenda', '/financeiro', '/propostas'])
def test_protected_pages_authenticated_return_200(auth_client, path):
    r = auth_client.get(path)
    assert r.status_code == 200
