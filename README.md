# CRM ERP MVP

Sistema CRM/ERP básico desenvolvido em Python Flask.

## Como Voltar para Versão Anterior

Se você estiver enfrentando problemas com o sistema atual, siga estes passos:

### 1. Usando a Versão Estável
```bash
# Parar o servidor atual (Ctrl+C)
# Executar a versão estável
python versao_estavel.py
```

### 2. Restaurar do Backup
Se precisar restaurar completamente:
```bash
# Copiar arquivos do backup
Copy-Item -Path "backup_20250918_095409\*" -Destination "." -Recurse -Force
```

### 3. Verificar Dependências
```bash
# Instalar dependências
pip install -r requirements.txt

# Verificar se está tudo OK
python -c "import flask, sqlalchemy, flask_login; print('Dependências OK')"
```

## Estrutura do Projeto

- `app.py` - Aplicação principal
- `versao_estavel.py` - Versão estável de referência
- `models.py` - Modelos do banco de dados
- `requirements.txt` - Dependências Python
- `templates/` - Templates HTML
- `static/` - Arquivos estáticos (CSS, JS, imagens)
- `backup_*/` - Backups automáticos

## Funcionalidades

- ✅ **Autenticação de usuários** - Login/logout seguro
- ✅ **Gestão de clientes** - CRUD completo de clientes
- ✅ **Gestão de serviços** - Cadastro e controle de serviços
- ✅ **Sistema de agenda** - Calendário interativo com FullCalendar
- ✅ **Controle financeiro** - Lançamentos com gráficos mensais e semanais
- ✅ **Dashboard com métricas** - Visão geral do negócio
- ✅ **Exportação de propostas em PDF** - Geração automática de propostas
- ✅ **Sistema totalmente funcional** - Todas as páginas testadas e funcionando

## Como Executar Localmente

Pré-requisitos: Python 3.10+ recomendado.

1. Instale dependências:
   ```bash
   pip install -r requirements.txt
   ```
2. Execute em modo desenvolvimento (Windows recomendado sem auto-reloader):
   ```bash
   # Opção A (recomendada no Windows)
   python test_server.py

   # Opção B
   python app.py
   ```
3. Acesse: `http://127.0.0.1:5000`

Notas:
- Se estiver em Windows, preferimos `use_reloader=False` (já configurado em `test_server.py`) para evitar processos duplicados.
- Banco local padrão: SQLite (`database.db`). Em testes automatizados, usamos banco em memória.

## Solução de Problemas

### Sistema não funciona após atualizações:
1. Use `python versao_estavel.py` (versão testada)
2. Ou restaure do backup mais recente
3. Verifique dependências com `pip install -r requirements.txt`

### Erro de banco de dados:
1. Delete o arquivo `database.db`
2. Reinicie a aplicação (ela recriará o banco)

### Problemas com dependências:
```bash
pip uninstall flask sqlalchemy flask-sqlalchemy flask-login
pip install -r requirements.txt
```

## Testes e CI

### Rodar testes localmente
```bash
pytest -q
```

### GitHub Actions (CI)
- O repositório inclui um workflow em `.github/workflows/ci.yml` que:
  - Instala dependências
  - Executa `pytest`
- O status do CI pode ser visto na aba "Actions" do GitHub do seu repositório.
- Para exibir um badge no topo deste README, adicione (ajuste o owner/repo conforme o seu):
  ```markdown
  ![CI](https://github.com/<owner>/<repo>/actions/workflows/ci.yml/badge.svg)
  ```

### Escopo dos smoke tests
- Verifica páginas públicas (login, registrar)
- Autenticação: login bem sucedido (302→/dashboard), falha de login, logout (302→/auth/login)
- Rotas protegidas respondem 302 sem login e 200 com login

## Controle de Versão

Para futuras alterações, recomenda-se instalar o Git:
1. Instalar Git para Windows
2. Executar: `git init`
3. Fazer commits regulares das alterações

## Backup Automático

O sistema cria backups automáticos na pasta `backup_YYYYMMDD_HHMMSS/`
