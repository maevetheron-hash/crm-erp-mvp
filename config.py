import os


class BaseConfig:
    SECRET_KEY = os.getenv('SECRET_KEY', 'sua-chave-secreta-super-segura')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///database.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'


class ProductionConfig(BaseConfig):
    DEBUG = False


config_by_name = {
    'dev': DevelopmentConfig,
    'test': TestingConfig,
    'prod': ProductionConfig,
}

def get_config():
    env = os.getenv('FLASK_ENV', 'dev').lower()
    return config_by_name.get(env, DevelopmentConfig)














