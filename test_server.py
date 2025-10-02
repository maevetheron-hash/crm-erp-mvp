#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys

# Adicionar o diretório atual ao path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from app_core import create_app
    # Forçar ambiente dev por padrão nos testes locais
    import os
    os.environ.setdefault('FLASK_ENV', 'dev')
    
    print("Criando aplicação...")
    app = create_app()
    
    print("Aplicação criada com sucesso!")
    print("Iniciando servidor...")
    # Desabilita reloader para manter o processo único no Windows e evitar encerramento do pai
    app.run(debug=True, host='127.0.0.1', port=5000, use_reloader=False)
    
except Exception as e:
    print(f"Erro ao criar aplicação: {e}")
    import traceback
    traceback.print_exc()






