"""Agregacja historii treningów i pomiarów masy."""

from collections.abc import Iterable

Trening = tuple[str, str, float]  # data, nazwa ćwiczenia, ciężar
Pomiar = tuple[str, float]  # data, masa ciała


def agreguj_powoli(treningi: list[Trening], pomiary: list[Pomiar]) -> tuple[dict, dict]:
    """Wersja odniesienia: wielokrotnie przeszukuje listy."""
    nazwy: list[str] = []
    dni: list[str] = []
    for _, nazwa, _ in treningi:
        if nazwa not in nazwy:
            nazwy.append(nazwa)
    for dzien, _ in pomiary:
        if dzien not in dni:
            dni.append(dzien)
    progres = {}
    for nazwa in nazwy:
        wpisy = [(d, c) for d, n, c in treningi if n == nazwa]
        pierwszy = min(wpisy, key=lambda x: x[0])
        ostatni = max(reversed(wpisy), key=lambda x: x[0])
        progres[nazwa] = (pierwszy[1], ostatni[1], max(c for _, c in wpisy))
    historia = {d: next(m for dz, m in reversed(pomiary) if dz == d) for d in dni}
    return progres, historia


def agreguj_historie(treningi: Iterable[Trening], pomiary: Iterable[Pomiar]) -> tuple[dict, dict]:
    """W jednym przebiegu zbiera pierwszy, ostatni i największy ciężar oraz masę na dzień."""
    dane: dict[str, tuple[str, float, str, float, float]] = {}
    for dzien, nazwa, ciezar in treningi:
        if nazwa not in dane:
            dane[nazwa] = (dzien, ciezar, dzien, ciezar, ciezar)
            continue
        pierwszy_dzien, pierwszy, ostatni_dzien, ostatni, rekord = dane[nazwa]
        if dzien < pierwszy_dzien:
            pierwszy_dzien, pierwszy = dzien, ciezar
        if dzien >= ostatni_dzien:
            ostatni_dzien, ostatni = dzien, ciezar
        dane[nazwa] = (pierwszy_dzien, pierwszy, ostatni_dzien, ostatni, max(rekord, ciezar))
    historia = {}
    for dzien, masa in pomiary:
        historia[dzien] = masa
    return {n: (v[1], v[3], v[4]) for n, v in dane.items()}, historia
