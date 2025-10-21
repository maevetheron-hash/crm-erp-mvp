import unittest

from flask import Flask

# Testa traduções de placeholders críticos em todos os idiomas suportados

class I18nPlaceholdersTestCase(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)

    def _translate_in_lang(self, lang: str, text: str) -> str:
        # Usamos o request context para forçar o idioma via querystring (?lang=)
        from app_core.i18n import translate
        with self.app.test_request_context(f"/?lang={lang}"):
            return translate(text)

    def test_placeholders_translated_all_langs(self):
        keys = [
            "Selecione um cliente...",
            "Selecione um serviço...",
            "Ex: Desenvolvimento de Sistema Web",
            "Ex: 1000.00",
            "Ex: 15 dias",
            "Detalhes adicionais da proposta...",
        ]
        langs = ["en", "es", "fr", "de"]
        for lang in langs:
            for key in keys:
                with self.subTest(lang=lang, key=key):
                    translated = self._translate_in_lang(lang, key)
                    # Deve alterar para algo diferente da chave original (não PT)
                    self.assertNotEqual(translated, key, msg=f"Sem tradução para {key} em {lang}")


if __name__ == '__main__':
    unittest.main()


