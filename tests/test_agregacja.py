from agregacja import agreguj_historie, agreguj_powoli
from models import StrengthExercise, WorkoutSessionManager


def test_agregacja_rownowazna_dla_nieuporzadkowanych_danych():
    treningi = [
        ("2026-02-02", "Przysiad", 80), ("2026-01-01", "Przysiad", 60),
        ("2026-02-02", "Przysiad", 85), ("2026-01-02", "Rower", 10),
    ]
    pomiary = [("2026-02-02", 75), ("2026-01-01", 76), ("2026-02-02", 74)]
    assert agreguj_historie(treningi, pomiary) == agreguj_powoli(treningi, pomiary)


def test_pusta_agregacja():
    assert agreguj_historie([], []) == agreguj_powoli([], []) == ({}, {})


def test_odczyt_sesji_nie_wykonuje_zapytania_dla_kazdej_sesji(baza, repozytorium):
    for i in range(1, 5):
        repozytorium.zapisz(WorkoutSessionManager(
            i, f"2026-01-0{i}", [StrengthExercise(i, "Przysiad", 3, 8, 40)]
        ))
    zapytania = []
    with baza.polaczenie() as conn:
        conn.set_trace_callback(zapytania.append)
        class Polaczenie:
            def polaczenie(self):
                from contextlib import nullcontext
                return nullcontext(conn)
        from database import RepozytoriumSesjiTreningowych
        sesje = RepozytoriumSesjiTreningowych.__new__(RepozytoriumSesjiTreningowych)
        sesje.baza = Polaczenie()
        wynik = sesje.pobierz_wszystkie()
        conn.set_trace_callback(None)
    assert len(wynik) == 4
    assert len(zapytania) == 2


def test_historia_masy_w_repozytorium(repozytorium):
    repozytorium.zapisz_mase("2026-01-01", 75)
    repozytorium.zapisz_mase("2026-01-01", 74.5)
    _, historia = repozytorium.pobierz_agregacje_progresu()
    assert historia == {"2026-01-01": 74.5}


def test_tonaz_join_jest_rownowazny_sumom_cwiczen(repozytorium):
    sesje = [
        WorkoutSessionManager(1, "2026-01-01", [StrengthExercise(1, "Przysiad", 3, 8, 40)]),
        WorkoutSessionManager(2, "2026-01-02", []),
    ]
    for sesja in sesje:
        repozytorium.zapisz(sesja)
    oczekiwane = {s.session_id: s.total_tonnage_kg() for s in sesje}
    wynik = {r["session_id"]: r["tonaz_kg"] for r in repozytorium.raport_tonazu_sesji()}
    assert wynik == oczekiwane
