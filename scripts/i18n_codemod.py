#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Codemod simples: envolve textos literais em templates com _().
Uso: python scripts/i18n_codemod.py [--fix]  (sem --fix apenas lista)
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIRS = [ROOT / 'templates']

_HTML_TEXT_RE = re.compile(r">([^<>{}]+?)<")
_HAS_TRANS = re.compile(r"_\(.*?\)")

def process(path: Path, apply: bool) -> int:
    text = path.read_text(encoding='utf-8', errors='ignore')
    changed = 0
    out = text
    def repl(m):
        frag = m.group(1)
        if _HAS_TRANS.search(frag):
            return m.group(0)
        if frag.strip():
            nonlocal changed
            changed += 1
            return ">{{ _('" + frag.strip().replace("'", "\\'") + "') }}<"
        return m.group(0)
    if apply:
        out = _HTML_TEXT_RE.sub(repl, text)
        if out != text:
            path.write_text(out, encoding='utf-8')
    else:
        for m in _HTML_TEXT_RE.finditer(text):
            frag = m.group(1).strip()
            if frag and not _HAS_TRANS.search(frag):
                changed += 1
                print(f"{path.relative_to(ROOT)}: {frag[:100]}")
    return changed

def main():
    apply = '--fix' in sys.argv
    total = 0
    for d in TEMPLATE_DIRS:
        if not d.exists():
            continue
        for p in d.rglob('*.html'):
            total += process(p, apply)
    print(('Corrigido' if apply else 'Encontrado'), total, 'trechos.')

if __name__ == '__main__':
    main()


