from flask import Flask
from config import get_config
from models import db, User
from app_core.extensions import login_manager
from app_core.i18n import translate
from app_core.filters import money

# blueprints
from app_core.blueprints.auth import bp as auth_bp
from app_core.blueprints.main import bp as main_bp
from app_core.blueprints.clientes import bp as clientes_bp
from app_core.blueprints.financeiro import bp as financeiro_bp
from app_core.blueprints.servicos import bp as servicos_bp
from app_core.blueprints.agenda import bp as agenda_bp
from app_core.blueprints.propostas import bp as propostas_bp


def create_app():
    # aponta para as pastas raiz do projeto para templates/estaticos
    app = Flask(__name__, template_folder='../templates', static_folder='../static')

    # configurações básicas (SECRET_KEY, DB etc.)
    app.config.from_object(get_config())
    app.config.setdefault("BABEL_DEFAULT_LOCALE", "pt")
    app.config.setdefault("BABEL_DEFAULT_TIMEZONE", "America/Sao_Paulo")

    # extensões
    db.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # i18n - sistema simplificado

    # jinja globals/filters
    app.jinja_env.globals['money'] = money
    # Usa '_' com fallback para dicionário enquanto catálogos .po/.mo são preenchidos
    app.jinja_env.globals['_'] = translate
    app.jinja_env.globals['t'] = translate
    
    # Helpers simples para navegação
    def nav_url(endpoint: str, **kwargs):
        from flask import url_for
        try:
            return url_for(endpoint, **kwargs)
        except Exception:
            return '#'
    
    def nav_active(current_endpoint: str, *targets: str) -> bool:
        try:
            from flask import request
            return (request.endpoint == current_endpoint) or (request.endpoint in targets)
        except Exception:
            return False
    
    app.jinja_env.globals['nav_url'] = nav_url
    app.jinja_env.globals['nav_active'] = nav_active

    # registro de blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(clientes_bp)
    app.register_blueprint(financeiro_bp)
    app.register_blueprint(servicos_bp)
    app.register_blueprint(agenda_bp)
    app.register_blueprint(propostas_bp)

    # garante criação das tabelas
    with app.app_context():
        db.create_all()
        # Garantia de coluna 'status' em propostas (para bases antigas)
        try:
            from sqlalchemy import text
            result = db.session.execute(text("PRAGMA table_info(propostas)"))
            cols = [row[1] for row in result.fetchall()]
            if 'status' not in cols:
                db.session.execute(text("ALTER TABLE propostas ADD COLUMN status VARCHAR(20) DEFAULT 'pendente'"))
                db.session.commit()
        except Exception:
            db.session.rollback()

        # Migração de status antigos de clientes para novos valores
        try:
            from sqlalchemy import update
            # contato_inicial e potencial_cliente -> potencial
            db.session.execute(text("UPDATE clientes SET status_crm='potencial' WHERE status_crm IN ('contato_inicial','potencial_cliente')"))
            # cliente -> ativo
            db.session.execute(text("UPDATE clientes SET status_crm='ativo' WHERE status_crm='cliente'"))
            db.session.commit()
        except Exception:
            db.session.rollback()

    return app
