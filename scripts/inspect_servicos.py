import os
import sqlite3


def inspect_db(db_path: str) -> str:
    if not os.path.exists(db_path):
        return f"DB '{db_path}' not found"
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(servicos)")
        cols = [r[1] for r in cur.fetchall()]
        cur.execute("SELECT id, nome, COALESCE(duracao_minutos,0) as dm FROM servicos ORDER BY id DESC LIMIT 20")
        rows = cur.fetchall()
        return f"DB={db_path}\nCOLUMNS={cols}\nROWS={rows}"
    except Exception as e:
        return f"DB={db_path}\nERROR={e}"
    finally:
        try:
            conn.close()
        except Exception:
            pass


def main() -> None:
    out = []
    out.append(inspect_db('database.db'))
    out.append('-' * 40)
    out.append(inspect_db(os.path.join('instance', 'database.db')))
    with open('debug_servicos.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(out))


if __name__ == '__main__':
    main()


