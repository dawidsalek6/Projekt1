"""Potok zdarzeń treningowych i paczkowy zapis do SQLite."""

from __future__ import annotations

import math
import os
import queue
import sqlite3
import threading
from datetime import date
from pathlib import Path
from typing import Any


_STOP = object()


class SessionLogger:
    """Konsument zdarzeń CLI i stopera zapisujący serie paczkami.

    Wątek konsumenta sam otwiera połączenie SQLite. Zdarzenia z kolejki są
    walidowane pojedynczo, a poprawne serie trafiają do tabeli ``exercises``
    przez ``executemany``.
    """

    def __init__(
        self,
        database_path: str | os.PathLike[str],
        *,
        queue_size: int = 20,
        batch_size: int = 10,
        flush_interval: float = 0.2,
        enqueue_timeout: float = 0.1,
    ) -> None:
        if queue_size <= 0 or batch_size <= 0:
            raise ValueError("Rozmiar kolejki i paczki musi być dodatni.")
        if flush_interval <= 0 or enqueue_timeout < 0:
            raise ValueError("Interwały muszą być nieujemne, a flush_interval dodatni.")

        self.database_path = str(database_path)
        self._inbox: queue.Queue[object] = queue.Queue(maxsize=queue_size)
        self._alerts: queue.Queue[str] = queue.Queue()
        self._batch_size = batch_size
        self._flush_interval = flush_interval
        self._enqueue_timeout = enqueue_timeout
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._started = False
        self._shutdown = False
        self._offered_sets = 0
        self._saved_sets = 0
        self._rejected_sets = 0
        self._timer_events = 0
        self._errors = 0

    def start(self) -> None:
        """Uruchamia pojedynczy wątek będący konsumentem i zapisującym."""
        with self._lock:
            if self._started or self._shutdown:
                raise RuntimeError("Potok można uruchomić tylko raz.")
            self._started = True
            self._thread = threading.Thread(
                target=self._run,
                name="fittrack-session-logger",
                daemon=False,
            )
            self._thread.start()

    def submit_set(
        self,
        *,
        name: Any,
        sets: Any,
        reps: Any,
        weight_kg: Any,
        date_str: Any | None = None,
    ) -> bool:
        """Przyjmuje serię z CLI; sprawdzenie danych wykonuje konsument."""
        with self._lock:
            self._offered_sets += 1
            available = self._started and not self._shutdown
        if not available:
            self._reject_set("Potok nie przyjmuje już nowych serii.")
            return False

        event = {
            "kind": "set",
            "name": name,
            "sets": sets,
            "reps": reps,
            "weight_kg": weight_kg,
            "date": date_str if date_str is not None else date.today().isoformat(),
        }
        try:
            self._inbox.put(event, timeout=self._enqueue_timeout)
            return True
        except queue.Full:
            self._reject_set("Kolejka potoku jest pełna; seria została odrzucona.")
            return False

    def submit_timer_completed(self) -> bool:
        """Publikuje zdarzenie końca przerwy z wątku stopera."""
        with self._lock:
            available = self._started and not self._shutdown
        if not available:
            self._record_error("Potok nie przyjął zdarzenia stopera.")
            return False
        try:
            self._inbox.put(
                {"kind": "timer_completed"}, timeout=self._enqueue_timeout
            )
            return True
        except queue.Full:
            self._record_error("Kolejka pełna; zdarzenie stopera odrzucono.")
            return False

    def _reject_set(self, message: str, count: int = 1) -> None:
        with self._lock:
            self._rejected_sets += count
            self._errors += count
        self._alerts.put(message)

    def _record_error(self, message: str) -> None:
        with self._lock:
            self._errors += 1
        self._alerts.put(message)

    @staticmethod
    def _validate_set(event: dict[str, Any]) -> tuple[str, str, int, int, float]:
        name = event.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Nazwa ćwiczenia nie może być pusta.")

        sets = event.get("sets")
        reps = event.get("reps")
        if not isinstance(sets, int) or isinstance(sets, bool) or sets <= 0:
            raise ValueError("Liczba serii musi być dodatnią liczbą całkowitą.")
        if not isinstance(reps, int) or isinstance(reps, bool) or reps <= 0:
            raise ValueError("Liczba powtórzeń musi być dodatnią liczbą całkowitą.")

        weight = event.get("weight_kg")
        if not isinstance(weight, (int, float)) or isinstance(weight, bool):
            raise ValueError("Ciężar musi być wartością liczbową.")
        weight = float(weight)
        if not math.isfinite(weight) or weight < 0:
            raise ValueError("Ciężar nie może być ujemny ani nieskończony.")

        date_str = event.get("date")
        if not isinstance(date_str, str):
            raise ValueError("Data serii jest niepoprawna.")
        try:
            date.fromisoformat(date_str)
        except ValueError as error:
            raise ValueError("Data serii musi mieć format RRRR-MM-DD.") from error

        return date_str, name.strip(), sets, reps, weight

    def _process_event(
        self,
        event: object,
        batch: list[tuple[str, str, int, int, float]],
        connection: sqlite3.Connection,
    ) -> None:
        if not isinstance(event, dict):
            raise ValueError("Nieznany format zdarzenia w potoku.")
        kind = event.get("kind")
        if kind == "timer_completed":
            with self._lock:
                self._timer_events += 1
            return
        if kind != "set":
            raise ValueError("Nieznany rodzaj zdarzenia w potoku.")

        batch.append(self._validate_set(event))
        if len(batch) >= self._batch_size:
            self._flush(connection, batch)

    def _flush(
        self,
        connection: sqlite3.Connection,
        batch: list[tuple[str, str, int, int, float]],
    ) -> None:
        if not batch:
            return

        try:
            rows: list[tuple[int, str, int, int, float]] = []
            with connection:
                session_ids: dict[str, int] = {}
                for date_str, name, sets, reps, weight in batch:
                    session_id = session_ids.get(date_str)
                    if session_id is None:
                        existing = connection.execute(
                            "SELECT session_id FROM workout_sessions WHERE date_str = ? "
                            "ORDER BY session_id LIMIT 1",
                            (date_str,),
                        ).fetchone()
                        if existing is None:
                            cursor = connection.execute(
                                "INSERT INTO workout_sessions (date_str, athlete_name) "
                                "VALUES (?, ?)",
                                (date_str, "Użytkownik"),
                            )
                            session_id = int(cursor.lastrowid)
                        else:
                            session_id = int(existing[0])
                        session_ids[date_str] = session_id
                    rows.append((session_id, name, sets, reps, weight))

                connection.executemany(
                    """INSERT INTO exercises
                       (session_id, exercise_type, name, sets, reps, weight_kg)
                       VALUES (?, 'strength', ?, ?, ?, ?)""",
                    rows,
                )
        except Exception as error:
            self._reject_set(
                f"Nie zapisano paczki {len(batch)} serii do SQLite: {error}",
                count=len(batch),
            )
        else:
            with self._lock:
                self._saved_sets += len(batch)
        finally:
            batch.clear()

    def _run(self) -> None:
        connection: sqlite3.Connection | None = None
        batch: list[tuple[str, str, int, int, float]] = []
        try:
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.database_path, timeout=5.0)
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA journal_mode = WAL")
        except Exception as error:
            self._record_error(f"Nie uruchomiono zapisu SQLite: {error}")

        try:
            while True:
                try:
                    event = self._inbox.get(timeout=self._flush_interval)
                except queue.Empty:
                    if connection is not None:
                        self._flush(connection, batch)
                    continue

                try:
                    if event is _STOP:
                        if connection is not None:
                            self._flush(connection, batch)
                        break
                    if connection is None:
                        if isinstance(event, dict) and event.get("kind") == "set":
                            self._reject_set("Serii nie zapisano: połączenie SQLite nie działa.")
                        else:
                            self._record_error("Zdarzenia nie przetworzono: brak połączenia SQLite.")
                        continue

                    try:
                        self._process_event(event, batch, connection)
                    except Exception as error:
                        self._reject_set(f"Odrzucono zdarzenie {event!r}: {error}")
                finally:
                    self._inbox.task_done()
        finally:
            if connection is not None:
                connection.close()

    def drain_alerts(self) -> list[str]:
        """Zwraca alerty do wyświetlenia przez główną pętlę CLI."""
        messages: list[str] = []
        while True:
            try:
                messages.append(self._alerts.get_nowait())
            except queue.Empty:
                return messages

    def snapshot(self) -> dict[str, int]:
        """Zwraca spójny bilans: zapisane, odrzucone i oczekujące serie."""
        with self._lock:
            pending = max(0, self._offered_sets - self._saved_sets - self._rejected_sets)
            return {
                "zgloszone": self._offered_sets,
                "zapisane": self._saved_sets,
                "odrzucone": self._rejected_sets,
                "oczekujace": pending,
                "zdarzenia_stopera": self._timer_events,
                "bledy": self._errors,
            }

    def is_alive(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def shutdown(self) -> None:
        """Zamyka wejście wartownikiem, zapisuje resztę paczki i dołącza wątek."""
        with self._lock:
            if self._shutdown:
                return
            if not self._started:
                self._shutdown = True
                return
            self._shutdown = True
            thread = self._thread

        self._inbox.put(_STOP)
        self._inbox.join()
        if thread is not None:
            thread.join(timeout=5.0)
            if thread.is_alive():
                raise RuntimeError("Wątek SessionLogger nie zakończył się poprawnie.")
