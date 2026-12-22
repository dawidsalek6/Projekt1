import threading
from types import SimpleNamespace

import pytest

import worker as modul_stopera
from worker import IntervalTimerWorker


def test_stoper_konczy_odliczanie_bez_czekania(monkeypatch):
    chwile = iter((100.0, 101.0))
    monkeypatch.setattr(
        modul_stopera, "time", SimpleNamespace(monotonic=lambda: next(chwile))
    )
    stoper = IntervalTimerWorker()
    anulowanie = threading.Event()
    stoper._cancel_event = anulowanie

    stoper._countdown(1, anulowanie, "2026-12-15")

    assert stoper.get_status() == "Zakończony"
    assert stoper.drain_completed_intervals() == [("2026-12-15", 1)]
    assert len(stoper.drain_alerts()) == 1


def test_stoper_odrzuca_niedodatni_czas():
    stoper = IntervalTimerWorker()
    with pytest.raises(ValueError, match="dodatnią"):
        stoper.start(0)
