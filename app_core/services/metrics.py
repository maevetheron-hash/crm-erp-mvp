from datetime import datetime, timedelta
import os
from sqlalchemy import func
from models import db, Cliente, Agenda, Proposta


_CACHE = {
    'agenda': {'data': None, 'ts': None},
    'propostas': {'data': None, 'ts': None},
}


def _is_prod() -> bool:
    return (os.getenv('FLASK_ENV', 'dev').lower() == 'prod') or (os.getenv('ENV', 'dev').lower() == 'prod')


def _is_cache_enabled() -> bool:
    # Habilita cache somente se estiver em prod e a flag explícita estiver ligada
    if not _is_prod():
        return False
    return os.getenv('METRICS_CACHE', 'on').lower() in {'on', 'true', '1', 'yes'}


def _should_use_cache(last_ts: datetime | None, ttl_seconds: int) -> bool:
    if not last_ts:
        return False
    return (datetime.now() - last_ts).total_seconds() < ttl_seconds


def compute_agenda_metrics(now: datetime | None = None) -> dict:
    if _is_cache_enabled() and _should_use_cache(_CACHE['agenda']['ts'], 60):
        return _CACHE['agenda']['data'] or {}
    current_time = now or datetime.now()
    start_of_month = current_time.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    try:
        scheduled_this_month = db.session.query(func.count(Agenda.id)).filter(
            Agenda.inicio >= start_of_month,
            Agenda.inicio < start_of_month + timedelta(days=32)
        ).scalar() or 0
    except Exception:
        scheduled_this_month = 0

    try:
        pending_confirms = db.session.query(func.count(Agenda.id)).filter(
            Agenda.status == 'pendente'
        ).scalar() or 0
    except Exception:
        pending_confirms = 0

    # Contagens por status no mês
    try:
        confirmed_this_month = db.session.query(func.count(Agenda.id)).filter(
            Agenda.status == 'confirmado',
            Agenda.inicio >= start_of_month,
            Agenda.inicio < start_of_month + timedelta(days=32)
        ).scalar() or 0
    except Exception:
        confirmed_this_month = 0

    try:
        concluded_this_month = db.session.query(func.count(Agenda.id)).filter(
            Agenda.status == 'concluido',
            Agenda.inicio >= start_of_month,
            Agenda.inicio < start_of_month + timedelta(days=32)
        ).scalar() or 0
    except Exception:
        concluded_this_month = 0

    data = {
        'servicos_agendados_mes': scheduled_this_month,
        'agendamentos_pendentes': pending_confirms,
        'agendamentos_confirmados': confirmed_this_month,
        'agendamentos_concluidos': concluded_this_month,
    }
    if _is_cache_enabled():
        _CACHE['agenda'] = {'data': data, 'ts': datetime.now()}
    return data


def compute_propostas_metrics() -> dict:
    if _is_cache_enabled() and _should_use_cache(_CACHE['propostas']['ts'], 60):
        return _CACHE['propostas']['data'] or {}
    try:
        pending_deals = db.session.query(func.count(Proposta.id)).filter(
            Proposta.status == 'pendente'
        ).scalar() or 0
    except Exception:
        pending_deals = 0

    data = {
        'negociacoes_pendentes': pending_deals,
    }
    if _is_cache_enabled():
        _CACHE['propostas'] = {'data': data, 'ts': datetime.now()}
    return data


