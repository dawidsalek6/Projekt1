"""Pomiar wydajności agregacji i zapytań SQLite przed optymalizacją i po niej."""

import cProfile
import io
import pstats
import random
import sqlite3
import statistics
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from agregacja import agreguj_historie, agreguj_powoli
from database import SCHEMAT_SQL


def zmierz_czas_ms(funkcja, *argumenty, powtorzenia=5):
    czasy = []
    for _ in range(powtorzenia):
        poczatek = time.perf_counter()
        funkcja(*argumenty)
        czasy.append((time.perf_counter() - poczatek) * 1000)
    return statistics.median(czasy)


def profiluj_wywolanie(funkcja, *argumenty):
    profiler = cProfile.Profile()
    profiler.runcall(funkcja, *argumenty)
    raport = io.StringIO()
    for sposob_sortowania in ("cumtime", "tottime", "calls"):
        pstats.Stats(profiler, stream=raport).strip_dirs().sort_stats(sposob_sortowania).print_stats(5)
    return raport.getvalue()


def dane_syntetyczne(liczba=6000):
    generator = random.Random(42)
    data_startowa = date(2020, 1, 1)
    treningi = [
        ((data_startowa + timedelta(days=i // 10)).isoformat(), f"Ćwiczenie {generator.randrange(300)}",
         float(generator.randrange(10, 151)))
        for i in range(liczba)
    ]
    pomiary = [((data_startowa + timedelta(days=i)).isoformat(), generator.uniform(60, 100))
               for i in range(liczba)]
    return treningi, pomiary


def tonaz_wieloma_zapytaniami(conn):
    ids = [row[0] for row in conn.execute("SELECT session_id FROM workout_sessions")]
    return {sid: conn.execute(
        "SELECT COALESCE(SUM(sets * reps * weight_kg), 0) FROM exercises "
        "WHERE session_id = ? AND exercise_type = 'strength'", (sid,)
    ).fetchone()[0] for sid in ids}


def tonaz_jednym_zapytaniem(conn):
    return dict(conn.execute(
        """SELECT s.session_id, COALESCE(SUM(e.sets * e.reps * e.weight_kg), 0)
           FROM workout_sessions s LEFT JOIN exercises e
           ON e.session_id = s.session_id AND e.exercise_type = 'strength'
           GROUP BY s.session_id"""
    ))


def uruchom_pomiary():
    treningi, pomiary = dane_syntetyczne()
    assert agreguj_powoli(treningi, pomiary) == agreguj_historie(treningi, pomiary)
    print(f"Dane: {len(treningi)} wpisów treningowych, {len(pomiary)} pomiarów, ziarno 42")
    for nazwa, wolna, szybka, args in [
        ("Agregacja Python", agreguj_powoli, agreguj_historie, (treningi, pomiary)),
    ]:
        przed = zmierz_czas_ms(wolna, *args)
        po = zmierz_czas_ms(szybka, *args)
        print(f"{nazwa}: {przed:.3f} ms → {po:.3f} ms; {przed / po:.2f}x")
    print("Profil przed optymalizacją Pythona:")
    print(profiluj_wywolanie(agreguj_powoli, treningi, pomiary))
    with sqlite3.connect(":memory:") as conn:
        conn.executescript(SCHEMAT_SQL)
        conn.executemany("INSERT INTO workout_sessions (session_id, date_str, athlete_name) VALUES (?, ?, ?)",
                         [(i + 1, d, "Test") for i, d in enumerate(dict.fromkeys(t[0] for t in treningi))])
        ids = dict(conn.execute("SELECT date_str, session_id FROM workout_sessions"))
        conn.executemany("""INSERT INTO exercises (session_id, exercise_type, name, sets, reps, weight_kg)
                            VALUES (?, 'strength', ?, 3, 8, ?)""",
                         [(ids[d], n, c) for d, n, c in treningi])
        sql = "SELECT exercise_id FROM exercises WHERE session_id = ?"
        params = (1,)
        conn.execute("DROP INDEX idx_exercises_session")
        conn.execute("DROP INDEX idx_sessions_date")
        print("Plan przed:", [r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + sql, params)])
        print("Plan daty przed:", [r[3] for r in conn.execute(
            "EXPLAIN QUERY PLAN SELECT session_id FROM workout_sessions WHERE date_str = ?", (treningi[0][0],))])
        conn.execute("CREATE INDEX idx_exercises_session ON exercises(session_id)")
        conn.execute("CREATE INDEX idx_sessions_date ON workout_sessions(date_str)")
        print("Plan po:", [r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + sql, params)])
        print("Plan daty po:", [r[3] for r in conn.execute(
            "EXPLAIN QUERY PLAN SELECT session_id FROM workout_sessions WHERE date_str = ?", (treningi[0][0],))])
        assert tonaz_wieloma_zapytaniami(conn) == tonaz_jednym_zapytaniem(conn)
        przed = zmierz_czas_ms(tonaz_wieloma_zapytaniami, conn)
        po = zmierz_czas_ms(tonaz_jednym_zapytaniem, conn)
        print(f"Tonaż SQLite (N+1 → JOIN): {przed:.3f} ms → {po:.3f} ms; {przed / po:.2f}x")
        print("Profil SQLite przed:")
        print(profiluj_wywolanie(tonaz_wieloma_zapytaniami, conn))


if __name__ == "__main__":
    uruchom_pomiary()
