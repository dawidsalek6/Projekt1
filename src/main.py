from validators import getIntInput, getFloatInput, getNonEmptyString
from database import inicjalizuj_baze
from worker import IntervalTimerWorker
from pipeline import SessionLogger
from database import DOMYSLNA_SCIEZKA_BAZY
from services import (
    dodaj_wpis_treningowy,
    dodaj_wpis_makroskladnikow,
    uruchom_stoper_przerwy,
    przerwij_stoper_przerwy,
    zakoncz_i_zapisz_stoper_przerwy,
    wyswietl_podsumowanie_dnia,
    wyswietl_podsumowanie_tygodnia,
    wyszukaj_cwiczenia,
    wyswietl_raport_tonazu,
    wyswietl_treningi_powyzej_2000kg,
    wyswietl_zestawy_z_wiecej_niz_3_cwiczeniami,
)

def print_menu():
    print("\n" + "=" * 50)
    print("     SYSTEM ZARZĄDZANIA TRENINGIEM I DIETĄ     ")
    print("=" * 50)
    print("1. Zarejestruj ćwiczenie siłowe")
    print("2. Zapisz makroskładniki (posiłek)")
    print("3. Uruchom stoper przerwy")
    print("4. Przerwij (anuluj) stoper")
    print("5. Zakończ i zapisz stoper przerwy")
    print("6. Wyświetl podsumowanie dnia")
    print("7. Wyświetl podsumowanie tygodnia")
    print("8. Wyszukaj ćwiczenia (nazwa, daty, ciężar)")
    print("9. Raport tonażu sesji")
    print("10. Pokaż sesje z tonażem powyżej 2000 kg")
    print("11. Pokaż sesje z więcej niż 3 ćwiczeniami")
    print("12. Uruchom stoper przerwy w tle")
    print("13. Sprawdź pozostały czas stopera")
    print("14. Przerwij odliczanie stopera")
    print("15. Pokaż bilans potoku zapisu")
    print("0. Wyjście z programu")
    print("-" * 50)


def handle_menu_choice(
    choice: int,
    timer_worker: IntervalTimerWorker | None = None,
    session_logger: SessionLogger | None = None,
) -> bool:
    match choice:
        case 1:
            dodaj_wpis_treningowy(session_logger)
        case 2:
            dodaj_wpis_makroskladnikow()
        case 3:
            uruchom_stoper_przerwy()
        case 4:
            przerwij_stoper_przerwy()
        case 5:
            zakoncz_i_zapisz_stoper_przerwy()
        case 6:
            wyswietl_podsumowanie_dnia()
        case 7:
            wyswietl_podsumowanie_tygodnia()
        case 8:
            wyszukaj_cwiczenia()
        case 9:
            wyswietl_raport_tonazu()
        case 10:
            wyswietl_treningi_powyzej_2000kg()
        case 11:
            wyswietl_zestawy_z_wiecej_niz_3_cwiczeniami()
        case 12:
            if timer_worker is None:
                print("Stoper nie jest dostępny.")
            else:
                seconds = getIntInput("Długość przerwy (sekundy): ", min_val=1, max_val=3600)
                try:
                    timer_worker.start(seconds)
                    print(f"Uruchomiono stoper na {seconds} s. Możesz korzystać z menu.")
                except RuntimeError as error:
                    print(f"Nie udało się uruchomić stopera: {error}")
        case 13:
            if timer_worker is not None:
                print(
                    f"Stoper: {timer_worker.get_status()} | "
                    f"pozostało {timer_worker.remaining_seconds()} s"
                )
        case 14:
            if timer_worker is not None:
                if timer_worker.interrupt():
                    print("Odliczanie przerwano.")
                else:
                    print("Stoper nie odlicza czasu.")
        case 15:
            if session_logger is not None:
                bilans = session_logger.snapshot()
                print(
                    "\nBILANS POTOKU: "
                    f"zgłoszone={bilans['zgloszone']}, zapisane={bilans['zapisane']}, "
                    f"odrzucone={bilans['odrzucone']}, oczekujące={bilans['oczekujace']}"
                )
                print(
                    f"Zdarzenia stopera: {bilans['zdarzenia_stopera']} | "
                    f"błędy: {bilans['bledy']} | aktywny: "
                    f"{'tak' if session_logger.is_alive() else 'nie'}"
                )
        case 0:
            print("Dziękujemy za skorzystanie z programu! Do zobaczenia.")
            return False
        case _:
            print("Nieprawidłowa opcja! Wybierz cyfrę z zakresu 0-15.")
    return True


def main():
    inicjalizuj_baze()
    session_logger = SessionLogger(DOMYSLNA_SCIEZKA_BAZY)
    session_logger.start()
    timer_worker = IntervalTimerWorker(on_completed=session_logger.submit_timer_completed)
    running = True
    try:
        while running:
            for alert in timer_worker.drain_alerts():
                print(f"\nPOWIADOMIENIE: {alert}")
            for alert in session_logger.drain_alerts():
                print(f"\nALERT POTOKU: {alert}")
            print_menu()
            user_choice = getIntInput("Wybierz opcję [0-15]: ", min_val=0, max_val=15)
            running = handle_menu_choice(user_choice, timer_worker, session_logger)
    finally:
        timer_worker.stop()
        session_logger.shutdown()


if __name__ == "__main__":
    main()
