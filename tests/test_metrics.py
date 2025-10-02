import os
import types
from datetime import datetime, timedelta


def test_compute_agenda_metrics_monkeypatch(monkeypatch):
    os.environ['FLASK_ENV'] = 'dev'
    from app_core.services.metrics import compute_agenda_metrics

    class DummyQuery:
        def __init__(self, count_value):
            self._count_value = count_value

        def filter(self, *args, **kwargs):
            return self

        def count(self):
            return self._count_value

        def scalar(self):
            return self._count_value

    class DummySession:
        def query(self, *args, **kwargs):
            # first call for scheduled, second for pending
            if not hasattr(self, 'calls'):
                self.calls = 0
            self.calls += 1
            return DummyQuery(5 if self.calls == 1 else 3)

    class DummyDB:
        session = DummySession()

    import app_core.services.metrics as metrics_mod
    monkeypatch.setattr(metrics_mod, 'db', DummyDB)

    data = compute_agenda_metrics(now=datetime(2025, 1, 15))
    assert data['servicos_agendados_mes'] == 5
    assert data['agendamentos_pendentes'] == 3


def test_compute_propostas_metrics_monkeypatch(monkeypatch):
    os.environ['FLASK_ENV'] = 'dev'
    from app_core.services.metrics import compute_propostas_metrics

    class DummyQuery:
        def __init__(self, count_value):
            self._count_value = count_value

        def filter(self, *args, **kwargs):
            return self

        def count(self):
            return self._count_value

        def scalar(self):
            return self._count_value

    class DummySession:
        def query(self, *args, **kwargs):
            return DummyQuery(7)

    class DummyDB:
        session = DummySession()

    import app_core.services.metrics as metrics_mod
    monkeypatch.setattr(metrics_mod, 'db', DummyDB)

    data = compute_propostas_metrics()
    assert data['negociacoes_pendentes'] == 7


