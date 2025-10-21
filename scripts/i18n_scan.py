#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Varrimento de i18n: lista textos de UI não traduzidos e marca dados do usuário.
- Procura em templates/ por textos literais fora de _()
- Procura em static/js/ por literais de UI (ignora cores/percentuais)
- Coleta referências a dados do usuário (ex.: {{ cli.nome }}, {{ p.titulo }}, extendedProps)
- Gera relatório e JSON (--json out.json) com classificação
"""

import re
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIRS = [ROOT / 'templates']
STATIC_JS_DIRS = [ROOT / 'static' / 'js']

# Heurísticas simples
_HTML_TEXT_RE = re.compile(r">([^<>{}]+?)<")
_PY_JINJA_TRANS_RE = re.compile(r"_\(.*?\)")
_JS_STRING_RE = re.compile(r"['\"]([^'\"]{2,})['\"]")
_JINJA_VAR_RE = re.compile(r"\{\{\s*([^}]+?)\s*\}\}")
_STRIP_SCRIPTS_RE = re.compile(r"<\s*(script|style)[^>]*>[\s\S]*?<\s*/\s*\1\s*>", re.I)

IGNORE_WORDS = set(['http', 'https', 'data:', 'bi ', 'px', 'btn', 'card', 'bi-', 'PIX'])
HEX_RE = re.compile(r"^#?[0-9a-f]{3,6}$", re.I)
PCT_RE = re.compile(r"^\d+%$")


def scan_file(path: Path) -> list:
    items = []
    text = path.read_text(encoding='utf-8', errors='ignore')
    if path.suffix in {'.html', '.htm'}:
        # Ignorar blocos <script>/<style> do HTML antes de procurar textos visíveis
        html_for_scan = _STRIP_SCRIPTS_RE.sub('', text)
        for m in _HTML_TEXT_RE.finditer(html_for_scan):
            frag = m.group(1).strip()
            if not frag or len(frag) < 2:
                continue
            # se já está dentro de _() no mesmo trecho, ignore
            if _PY_JINJA_TRANS_RE.search(html_for_scan[max(0, m.start()-30): m.end()+30]):
                continue
            if any(w in frag for w in IGNORE_WORDS):
                continue
            items.append({'file': str(path.relative_to(ROOT)), 'snippet': frag, 'type': 'ui_text', 'where': 'html'})
        # Marcar dados do usuário (permitidos)
        for m in _JINJA_VAR_RE.finditer(text):
            var = m.group(1).strip()
            if any(k in var for k in ['nome', 'titulo', 'descricao', 'observacoes', 'cliente', 'servico', 'extendedProps']):
                items.append({'file': str(path.relative_to(ROOT)), 'snippet': '{{ ' + var + ' }}', 'type': 'user_data', 'where': 'html'})
    elif path.suffix in {'.js', '.ts'}:
        for m in _JS_STRING_RE.finditer(text):
            frag = m.group(1).strip()
            if len(frag) < 3:
                continue
            if any(s in frag for s in ['{{', '}}']):
                continue
            if any(w in frag for w in IGNORE_WORDS):
                continue
            # heurística: strings puramente técnicas são ignoradas
            if re.fullmatch(r"[a-z0-9_\-/:.]+", frag, re.I):
                continue
            if HEX_RE.match(frag) or PCT_RE.match(frag):
                continue
            items.append({'file': str(path.relative_to(ROOT)), 'snippet': frag, 'type': 'ui_text', 'where': 'js'})
    return items


def main():
    results = []
    for d in TEMPLATE_DIRS + STATIC_JS_DIRS:
        if not d.exists():
            continue
        for path in d.rglob('*'):
            if path.suffix.lower() in {'.html', '.htm', '.js', '.ts'}:
                results.extend(scan_file(path))
    # Separar por tipo
    ui = [r for r in results if r.get('type') == 'ui_text']
    user_data = [r for r in results if r.get('type') == 'user_data']
    out_json = None
    if '--json' in sys.argv:
        idx = sys.argv.index('--json')
        try:
            out_json = Path(sys.argv[idx + 1])
        except Exception:
            out_json = ROOT / 'i18n_report.json'
    if out_json:
        out_json.write_text(json.dumps({'ui_text': ui, 'user_data': user_data}, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'Relatório salvo em {out_json}')
    # resumo
    print(f'UI sem tradução (suspeitos): {len(ui)} | Dados do usuário (intencional): {len(user_data)}')
    for r in ui[:50]:
        print(f"- {r['file']}: {r['snippet'][:120]}")
    if len(ui) > 50:
        print(f'… e mais {len(ui)-50} trechos de UI. Use --json para relatório completo.')


if __name__ == '__main__':
    main()


