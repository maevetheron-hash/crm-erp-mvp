from flask import Flask
from models import db, User
from app_core.extensions import login_manager
from config import get_config



@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def create_app():
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    app.config.from_object(get_config())

    # Extensões
    db.init_app(app)
    login_manager.init_app(app)

    # Blueprints
    from app_core.blueprints.auth import bp as auth_bp
    from app_core.blueprints.main import bp as main_bp
    from app_core.blueprints.clientes import bp as clientes_bp
    from app_core.blueprints.servicos import bp as servicos_bp
    from app_core.blueprints.agenda import bp as agenda_bp
    from app_core.blueprints.financeiro import bp as financeiro_bp
    from app_core.blueprints.propostas import bp as propostas_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(clientes_bp)
    app.register_blueprint(servicos_bp)
    app.register_blueprint(agenda_bp)
    app.register_blueprint(financeiro_bp)
    app.register_blueprint(propostas_bp)

    # Criar tabelas
    with app.app_context():
        db.create_all()

    return app


