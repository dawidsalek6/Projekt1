"""Autotesty potoku producent-konsument FitTrack Pro."""

import os
import sqlite3
import tempfile
import threading
import time
import unittest

from database import BazaDanych
from pipeline import SessionLogger
from worker import IntervalTimerWorker


class PausedSessionLogger(SessionLogger):
    """Umożliwia deterministyczne sprawdzenie ograniczonej kolejki."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.item_started = threading.Event()
        self.release_item = threading.Event()
        self._pause_once = True

    def _process_event(self, event, batch, connection):
        if self._pause_once:
            self._pause_once = False
            self.item_started.set()
            self.release_item.wait(timeout=2.0)
        super()._process_event(event, batch, connection)


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "fittrack.db")
        BazaDanych(
            self.database_path,
            stary_plik_treningow=None,
            stary_plik_posilkow=None,
            stary_plik_profilu=None,
            stary_plik_sesji=None,
        ).inicjalizuj()
        self.logger = SessionLogger(
            self.database_path, batch_size=10, flush_interval=0.02
        )
        self.logger.start()

    def tearDown(self):
        if self.logger.is_alive():
            self.logger.shutdown()
        self.temp_dir.cleanup()

    def _exercise_count(self):
        connection = sqlite3.connect(self.database_path, timeout=5.0)
        try:
            return connection.execute("SELECT COUNT(*) FROM exercises").fetchone()[0]
        finally:
            connection.close()

    def _submit_set(self, name="Przysiad", reps=8, weight=40.0):
        return self.logger.submit_set(
            name=name,
            sets=3,
            reps=reps,
            weight_kg=weight,
            date_str="2026-12-08",
        )

    def test_cli_i_timer_sa_producentami_a_paczka_zapisuje_serie(self):
        timer = IntervalTimerWorker(on_completed=self.logger.submit_timer_completed)
        timer.start(1)

        # Producentem CLI jest główny wątek, a zdarzenie timera publikuje worker.
        for index in range(3):
            self.assertTrue(self._submit_set(name=f"Ćwiczenie {index + 1}"))

        deadline = time.monotonic() + 2.0
        while timer.is_alive() and time.monotonic() < deadline:
            threading.Event().wait(0.01)
        timer.stop()
        self.assertFalse(timer.is_alive())

        self.logger.shutdown()
        self.assertFalse(self.logger.is_alive())
        self.assertEqual(self._exercise_count(), 3)
        self.assertEqual(
            self.logger.snapshot(),
            {
                "zgloszone": 3,
                "zapisane": 3,
                "odrzucone": 0,
                "oczekujace": 0,
                "zdarzenia_stopera": 1,
                "bledy": 0,
            },
        )

    def test_bledne_serie_sa_odrzucone_a_konsument_pracuje_dalej(self):
        self.assertTrue(self._submit_set(name="Wyciskanie"))
        self.assertTrue(self._submit_set(name="Zły ciężar", weight=-1))
        self.assertTrue(self._submit_set(name="Zero powtórzeń", reps=0))

        self.logger.shutdown()

        self.assertEqual(self._exercise_count(), 1)
        self.assertEqual(self.logger.snapshot()["zapisane"], 1)
        self.assertEqual(self.logger.snapshot()["odrzucone"], 2)
        alerts = self.logger.drain_alerts()
        self.assertEqual(len(alerts), 2)
        self.assertTrue(any("ciężar" in alert for alert in alerts))
        self.assertTrue(any("powtórzeń" in alert for alert in alerts))

    def test_pelna_kolejka_odrzuca_nadmiar_i_shutdown_oproznia_bufor(self):
        self.logger.shutdown()
        self.logger = PausedSessionLogger(
            self.database_path,
            queue_size=1,
            batch_size=10,
            flush_interval=0.02,
            enqueue_timeout=0.01,
        )
        self.logger.start()

        self.assertTrue(self._submit_set(name="Pierwsza seria"))
        self.assertTrue(self.logger.item_started.wait(timeout=1.0))
        self.assertTrue(self._submit_set(name="Druga seria"))
        self.assertFalse(self._submit_set(name="Odrzucona seria"))

        self.logger.release_item.set()
        self.logger.shutdown()

        self.assertFalse(self.logger.is_alive())
        self.assertEqual(self._exercise_count(), 2)
        self.assertEqual(self.logger.snapshot()["zapisane"], 2)
        self.assertEqual(self.logger.snapshot()["odrzucone"], 1)
        self.assertEqual(self.logger.snapshot()["oczekujace"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
