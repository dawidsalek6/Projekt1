import csv
import os
import time
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING

from data import TRENINGI, MAKROSKLADNIKI, PRZERWY, AKTYWNY_STOPER
from models import StrengthExercise
from database import RepozytoriumSesjiTreningowych
from validators import getIntInput, getFloatInput, getNonEmptyString
from storage import (
    zapisz_posilek,
    wczytaj_treningi,
    wczytaj_posilki,
    wczytaj_profil_json,
)

if TYPE_CHECKING:
    from pipeline import SessionLogger


def pobierz_date():
    while True:
        tekst = input("Podaj datę (RRRR-MM-DD): ").strip()
        try:
            return datetime.strptime(tekst, "%Y-%m-%d").date()
        except ValueError:
            print("Niepoprawna data. Wpisz ją w formacie RRRR-MM-DD, np. 2026-10-27.")


def dodaj_wpis_treningowy(session_logger: "SessionLogger | None" = None):
    print("\nREJESTRACJA TRENINGU SIŁOWEGO")

    data_wpisu = pobierz_date().isoformat()
    cwiczenie = getNonEmptyString("Nazwa ćwiczenia: ").capitalize()
    serie = getIntInput("Liczba serii: ", min_val=1, max_val=100)
    powtorzenia = getIntInput(
        "Liczba powtórzeń w serii: ",
        min_val=0 if session_logger is not None else 1,
        max_val=200,
    )
    ciezar = getFloatInput(
        "Ciężar (kg): ",
        min_val=-1000.0 if session_logger is not None else 0.0,
        max_val=1000.0,
    )

    objetosc = serie * powtorzenia * ciezar

    if session_logger is not None:
        przyjeto = session_logger.submit_set(
            name=cwiczenie,
            sets=serie,
            reps=powtorzenia,
            weight_kg=ciezar,
            date_str=data_wpisu,
        )
        if przyjeto:
            print(
                f"Przyjęto serię do walidacji i zapisu w tle: {cwiczenie} | {data_wpisu} | "
                f"{serie}x{powtorzenia}, {ciezar} kg | objętość: {objetosc:.1f} kg"
            )
        else:
            print("Nie przyjęto serii do potoku. Sprawdź alert w menu głównym.")
        return

    session_repository = RepozytoriumSesjiTreningowych()
    nastepne_id = session_repository.nastepne_id_cwiczenia()

    nowy_wpis = {
        "id": nastepne_id,
        "data": data_wpisu,
        "cwiczenie": cwiczenie,
        "serie": serie,
        "powtorzenia": powtorzenia,
        "ciezar_kg": ciezar
    }

    TRENINGI.append(nowy_wpis)
    session_repository.dodaj_cwiczenie(
        StrengthExercise(
            exercise_id=nastepne_id,
            name=cwiczenie,
            sets=serie,
            reps=powtorzenia,
            load_kg=ciezar
        ),
        data_sesji=data_wpisu
    )

    print(
        f"Zapisano trening: {cwiczenie} | data: {data_wpisu} | "
        f"{serie}x{powtorzenia}, {ciezar} kg | "
        f"objętość: {objetosc:.1f} kg"
    )


def wyszukaj_cwiczenia():
    print("\nWYSZUKIWANIE ĆWICZEŃ SIŁOWYCH")
    fraza = input("Fragment nazwy (Enter = dowolna): ").strip()
    data_od = input("Data od RRRR-MM-DD (Enter = bez dolnej granicy): ").strip() or None
    data_do = input("Data do RRRR-MM-DD (Enter = bez górnej granicy): ").strip() or None
    for wartosc in (data_od, data_do):
        if wartosc is not None:
            date.fromisoformat(wartosc)
    minimalny_ciezar = getFloatInput("Minimalny ciężar (kg): ", min_val=0.0, max_val=1000.0)
    wyniki = RepozytoriumSesjiTreningowych().wyszukaj_cwiczenia(
        fraza, data_od, data_do, minimalny_ciezar
    )
    print(f"\nZnaleziono ćwiczeń: {len(wyniki)}")
    for wpis in wyniki:
        print(f"{wpis['data']} | {wpis['cwiczenie']} | {wpis['serie']}x{wpis['powtorzenia']} | {wpis['ciezar_kg']} kg")


