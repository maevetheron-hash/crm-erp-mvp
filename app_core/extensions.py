from flask_login import LoginManager


login_manager = LoginManager()
login_manager.login_view = 'auth.auth_login'
login_manager.login_message = 'Você precisa fazer login para acessar esta página.'














