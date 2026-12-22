import sqlite3

import pytest


def test_baza_tworzona_w_katalogu_tmp_path(baza):
    assert baza.sciezka_bazy.endswith("fittrack.db")
    with baza.polaczenie() as polaczenie:
        tabele = {
            wiersz[0]
            for wiersz in polaczenie.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    assert {"workout_sessions", "exercises"} <= tabele


def test_klucz_obcy_odrzuca_cwiczenie_bez_sesji(baza):
    with pytest.raises(sqlite3.IntegrityError):
        with baza.polaczenie() as polaczenie:
            polaczenie.execute(
                """INSERT INTO exercises
                   (session_id, exercise_type, name, sets, reps, weight_kg)
                   VALUES (999, 'strength', 'Przysiad', 3, 8, 40)"""
            )


def test_kazdy_test_dostaje_osobna_baze(baza):
    with baza.polaczenie() as polaczenie:
        assert polaczenie.execute("SELECT COUNT(*) FROM workout_sessions").fetchone()[0] == 0
