import pytest

from fitness import oblicz_bmr, oblicz_progres_silowy, oblicz_tdee
from models import StrengthExercise, WorkoutSessionManager


@pytest.mark.parametrize(
    ("start", "teraz", "oczekiwany"),
    [(50, 60, 20.0), (80, 80, 0.0), (100, 90, -10.0)],
    ids=["wzrost", "bez-zmian", "spadek"],
)
def test_progres_silowy(start, teraz, oczekiwany):
    assert oblicz_progres_silowy(start, teraz) == pytest.approx(oczekiwany)


@pytest.mark.parametrize(
    ("plec", "oczekiwany"),
    [("kobieta", 1320.25), ("mężczyzna", 1486.25)],
    ids=["kobieta", "mezczyzna"],
)
def test_bmr_dla_plci(plec, oczekiwany):
    assert oblicz_bmr(60, 165, 30, plec) == pytest.approx(oczekiwany)


@pytest.mark.parametrize(
    ("plec", "aktywnosc", "wspolczynnik", "oczekiwany"),
    [
        ("kobieta", "niska", 1.2, 1584.3),
        ("kobieta", "lekka", 1.375, 1815.34),
        ("kobieta", "umiarkowana", 1.55, 2046.39),
        ("kobieta", "wysoka", 1.725, 2277.43),
        ("kobieta", "bardzo_wysoka", 1.9, 2508.47),
        ("mężczyzna", "niska", 1.2, 1783.5),
        ("mężczyzna", "lekka", 1.375, 2043.59),
        ("mężczyzna", "umiarkowana", 1.55, 2303.69),
        ("mężczyzna", "wysoka", 1.725, 2563.78),
        ("mężczyzna", "bardzo_wysoka", 1.9, 2823.88),
    ],
    ids=[
        "kobieta-niska", "kobieta-lekka", "kobieta-umiarkowana",
        "kobieta-wysoka", "kobieta-bardzo-wysoka", "mezczyzna-niska",
        "mezczyzna-lekka", "mezczyzna-umiarkowana", "mezczyzna-wysoka",
        "mezczyzna-bardzo-wysoka",
    ],
)
def test_tdee_dla_plci_i_aktywnosci(plec, aktywnosc, wspolczynnik, oczekiwany):
    bmr = oblicz_bmr(60, 165, 30, plec)
    assert oblicz_tdee(bmr, aktywnosc) == pytest.approx(round(bmr * wspolczynnik, 2))
    assert oblicz_tdee(bmr, aktywnosc) == pytest.approx(oczekiwany)


def test_ujemny_ciezar_jest_bledem():
    with pytest.raises(ValueError, match="Obciążenie nie może być ujemne"):
        StrengthExercise(1, "Przysiad", 3, 8, -1)


def test_zero_powtorzen_jest_bledem():
    with pytest.raises(ValueError, match="Liczba powtórzeń"):
        StrengthExercise(1, "Przysiad", 3, 0, 40)


def test_progres_wymaga_dodatniej_bazy():
    with pytest.raises(ValueError, match="początkowy"):
        oblicz_progres_silowy(0, 40)


def test_nieznany_poziom_aktywnosci_jest_bledem():
    with pytest.raises(ValueError, match="aktywności"):
        oblicz_tdee(1500, "kosmiczna")


def test_bmr_kobiety_i_mezczyzny_ma_rozne_wyniki():
    kobieta = oblicz_bmr(70, 170, 25, "kobieta")
    mezczyzna = oblicz_bmr(70, 170, 25, "mężczyzna")
    assert mezczyzna - kobieta == pytest.approx(166)


def test_sesja_zachowuje_cwiczenie(repozytorium):
    sesja = WorkoutSessionManager(
        1, "2026-12-15", [StrengthExercise(1, "Przysiad", 3, 8, 40)]
    )
    repozytorium.zapisz(sesja)
    assert repozytorium.pobierz_wszystkie()[0].to_dict() == sesja.to_dict()
