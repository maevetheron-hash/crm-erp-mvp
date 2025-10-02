import pytest

from app_core import create_app


@pytest.fixture(scope="module")
def app():
    app = create_app()
    app.config.update(TESTING=True)
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def test_auth_login_page(client):
    resp = client.get('/auth/login')
    assert resp.status_code == 200


def test_redirect_root_to_dashboard_or_login(client):
    resp = client.get('/')
    # Sem login redireciona para login
    assert resp.status_code in (302, 301)


def test_blueprints_registered(client):
    # Rota pública do login
    assert client.get('/auth/login').status_code == 200
    # Rotas protegidas devem redirecionar sem login
    for path in ['/dashboard', '/clientes', '/servicos', '/agenda', '/financeiro', '/propostas']:
        r = client.get(path)
        assert r.status_code in (302, 301)
