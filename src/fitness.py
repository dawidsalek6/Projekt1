from __future__ import annotations

import math


_WSPOLCZYNNIKI_AKTYWNOSCI = {
    "niska": 1.2,
    "lekka": 1.375,
    "umiarkowana": 1.55,
    "wysoka": 1.725,
    "bardzo_wysoka": 1.9,
}


def oblicz_progres_silowy(ciezar_poczatkowy: float, ciezar_aktualny: float) -> float:
    """Zwraca procentową zmianę ciężaru względem wartości początkowej."""
    for wartosc in (ciezar_poczatkowy, ciezar_aktualny):
        if not isinstance(wartosc, (int, float)) or isinstance(wartosc, bool):
            raise TypeError("Ciężar musi być liczbą.")
        if not math.isfinite(wartosc) or wartosc < 0:
            raise ValueError("Ciężar nie może być ujemny ani nieskończony.")
    if ciezar_poczatkowy == 0:
        raise ValueError("Ciężar początkowy musi być większy od zera.")
    return round((ciezar_aktualny - ciezar_poczatkowy) / ciezar_poczatkowy * 100, 2)


def oblicz_bmr(masa_kg: float, wzrost_cm: float, wiek: int, plec: str) -> float:
    """Oblicza BMR wzorem Mifflina–St Jeora."""
    if not isinstance(masa_kg, (int, float)) or isinstance(masa_kg, bool) or not math.isfinite(masa_kg) or masa_kg <= 0:
        raise ValueError("Masa musi być dodatnią wartością liczbową.")
    if not isinstance(wzrost_cm, (int, float)) or isinstance(wzrost_cm, bool) or not math.isfinite(wzrost_cm) or wzrost_cm <= 0:
        raise ValueError("Wzrost musi być dodatnią wartością liczbową.")
    if not isinstance(wiek, int) or isinstance(wiek, bool) or wiek <= 0:
        raise ValueError("Wiek musi być dodatnią liczbą całkowitą.")
    plec_normalna = plec.strip().lower() if isinstance(plec, str) else ""
    if plec_normalna in {"kobieta", "k"}:
        poprawka = -161
    elif plec_normalna in {"mężczyzna", "mezczyzna", "m"}:
        poprawka = 5
    else:
        raise ValueError("Płeć musi być określona jako kobieta lub mężczyzna.")
    return round(10 * masa_kg + 6.25 * wzrost_cm - 5 * wiek + poprawka, 2)


def oblicz_tdee(bmr: float, poziom_aktywnosci: str) -> float:
    """Szacuje TDEE przez przemnożenie BMR przez współczynnik aktywności."""
    if not isinstance(bmr, (int, float)) or isinstance(bmr, bool) or not math.isfinite(bmr) or bmr <= 0:
        raise ValueError("BMR musi być dodatnią wartością liczbową.")
    if not isinstance(poziom_aktywnosci, str):
        raise ValueError("Nieznany poziom aktywności.")
    wspolczynnik = _WSPOLCZYNNIKI_AKTYWNOSCI.get(poziom_aktywnosci.strip().lower())
    if wspolczynnik is None:
        raise ValueError("Nieznany poziom aktywności.")
    return round(bmr * wspolczynnik, 2)