def wyswietl_raport_tonazu():
    print("\nTONAŻ SESJI TRENINGOWYCH")
    prog = getFloatInput("Minimalny tonaż sesji (kg, 0 = wszystkie): ", min_val=0.0)
    raport = RepozytoriumSesjiTreningowych().raport_tonazu_sesji(prog)
    if not raport:
        print("Brak sesji spełniających kryterium.")
        return
    for sesja in raport:
        print(
            f"{sesja['data']} | {sesja['liczba_cwiczen']} ćwiczeń | "
            f"{sesja['tonaz_kg']:.1f} kg tonażu"
        )


def wyswietl_treningi_powyzej_2000kg():
    print("\nSESJE Z TONAZEM POWYŻEJ 2000 KG")
    sesje = RepozytoriumSesjiTreningowych().pobierz_treningi_z_tonazem_powyzej_2000kg()
    if not sesje:
        print("Brak sesji z tonażem powyżej 2000 kg.")
        return
    for sesja in sesje:
        print(
            f"Sesja #{sesja['session_id']} | {sesja['data']} | "
            f"{sesja['liczba_cwiczen']} ćwiczeń siłowych | "
            f"tonaż: {sesja['tonaz_kg']:.1f} kg"
        )


def wyswietl_zestawy_z_wiecej_niz_3_cwiczeniami():
    print("\nSESJE Z WIĘCEJ NIŻ 3 ĆWICZENIAMI")
    sesje = RepozytoriumSesjiTreningowych().pobierz_zestawy_z_wiecej_niz_3_cwiczeniami()
    if not sesje:
        print("Brak sesji zawierających więcej niż 3 ćwiczenia.")
        return
    for sesja in sesje:
        print(
            f"Sesja #{sesja['session_id']} | {sesja['data']} | "
            f"{sesja['liczba_cwiczen']} ćwiczeń | "
            f"tonaż: {sesja['tonaz_kg']:.1f} kg"
        )


def dodaj_wpis_makroskladnikow():
    print("\nREJESTRACJA MAKROSKŁADNIKÓW")

    data_wpisu = pobierz_date().isoformat()
    nazwa_posilku = getNonEmptyString("Nazwa posiłku: ").capitalize()
    bialko = getFloatInput("Białko (g): ", min_val=0.0, max_val=1000.0)
    weglowodany = getFloatInput(
        "Węglowodany (g): ", min_val=0.0, max_val=1000.0
    )
    tluszcz = getFloatInput("Tłuszcze (g): ", min_val=0.0, max_val=1000.0)

    kcal = round(bialko * 4 + weglowodany * 4 + tluszcz * 9, 1)

    posilki = wczytaj_posilki()
    nastepne_id = max([m["id"] for m in posilki], default=0) + 1

    nowy_wpis = {
        "id": nastepne_id,
        "data": data_wpisu,
        "nazwa_posilku": nazwa_posilku,
        "bialko_g": bialko,
        "weglowodany_g": weglowodany,
        "tluszcz_g": tluszcz,
        "kcal": kcal
    }

    MAKROSKLADNIKI.append(nowy_wpis)
    zapisz_posilek(nowy_wpis)

    print(
        f"Zapisano posiłek: {nazwa_posilku} | "
        f"data: {data_wpisu} | {kcal} kcal"
    )


def uruchom_stoper_przerwy():
    if AKTYWNY_STOPER["czy_dziala"]:
        print("Stoper już działa!")
        return

    AKTYWNY_STOPER["czy_dziala"] = True
    AKTYWNY_STOPER["czas_startu"] = time.time()
    print("Stoper przerw został URUCHOMIONY!")


def zakoncz_i_zapisz_stoper_przerwy():
    if not AKTYWNY_STOPER["czy_dziala"]:
        print("Stoper nie jest obecnie uruchomiony!")
        return

    uplyniety_czas = int(
        time.time() - AKTYWNY_STOPER["czas_startu"]
    )

    AKTYWNY_STOPER["czy_dziala"] = False
    AKTYWNY_STOPER["czas_startu"] = None

    etykieta = getNonEmptyString("Opis przerwy: ")
    nastepne_id = max([p["id"] for p in PRZERWY], default=0) + 1

    PRZERWY.append({
        "id": nastepne_id,
        "etykieta": etykieta,
        "czas_sekundy": uplyniety_czas
    })

    print(
        f"Stoper zakończony. Czas przerwy: {uplyniety_czas} s "
        f"({uplyniety_czas // 60} min {uplyniety_czas % 60} s)."
    )


def przerwij_stoper_przerwy():
    if not AKTYWNY_STOPER["czy_dziala"]:
        print("Brak aktywnego stopera do przerwania.")
        return

    AKTYWNY_STOPER["czy_dziala"] = False
    AKTYWNY_STOPER["czas_startu"] = None
    print("Stoper został przerwany i nie został zapisany.")


