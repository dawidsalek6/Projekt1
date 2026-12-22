from validators import getIntInput
from database import DOMYSLNA_SCIEZKA_BAZY, RepozytoriumSesjiTreningowych, inicjalizuj_baze
from worker import IntervalTimerWorker
from pipeline import SessionLogger
from services import (
    dodaj_wpis_treningowy,
    dodaj_wpis_makroskladnikow,
    wyswietl_podsumowanie_dnia,
    wyswietl_podsumowanie_tygodnia,
    wyszukaj_cwiczenia,
    wyswietl_raport_tonazu,
)

def print_menu():
    print("\n" + "=" * 50)
    print("     SYSTEM ZARZĄDZANIA TRENINGIEM I DIETĄ     ")
    print("=" * 50)
    print("1. Zarejestruj ćwiczenie siłowe")
    print("2. Zapisz makroskładniki (posiłek)")
    print("3. Uruchom stoper przerwy w tle")
    print("4. Sprawdź pozostały czas stopera")
    print("5. Przerwij odliczanie stopera")
    print("6. Wyświetl podsumowanie dnia")
    print("7. Wyświetl podsumowanie tygodnia")
    print("8. Wyszukaj ćwiczenia (nazwa, daty, ciężar)")
    print("9. Raport tonażu sesji")
    print("10. Pokaż bilans potoku zapisu")
    print("11. Zapisz masę ciała")
    print("12. Pokaż progres i historię masy")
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
            if timer_worker is None:
                print("Stoper nie jest dostępny.")
            else:
                seconds = getIntInput("Długość przerwy (sekundy): ", min_val=1, max_val=3600)
                try:
                    timer_worker.start(seconds)
                    print(f"Uruchomiono odliczanie na {seconds} s. Możesz korzystać z menu.")
                except RuntimeError as error:
                    print(f"Nie udało się uruchomić stopera: {error}")
        case 4:
            if timer_worker is not None:
                print(
                    f"Stoper: {timer_worker.get_status()} | "
                    f"pozostało {timer_worker.remaining_seconds()} s"
                )
        case 5:
            if timer_worker is not None:
                if timer_worker.interrupt():
                    print("Odliczanie przerwano.")
                else:
                    print("Stoper nie odlicza czasu.")
        case 6:
            wyswietl_podsumowanie_dnia()
        case 7:
            wyswietl_podsumowanie_tygodnia()
        case 8:
            wyszukaj_cwiczenia()
        case 9:
            wyswietl_raport_tonazu()
        case 10:
            if session_logger is not None:
                bilans = session_logger.snapshot()
                print(
                    f"\nBilans serii: zgłoszone={bilans['zgloszone']}, "
                    f"zapisane={bilans['zapisane']}, odrzucone={bilans['odrzucone']}, "
                    f"oczekujące={bilans['oczekujace']}"
                )
                print(
                    f"Zdarzenia stopera: {bilans['zdarzenia_stopera']} | "
                    f"błędy: {bilans['bledy']} | konsument aktywny: "
                    f"{'tak' if session_logger.is_alive() else 'nie'}"
                )
        case 11:
            from services import pobierz_date
            from validators import getFloatInput

            dzien = pobierz_date().isoformat()
            masa = getFloatInput("Masa ciała (kg): ", min_val=0.1, max_val=1000)
            RepozytoriumSesjiTreningowych().zapisz_mase(dzien, masa)
            print("Zapisano masę ciała.")
        case 12:
            progres, historia = RepozytoriumSesjiTreningowych().pobierz_agregacje_progresu()
            for nazwa, (pierwszy, ostatni, rekord) in progres.items():
                print(f"{nazwa}: {pierwszy} → {ostatni} kg, rekord {rekord} kg")
            for dzien, masa in historia.items():
                print(f"{dzien}: masa {masa} kg")
        case 0:
            print("Dziękujemy za skorzystanie z programu! Do zobaczenia.")
            return False
        case _:
            print("Nieprawidłowa opcja! Wybierz liczbę z zakresu 0-12.")
    return True


def przetworz_zdarzenia_stopera(
    timer_worker: IntervalTimerWorker,
    session_logger: SessionLogger | None = None,
) -> None:
    timer_worker.drain_alerts()
    for data_przerwy, czas_sekundy in timer_worker.drain_completed_intervals():
        try:
            RepozytoriumSesjiTreningowych().zapisz_przerwe(data_przerwy, czas_sekundy)
            print(f"Zapisano przerwę: {czas_sekundy} s ({data_przerwy}).")
        except Exception as error:
            print(f"Nie udało się zapisać przerwy: {error}")
    if session_logger is not None:
        for alert in session_logger.drain_alerts():
            print(f"\nALERT POTOKU: {alert}")


def main():
    inicjalizuj_baze()
    session_logger = SessionLogger(DOMYSLNA_SCIEZKA_BAZY)
    session_logger.start()
    timer_worker = IntervalTimerWorker(
        on_alert=lambda alert: print(f"\nPOWIADOMIENIE: {alert}"),
        on_completed=session_logger.submit_timer_completed,
    )
    running = True
    try:
        while running:
            przetworz_zdarzenia_stopera(timer_worker, session_logger)
            print_menu()
            user_choice = getIntInput("Wybierz opcję [0-12]: ", min_val=0, max_val=12)
            przetworz_zdarzenia_stopera(timer_worker, session_logger)
            running = handle_menu_choice(user_choice, timer_worker, session_logger)
    finally:
        timer_worker.stop()
        przetworz_zdarzenia_stopera(timer_worker, session_logger)
        session_logger.shutdown()


if __name__ == "__main__":
    main()
