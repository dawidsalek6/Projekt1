"""Autotesty współbieżnego stopera FitTrack Pro."""

import threading
import time
import unittest

from worker import IntervalTimerWorker


class IntervalTimerWorkerTests(unittest.TestCase):
    def test_start_uruchamia_watek(self):
        worker = IntervalTimerWorker()
        try:
            worker.start(5)
            self.assertTrue(worker.is_alive())
            self.assertEqual(worker.get_status(), "Odliczanie")
        finally:
            worker.stop()

        self.assertFalse(worker.is_alive())

    def test_koniec_przerwy_trafia_do_kolejki_alertow(self):
        worker = IntervalTimerWorker()
        worker.start(1)
        try:
            deadline = time.monotonic() + 2.0
            alerts = []
            while time.monotonic() < deadline and not alerts:
                alerts = worker.drain_alerts()
                if not alerts:
                    threading.Event().wait(0.01)

            self.assertEqual(len(alerts), 1)
            self.assertIn("Przerwa zakończona", alerts[0])
            self.assertEqual(worker.get_status(), "Zakończony")
        finally:
            worker.stop()

    def test_rownoczesny_odczyt_stanu_jest_spojny(self):
        worker = IntervalTimerWorker()
        worker.start(30)
        start_reading = threading.Barrier(9)
        errors = []

        def read_state():
            try:
                start_reading.wait(timeout=1.0)
                for _ in range(250):
                    status = worker.get_status()
                    remaining = worker.remaining_seconds()
                    if status not in {"Odliczanie", "Zakończony", "Przerwany", "Bezczynny"}:
                        errors.append(f"Nieznany status: {status!r}")
                    if not isinstance(remaining, int) or remaining < 0:
                        errors.append(f"Niepoprawny czas: {remaining!r}")
            except BaseException as error:
                errors.append(repr(error))

        readers = [threading.Thread(target=read_state) for _ in range(8)]
        try:
            for reader in readers:
                reader.start()
            start_reading.wait(timeout=1.0)
            for reader in readers:
                reader.join(timeout=1.0)
            self.assertTrue(all(not reader.is_alive() for reader in readers))
            self.assertEqual(errors, [])
        finally:
            worker.stop()

    def test_stop_natychmiast_wygasza_dlugi_interwal(self):
        worker = IntervalTimerWorker()
        worker.start(5)
        started = time.monotonic()

        worker.stop()

        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 0.5)
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main(verbosity=2)