def generuj_raport_analityczny(sciezka_raportu: str | None = None) -> None:
    if sciezka_raportu is None:
        sciezka_raportu = os.path.join(
            os.path.dirname(__file__), "data", "raport_podsumowujacy.csv"
        )
    treningi = wczytaj_treningi()
    posilki = wczytaj_posilki()
    profil = wczytaj_profil_json()
    cele = profil.get("cele_dzienne", {})

    os.makedirs(os.path.dirname(sciezka_raportu), exist_ok=True)

    calkowita_objetosc_kg = sum(t["serie"] * t["powtorzenia"] * t["ciezar_kg"] for t in treningi)
    sredni_ciezar = (sum(t["ciezar_kg"] for t in treningi) / len(treningi)) if treningi else 0.0

    suma_kcal = sum(p["kcal"] for p in posilki)
    suma_bialka = sum(p["bialko_g"] for p in posilki)
    suma_wegli = sum(p["weglowodany_g"] for p in posilki)
    suma_tluszczu = sum(p["tluszcz_g"] for p in posilki)

    with open(sciezka_raportu, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["METRYKA", "WARTOŚĆ", "CEL_DZIENNY", "REALIZACJA_%"])
        writer.writerow(["Liczba Wykonanych Cwiczen", len(treningi), "-", "-"])
        writer.writerow(["Calkowita Objetosc Treningowa (kg)", calkowita_objetosc_kg, "-", "-"])
        writer.writerow(["Sredni Ciezar (kg)", f"{sredni_ciezar:.2f}", "-", "-"])
        writer.writerow(["Spozyte Kalorie (kcal)", suma_kcal, cele.get("kalorie", 0),
                         f"{(suma_kcal / cele.get('kalorie', 1)) * 100:.1f}%"])
        writer.writerow(["Spozyte Bialko (g)", suma_bialka, cele.get("bialko", 0),
                         f"{(suma_bialka / cele.get('bialko', 1)) * 100:.1f}%"])
        writer.writerow(["Spozyte Weglowodany (g)", suma_wegli, cele.get("weglowodany", 0),
                         f"{(suma_wegli / cele.get('weglowodany', 1)) * 100:.1f}%"])
        writer.writerow(["Spozyty Tluszcz (g)", suma_tluszczu, cele.get("tluszcze", 0),
                         f"{(suma_tluszczu / cele.get('tluszcze', 1)) * 100:.1f}%"])

    print(f"Wygenerowano raport analityczny w pliku: {sciezka_raportu}")


def wyswietl_podsumowanie_dnia():
    data_wybrana = pobierz_date().isoformat()

    treningi = [
        t for t in wczytaj_treningi()
        if t.get("data") == data_wybrana
    ]
    posilki = [
        m for m in wczytaj_posilki()
        if m.get("data") == data_wybrana
    ]

    profil = wczytaj_profil_json()
    cele = profil.get("cele_dzienne", {
        "kalorie": 2500,
        "bialko": 160,
        "weglowodany": 250,
        "tluszcze": 70
    })

    print("\nPODSUMOWANIE DNIA")
    print(f"Data: {data_wybrana}")

    print("\nTRENINGI:")
    if not treningi:
        print("   Brak treningów w wybranym dniu.")
    else:
        suma_objetosci = 0
        for t in treningi:
            objetosc = t["serie"] * t["powtorzenia"] * t["ciezar_kg"]
            suma_objetosci += objetosc
            print(
                f"   {t['cwiczenie']} | {t['serie']}x{t['powtorzenia']} | "
                f"{t['ciezar_kg']} kg | objętość: {objetosc:.1f} kg"
            )
        print(f"   Łączna objętość: {suma_objetosci:.1f} kg")

    suma_bialka = sum(m["bialko_g"] for m in posilki)
    suma_wegli = sum(m["weglowodany_g"] for m in posilki)
    suma_tluszczu = sum(m["tluszcz_g"] for m in posilki)
    suma_kcal = sum(m["kcal"] for m in posilki)

    print("\nPOSIŁKI:")
    if not posilki:
        print("   Brak posiłków w wybranym dniu.")
    else:
        for m in posilki:
            print(
                f"   {m['nazwa_posilku']} | "
                f"B: {m['bialko_g']:.1f} g | "
                f"W: {m['weglowodany_g']:.1f} g | "
                f"T: {m['tluszcz_g']:.1f} g | "
                f"{m['kcal']:.1f} kcal"
            )

    print("\nPODSUMOWANIE MAKROSKŁADNIKÓW:")
    print(f"   Białko: {suma_bialka:.1f} / {cele.get('bialko', 0)} g")
    print(f"   Węglowodany: {suma_wegli:.1f} / {cele.get('weglowodany', 0)} g")
    print(f"   Tłuszcze: {suma_tluszczu:.1f} / {cele.get('tluszcze', 0)} g")
    print(f"   Kalorie: {suma_kcal:.1f} / {cele.get('kalorie', 0)} kcal")

    print("\nCZAS PRZERW (STOPER):")
    przerwy = RepozytoriumSesjiTreningowych().pobierz_przerwy(data_wybrana, data_wybrana)
    if not przerwy:
        print("   Brak zapisanych przerw w wybranym dniu.")
    else:
        suma_sekund = sum(p["czas_sekundy"] for p in przerwy)
        for p in przerwy:
            print(
                f"   {p['data']}: "
                f"{p['czas_sekundy'] // 60} min "
                f"{p['czas_sekundy'] % 60} sek"
            )
        print(f"   Łączny czas przerw: {suma_sekund} sekund\n")

    generuj_raport_analityczny()


