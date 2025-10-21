import os
import sys
from sqlalchemy import text

sys.path.insert(0, os.getcwd())

from app_core import create_app
from models import db


def main() -> None:
    app = create_app()
    with app.app_context():
        cols = [row[1] for row in db.session.execute(text('PRAGMA table_info(servicos)')).fetchall()]
        out = []
        out.append('COLUMNS: ' + ','.join(cols))
        try:
            rows = db.session.execute(text('SELECT id, nome, COALESCE(duracao_minutos,0) as dm FROM servicos ORDER BY id DESC LIMIT 10')).fetchall()
            out.append('ROWS: ' + repr(rows))
        except Exception as e:
            out.append('SELECT_ERROR: ' + repr(e))
        with open('debug_db_check.txt', 'w', encoding='utf-8') as f:
            f.write('\n'.join(out))


if __name__ == '__main__':
    main()


