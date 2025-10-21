#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Lint de i18n: verifica textos possivelmente não traduzidos.

Uso:
  python scripts/i18n_lint.py            # apenas reporta
  python scripts/i18n_lint.py --strict   # sai com código 1 se houver issues

Heurísticas:
  - templates/**/*.html: trechos de texto fora de _(...)
  - static/js/**/*.js,**/*.ts: literais de UI (filtro leve)
  - app_core/**/*.py: mensagens em flash("...") sem _(...)
"""

import re
import sys
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]

PATTERNS = [
    (ROOT / 'templates', re.compile(r">([^<>{}]+?)<"), re.compile(r"_\(.*?\)")),
    (ROOT / 'static' / 'js', re.compile(r"['\"]([^'\"]{2,})['\"]"), None),
]

# Python: detectar flash('texto') sem _()
PY_FLASH_RE = re.compile(r"flash\(\s*(['\"])([^'\"]{3,})\1\s*(?:,|\))")

IGNORE = ('http', 'https', 'data:', 'bi ', 'btn', 'px', 'card', 'bi-', 'PIX')

def main():
    issues = []
    for base, rx, inside in PATTERNS:
        if not base.exists():
            continue
        for p in base.rglob('*'):
            if p.suffix.lower() not in {'.html', '.htm', '.js', '.ts'}:
                continue
            s = p.read_text(encoding='utf-8', errors='ignore')
            for m in rx.finditer(s):
                frag = m.group(1).strip()
                if not frag or any(w in frag for w in IGNORE):
                    continue
                if inside and inside.search(s[max(0, m.start()-30): m.end()+30]):
                    continue
                # heurística simples para evitar falsos positivos
                if re.fullmatch(r"[a-z0-9_\-/:.]+", frag, re.I):
                    continue
                # Ignorar trechos técnicos JS comuns (ex.: partes de template strings do Chart)
                if base.name == 'js' and frag.strip() in (') ||', ', sm:', ', md:'):
                    continue
                issues.append({'file': str(p.relative_to(ROOT)), 'text': frag})
    # Python: varrer app_core por flash('...') sem _()
    py_base = ROOT / 'app_core'
    if py_base.exists():
        for p in py_base.rglob('*.py'):
            s = p.read_text(encoding='utf-8', errors='ignore')
            for m in PY_FLASH_RE.finditer(s):
                frag = (m.group(2) or '').strip()
                ctx = s[max(0, m.start()-30): m.end()+30]
                if not frag:
                    continue
                # Se já está com _(), ignore
                if '_(' in ctx:
                    continue
                issues.append({'file': str(p.relative_to(ROOT)), 'text': f"flash -> {frag}"})

    if issues:
        print('i18n-lint: foram encontrados textos possivelmente sem tradução:')
        for it in issues[:200]:
            print(f"- {it['file']}: {it['text'][:160]}")
        print(f"Total: {len(issues)}")
        if '--strict' in sys.argv or os.environ.get('I18N_STRICT') == '1':
            sys.exit(1)
        else:
            print('i18n-lint: modo não-estrito — apenas reportado.')
            return
    print('i18n-lint: OK (nenhum texto suspeito encontrado).')

if __name__ == '__main__':
    main()