def wyswietl_podsumowanie_tygodnia():
    print("\nPODSUMOWANIE TYGODNIA")
    wybrana_data = pobierz_date()

    poczatek = wybrana_data - timedelta(days=wybrana_data.weekday())
    koniec = poczatek + timedelta(days=6)

    def w_okresie(wpis):
        try:
            data_wpisu = date.fromisoformat(wpis.get("data", ""))
            return poczatek <= data_wpisu <= koniec
        except (ValueError, TypeError):
            return False

    treningi = [
        t for t in wczytaj_treningi() if w_okresie(t)
    ]
    posilki = [
        m for m in wczytaj_posilki() if w_okresie(m)
    ]
    przerwy = RepozytoriumSesjiTreningowych().pobierz_przerwy(
        poczatek.isoformat(), koniec.isoformat()
    )

    suma_objetosci = sum(
        t["serie"] * t["powtorzenia"] * t["ciezar_kg"]
        for t in treningi
    )
    suma_bialka = sum(m["bialko_g"] for m in posilki)
    suma_wegli = sum(m["weglowodany_g"] for m in posilki)
    suma_tluszczu = sum(m["tluszcz_g"] for m in posilki)
    suma_kcal = sum(m["kcal"] for m in posilki)

    dni_treningowe = len({
        t["data"] for t in treningi if t.get("data")
    })

    print(f"Wybrana data: {wybrana_data}")
    print(f"Okres: {poczatek} do {koniec}")

    print("\nTRENINGI:")
    if not treningi:
        print("   Brak treningów w tym tygodniu.")
    else:
        for t in treningi:
            objetosc = t["serie"] * t["powtorzenia"] * t["ciezar_kg"]
            print(
                f"   {t['data']} | {t['cwiczenie']} | "
                f"{t['serie']}x{t['powtorzenia']} | "
                f"{t['ciezar_kg']} kg | objętość: {objetosc:.1f} kg"
            )

    print(f"\nLiczba dni z treningiem: {dni_treningowe}")
    print(f"Łączna objętość treningowa: {suma_objetosci:.1f} kg")

    print("\nODŻYWIANIE:")
    print(f"   Liczba posiłków: {len(posilki)}")
    print(f"   Białko łącznie: {suma_bialka:.1f} g")
    print(f"   Węglowodany łącznie: {suma_wegli:.1f} g")
    print(f"   Tłuszcze łącznie: {suma_tluszczu:.1f} g")
    print(f"   Kalorie łącznie: {suma_kcal:.1f} kcal")

    suma_przerw = sum(p["czas_sekundy"] for p in przerwy)
    print("\nPRZERWY:")
    print(f"   Liczba ukończonych przerw: {len(przerwy)}")
    print(f"   Łączny czas: {suma_przerw} s")

    print("\nŚREDNIA DZIENNA (7 DNI):")
    print(f"   Białko: {suma_bialka / 7:.1f} g")
    print(f"   Węglowodany: {suma_wegli / 7:.1f} g")
    print(f"   Tłuszcze: {suma_tluszczu / 7:.1f} g")
    print(f"   Kalorie: {suma_kcal / 7:.1f} kcal\n")

    generuj_raport_analityczny()

