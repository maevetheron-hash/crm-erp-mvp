#!/usr/bin/env python3
# -*- coding: utf-8 -*-

print("Testando importações...")

try:
    print("1. Importando Flask...")
    from flask import Flask
    print("✓ Flask importado com sucesso")
    
    print("2. Importando SQLAlchemy...")
    from flask_sqlalchemy import SQLAlchemy
    print("✓ SQLAlchemy importado com sucesso")
    
    print("3. Importando modelos...")
    from models import db, Cliente
    print("✓ Modelos importados com sucesso")
    
    print("4. Criando app Flask...")
    app = Flask(__name__)
    app.config['SECRET_KEY'] = 'test'
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///test.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    print("5. Inicializando SQLAlchemy...")
    db.init_app(app)
    print("✓ SQLAlchemy inicializado com sucesso")
    
    print("6. Testando conexão com banco...")
    with app.app_context():
        db.create_all()
        print("✓ Banco de dados criado com sucesso")
    
    print("\n✅ Todos os testes passaram! O problema pode estar em outro lugar.")
    
except Exception as e:
    print(f"\n❌ Erro encontrado: {e}")
    import traceback
    traceback.print_exc()











