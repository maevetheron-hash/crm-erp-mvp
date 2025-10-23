from flask_babel import Babel
from flask import request, session

# --- Idiomas suportados ---
# pt = Português (Brasil), en = Inglês (US), es = Espanhol (Espanha),
# fr = Francês (França), de = Alemão (Alemanha)
SUPPORTED_LANGS = {"pt", "en", "es", "fr", "de"}

# Locale Babel (underscore)
LANG_TO_LOCALE = {
    "pt": "pt_BR",
    "en": "en_US",
    "es": "es_ES",
    "fr": "fr_FR",
    "de": "de_DE",
}
LOCALE_TO_LANG = {v: k for k, v in LANG_TO_LOCALE.items()}

# Locale JS Intl (hífen)
def _underscore_to_hyphen(s: str) -> str:
    return s.replace("_", "-")

# Códigos de bandeira (flagcdn / ISO país)
LANG_TO_FLAG = {
    "pt": "br",
    "en": "us",
    "es": "es",
    "fr": "fr",
    "de": "de",
}

# Moeda padrão por idioma (ajuste se preferir outras regras)
LANG_TO_CURRENCY = {
    "pt": "BRL",
    "en": "USD",
    "es": "EUR",
    "fr": "EUR",
    "de": "EUR",
}

CURRENCY_SYMBOL = {
    "BRL": "R$",
    "USD": "$",
    "EUR": "€",
}

# ---- Helpers expostos ----
def to_babel_locale(lang_code: str) -> str:
    return LANG_TO_LOCALE.get(lang_code, "pt_BR")

def to_js_intl_locale(lang_code: str) -> str:
    return _underscore_to_hyphen(LANG_TO_LOCALE.get(lang_code, "pt_BR"))

def to_fc_locale(lang_code: str) -> str:
    # FullCalendar: "pt-br" para português do Brasil; demais podem ser "en", "es", "fr", "de"
    return "pt-br" if lang_code == "pt" else lang_code

def to_flag_code(lang_code: str) -> str:
    return LANG_TO_FLAG.get(lang_code, "br")

def currency_for_lang(lang_code: str) -> str:
    return LANG_TO_CURRENCY.get(lang_code, "BRL")

def currency_symbol(currency_code: str) -> str:
    return CURRENCY_SYMBOL.get(currency_code, currency_code)

# ---- Babel (Flask-Babel v4) ----
babel = Babel()

def get_locale():
    """
    Prioridade:
      1) query ?lang=pt|en|es|fr|de
      2) session['lang']
      3) cookie 'lang'
      4) Accept-Language
    Retorna uma tag curta ('pt', 'en', 'es', 'fr', 'de').
    """
    lang = request.args.get("lang")
    if lang in SUPPORTED_LANGS:
        session["lang"] = lang
        return lang

    lang = session.get("lang") or request.cookies.get("lang")
    if lang in SUPPORTED_LANGS:
        return lang

    best = request.accept_languages.best_match(list(SUPPORTED_LANGS))
    return best or "pt"
