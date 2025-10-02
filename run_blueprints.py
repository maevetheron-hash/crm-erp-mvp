from app_core import create_app


app = create_app()


if __name__ == '__main__':
    # Desabilita reloader para evitar múltiplos processos e locks no SQLite
    app.run(debug=True, use_reloader=False)







