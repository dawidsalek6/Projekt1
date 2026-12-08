"""Wątek roboczy nieblokującego stopera przerw treningowych."""

from __future__ import annotations

import math
import queue
import threading
import time
from datetime import date
from collections.abc import Callable


class IntervalTimerWorker:


    def __init__(self, on_alert: Callable[[str], None] | None = None) -> None:
        self._lock = threading.Lock()
        self._alerts: queue.Queue[str] = queue.Queue()
        self._completed_intervals: queue.Queue[tuple[str, int]] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._cancel_event: threading.Event | None = None
        self._remaining_seconds = 0
        self._status = "Bezczynny"
        self._shutdown = False
        self._on_alert = on_alert

    def start(self, seconds: int) -> None:

        if not isinstance(seconds, int) or isinstance(seconds, bool) or seconds <= 0:
            raise ValueError("Czas interwału musi być dodatnią liczbą całkowitą.")

        with self._lock:
            if self._shutdown:
                raise RuntimeError("Zatrzymanego stopera nie można ponownie uruchomić.")
            poprzedni_watek = self._thread
            poprzednie_anulowanie = self._cancel_event
            if poprzednie_anulowanie is not None:
                poprzednie_anulowanie.set()

        if poprzedni_watek is not None and poprzedni_watek.is_alive():
            poprzedni_watek.join(timeout=1.0)
            if poprzedni_watek.is_alive():
                raise RuntimeError("Poprzednie odliczanie nie zakończyło się na czas.")

        anulowanie = threading.Event()
        with self._lock:
            if self._shutdown:
                raise RuntimeError("Stoper został zatrzymany.")
            self._cancel_event = anulowanie
            self._remaining_seconds = seconds
            self._status = "Odliczanie"
            data_przerwy = date.today().isoformat()
            self._thread = threading.Thread(
                target=self._countdown,
                args=(seconds, anulowanie, data_przerwy),
                name="fittrack-interval-timer",
                daemon=False,
            )
            self._thread.start()

    def _countdown(
        self, seconds: int, cancel_event: threading.Event, data_przerwy: str
    ) -> None:
        deadline = time.monotonic() + seconds
        while True:
            remaining = max(0, math.ceil(deadline - time.monotonic()))
            with self._lock:
                if self._cancel_event is not cancel_event:
                    return
                self._remaining_seconds = remaining

            if remaining == 0:
                alert = "Przerwa zakończona. Możesz wykonać następną serię."
                with self._lock:
                    if self._cancel_event is cancel_event:
                        self._status = "Zakończony"
                        self._alerts.put(alert)
                        self._completed_intervals.put((data_przerwy, seconds))
                        on_alert = self._on_alert
                    else:
                        on_alert = None
                if on_alert is not None:
                    on_alert(alert)
                return

            if cancel_event.wait(timeout=min(0.1, remaining)):
                with self._lock:
                    if self._cancel_event is cancel_event and not self._shutdown:
                        self._remaining_seconds = 0
                        self._status = "Przerwany"
                return

    def remaining_seconds(self) -> int:
        """Zwraca spójny podgląd pozostałego czasu w sekundach."""
        with self._lock:
            return self._remaining_seconds

    def get_status(self) -> str:
        """Zwraca aktualny status stopera."""
        with self._lock:
            return self._status

    def is_alive(self) -> bool:
        """Informuje, czy wątek odliczający nadal działa."""
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def interrupt(self) -> bool:
        """Przerywa bieżące odliczanie; zwraca, czy timer był aktywny."""
        with self._lock:
            if self._status != "Odliczanie" or self._cancel_event is None:
                return False
            cancel_event = self._cancel_event
            thread = self._thread
            cancel_event.set()

        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        return True

    def drain_alerts(self) -> list[str]:
        """Odbiera wszystkie gotowe komunikaty bez blokowania CLI."""
        alerts: list[str] = []
        while True:
            try:
                alerts.append(self._alerts.get_nowait())
            except queue.Empty:
                return alerts

    def drain_completed_intervals(self) -> list[tuple[str, int]]:
        intervals: list[tuple[str, int]] = []
        while True:
            try:
                intervals.append(self._completed_intervals.get_nowait())
            except queue.Empty:
                return intervals

    def stop(self) -> None:
        """Zamyka wątek roboczy przed zakończeniem aplikacji."""
        with self._lock:
            self._shutdown = True
            cancel_event = self._cancel_event
            thread = self._thread
            if cancel_event is not None:
                cancel_event.set()
            if self._status == "Odliczanie":
                self._remaining_seconds = 0
                self._status = "Przerwany"

        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
