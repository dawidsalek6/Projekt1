# Sprawozdanie z Zadania Laboratoryjnego nr 4.2

**Przedmiot:** Programowanie w języku Python (`IwIK-S1`), Laboratorium 4.2  
**Zespół:** 2  
**Projekt:** FitTrack Pro — dziennik treningowy i kalorii  
**Dawid Mucha:** nr albumu 164852, login Git `dawidmuchapk`  
**Dawid Sałek:** nr albumu do uzupełnienia, login Git `dawidsalek6`  
**Data oddania:** do uzupełnienia

----

## 1. Cel i zakres zadania

Celem projektu jest konsolowa aplikacja FitTrack Pro do zapisywania treningów siłowych, spożycia makroskładników i czasu przerw między ćwiczeniami. Program udostępnia menu, waliduje dane wejściowe, generuje podsumowania dzienne i tygodniowe, a bieżące dane trwałe przechowuje w SQLite. Wcześniejsze pliki CSV i JSON są zachowane jako źródła jednorazowej migracji opisanej w sekcji 6.

W Zadaniu 3 model treningowy został oparty na abstrakcyjnym kontrakcie `Exercise`. Ćwiczenia siłowe i cardio implementują wspólną metodę obliczania szacowanego wydatku energetycznego. `WorkoutSessionManager` zarządza kolekcją ćwiczeń, oblicza sumę kalorii i tonaż, a także obsługuje serializację polimorficznej kolekcji do JSON.

---

## 2. Architektura i hierarchia klas

```mermaid
classDiagram
    class Exercise {
        <<abstract>>
        +exercise_id
        +name
        +calculate_burn_kcal(user_weight_kg) float
        +calculate_tonnage_kg() float
        +to_dict() dict
    }
    class StrengthExercise {
        +sets
        +reps
        +load_kg
        +calculate_burn_kcal(user_weight_kg) float
        +calculate_tonnage_kg() float
    }
    class CardioExercise {
        +duration_min
        +distance_km
        +heart_rate_bpm
        +calculate_burn_kcal(user_weight_kg) float
    }
    class WorkoutSessionManager {
        +session_id
        +date
        +add_exercise(exercise)
        +remove_exercise(exercise_id) bool
        +filter_exercises(predicate) list
        +total_burn_kcal(user_weight_kg) float
        +total_tonnage_kg() float
    }
    Exercise <|-- StrengthExercise
    Exercise <|-- CardioExercise
    WorkoutSessionManager o-- Exercise
```

| Moduł lub plik | Odpowiedzialność |
| --- | --- |
| `main.py` | Pętla programu, menu i przekazywanie wyboru do funkcji usługowych. |
| `services.py` | Rejestracja treningów i posiłków oraz podsumowania dnia i tygodnia, w tym ukończonych przerw zapisanych w SQLite. |
| `models.py` | Abstrakcyjna klasa `Exercise`, podklasy `StrengthExercise` i `CardioExercise` oraz `WorkoutSessionManager`. Zawiera reguły walidacji, obliczenia, dyskryminator typów i fabrykę odczytu. |
| `database.py` | Schemat SQLite, połączenia z aktywnymi kluczami obcymi, repozytorium sesji i ćwiczeń oraz migracja danych. |
| `storage.py` | Adapter utrzymujący dotychczasowe API funkcji odczytu i zapisu dla usług CLI. |
| `validators.py` | Walidacja liczb i niepustych napisów wpisywanych w konsoli. |
| `data.py` | Dane przykładowe aplikacji. |
| `worker.py` | Odliczanie przerwy w tle, informacja o pozostałym czasie i kolejka ukończonych odliczań. |
| `tests/` | Testy modeli, bazy, stopera i potoku oraz wspólne fikstury w `conftest.py`. |
| `data/workouts.csv`, `data/nutrition.csv` | Pliki źródłowe z poprzedniej wersji, jednorazowo importowane do SQLite. |
| `data/user_profile.json` | Źródło jednorazowego importu profilu i dziennych celów. |
| `data/workout_sessions.json` | Źródło jednorazowej migracji sesji; po poprawnym imporcie archiwizowane jako `.json.bak`. |

### Kontrakt i polimorfizm

`Exercise` dziedziczy po `ABC` i wymaga implementacji `calculate_burn_kcal(user_weight_kg)`. Nie można utworzyć jej bezpośrednio. `StrengthExercise` przechowuje serie, powtórzenia i obciążenie, a `CardioExercise` — czas, dystans i tętno. Obie podklasy są inicjalizowane przez `super().__init__()` i sprawdzają poprawność swoich danych.

Menedżer oblicza sumę kalorii przez wywołanie tej samej metody na każdym ćwiczeniu w kolekcji. Nie rozpoznaje podklas instrukcjami `isinstance`; reguła obliczeń znajduje się w obiekcie ćwiczenia. Tonaż ćwiczeń siłowych wynosi `serie × powtórzenia × obciążenie`. Ćwiczenia cardio nie wnoszą tonażu, więc zwracają `0 kg` dla tej metryki.

Wartości kalorii są uproszczonymi szacunkami przyjętymi na potrzeby projektu, ponieważ specyfikacja nie podaje wzorów:

- siłowe: `(masa użytkownika + obciążenie) × serie × powtórzenia × 0,01`;
- cardio: `masa użytkownika × czas w minutach × tętno / 1000`.

Każdy słownik ćwiczenia zawiera klucz `type` o wartości `strength` albo `cardio`. `Exercise.from_dict()` używa rejestru klas `EXERCISE_REGISTRY`, aby odtworzyć właściwą podklasę bez łańcucha instrukcji `if/elif`. Nieznany typ powoduje `ValueError`.

`WorkoutSessionManager` zarządza kolekcją ćwiczeń: umożliwia dodawanie, usuwanie i filtrowanie oraz oblicza sumę kalorii i tonaż. `RepozytoriumSesjiTreningowych` w `database.py` oddziela zapis i odczyt sesji SQLite od interfejsu CLI.

---

## 3. Kluczowy fragment kodu i uzasadnienie inżynierskie

Najważniejszym elementem jest dynamiczne wywołanie metody na elementach kolekcji. Menedżer nie musi znać klas konkretnych ćwiczeń, a dodanie nowej podklasy z własną implementacją kontraktu nie wymaga dopisywania kolejnej gałęzi warunkowej w menedżerze.

```python
def total_burn_kcal(self, user_weight_kg: float) -> float:
    return round(sum(
        exercise.calculate_burn_kcal(user_weight_kg)
        for exercise in self._exercises
    ), 2)


def total_tonnage_kg(self) -> float:
    return round(sum(
        exercise.calculate_tonnage_kg()
        for exercise in self._exercises
    ), 2)
```

Rozwiązanie łączy abstrakcję, dziedziczenie, polimorfizm i kompozycję. Reguły biznesowe są umieszczone w modelu, kolekcją zarządza menedżer, a obsługa trwałego zapisu jest wydzielona do repozytorium.

---

## 4. Weryfikacja i wyniki testów

Aktualny zestaw uruchamia się z katalogu `src` po instalacji pytest.

```text
python -m pip install -r requirements-dev.txt
python -m pytest -v
```

Poniższa tabela opisuje scenariusze z wcześniejszej wersji testów modeli.

| Nr | Scenariusz | Sprawdzany wynik |
| --- | --- | --- |
| 1 | Kontrakt abstrakcyjny i podklasy | `Exercise` nie daje się utworzyć bez implementacji metody abstrakcyjnej; podklasy liczą tonaż zgodnie ze swoim typem. |
| 2 | Polimorficzne obliczenia menedżera | Dla 70 kg użytkownika: przysiad 3×10 z obciążeniem 40 kg daje 33 kcal, bieg 30 min przy tętnie 140 bpm daje 294 kcal; menedżer sumuje 327 kcal i 1200 kg tonażu. |
| 3 | Operacje na kolekcji | Filtrowanie zwraca ćwiczenia z tonażem, a usuwanie znajduje element po ID i zgłasza, czy go usunęło. |
| 4 | Dyskryminator i round-trip JSON | Wartości `strength` i `cardio` odtwarzają właściwe podklasy; nieznany typ jest odrzucany. |
| 5 | Repozytorium sesji | Zapis, odczyt i usunięcie sesji w repozytorium zachowują strukturę agregatu. |
| 6 | Dane brzegowe | Niepoprawne serie, powtórzenia, obciążenie, czas, dystans i tętno są odrzucane. |

Przykładowe wyjście wcześniejszego skryptu:

```text
TEST 1 - test_kontrakt_abstrakcyjny_i_podklasy: OK
TEST 2 - test_polimorficzne_kalkulacje_menedzera: OK
TEST 3 - test_operacje_na_kolekcji: OK
TEST 4 - test_dyskryminator_json_i_round_trip: OK
TEST 5 - test_repozytorium_sesji_sqlite: OK
TEST 6 - test_dane_brzegowe: OK

Wszystkie 6 testów zakończone powodzeniem!
```

---

## 5. Podział pracy i historia Git

Poniższe obszary opisują dotychczasową odpowiedzialność w projekcie. Historia zawiera także zmiany współdzielone; same liczby commitów nie określają dokładnie czasu ani zakresu pracy przy każdej funkcji.

| Osoba / login Git | Główne obszary projektu | Liczba commitów w dostępnej historii |
| --- | --- | ---: |
| Dawid Mucha (`dawidmuchapk`) | Modele, walidacja, dane przykładowe oraz część zapisu i podsumowań. | 15 |
| Dawid Sałek (`dawidsalek6`) | Menu, usługi aplikacji i część warstwy zapisu/odczytu. | 16 |

----

## 6. Zadanie 4 — relacyjna baza SQLite

Warstwa trwałego zapisu została przeniesiona do wbudowanej bazy SQLite
(`src/data/fittrack.db`). `database.py` tworzy schemat i repozytorium, a
`main.py` inicjalizuje bazę przy starcie. Gdy tabela `workout_sessions` jest
pusta, istniejące sesje JSON i treningi CSV trafiają do bazy; po udanej
migracji plik sesji JSON zostaje przeniesiony do `.json.bak`. Posiłki i profil
są importowane jednorazowo, a pliki CSV pozostają bez zmian.

Schemat relacyjny obejmuje:

| Tabela | Klucz i relacja | Przechowywane dane |
| --- | --- | --- |
| `workout_sessions` | `session_id` — klucz główny | `date_str`, `athlete_name`. |
| `exercises` | `exercise_id` — klucz główny; `session_id` — klucz obcy do sesji z `ON DELETE CASCADE` | Ćwiczenia siłowe i cardio, dyskryminator typu oraz pola właściwe dla podklasy. |
| `nutrition_entries` | `nutrition_id` — klucz główny | Data posiłku, makroskładniki i kalorie. |
| `user_profile` | `profile_id` — klucz główny ograniczony do wartości 1 | Dzienne cele żywieniowe. |
| `rest_intervals` | `rest_id` — klucz główny | Data i długość ukończonego odliczania przerwy w sekundach. |
| `schema_migrations` | `migration_name` — klucz główny | Oznaczenia jednorazowych importów. |

Wartości użytkownika przekazywane do SQL są zawsze parametrami DB-API (`?`),
a nie składane do tekstu zapytania. Odczyty raportów filtrują rekordy po dacie
po stronie aplikacji, natomiast baza ma indeksy po datach treningów, posiłków
i sesji. Rejestracja ćwiczenia zapisuje je w relacji 1:N do sesji w jednej
transakcji. Klasa repozytorium w `database.py` hermetyzuje SQL, a
`sqlite3.Row` i `Exercise.from_dict()` odtwarzają polimorficzne obiekty.
`storage.py` zachowuje dotychczasowy kształt słowników używany przez usługi.

Autotesty formalnego punktu kontrolnego znajdują się w `tests/test_database.py`.
Sprawdzają odrzucenie osieroconego klucza obcego (`IntegrityError`), zapis i
odczyt agregatu, kaskadowe usuwanie oraz migrację JSON i archiwizację źródła.

---

## 7. Zadanie 4.2 — rozszerzenie FitTrack Pro (zespół 2)

Rozszerzenie bazuje na schemacie relacyjnym z poprzedniego tygodnia
(`workout_sessions` 1:N `exercises`) i istniejącym `RepozytoriumSesjiTreningowych`.
Nie dodaje równoległego magazynu danych. Operacje SQL pozostają w repozytorium,
a menu CLI udostępnia nowe funkcje.

### Wyszukiwanie parametryzowane i ochrona SQL

Metoda `wyszukaj_cwiczenia()` repozytorium zwraca ćwiczenia siłowe spełniające
jednocześnie warunek nazwy (`LIKE`), opcjonalny zakres dat sesji i minimalne
obciążenie `weight_kg`. Wszystkie wartości trafiają do `execute(sql, params)`;
fragment tekstu jest zwykłym parametrem. Sortowanie jest ograniczone białą
listą kolumn (`data`, `nazwa`, `ciezar`) i kierunków (`ASC`, `DESC`), ponieważ
identyfikatorów kolumn nie można bezpiecznie przekazać jako parametrów SQL.
Wyszukiwanie jest dostępne jako opcja 8 menu.

### Analityka relacyjna

`raport_tonazu_sesji()` wykonuje jedno zapytanie `LEFT JOIN` sesji z
ćwiczeniami, grupuje wynik po sesji i filtruje go przez `HAVING` według progu
tonażu. Tonaż to `SUM(sets * reps * weight_kg)`, a `COUNT(e.exercise_id)` nie
zalicza sztucznego wiersza z `NULL` powstałego przy `LEFT JOIN`. `COALESCE`
zamienia pustą sumę na 0, dzięki czemu raport sesji bez ćwiczeń jest czytelny.
Nie ma zagnieżdżonych odczytów SQL w pętli Pythona. Raport można wyświetlić z
opcji 9 menu.

### Transakcje i weryfikacja

Zapis kompletnej sesji w `zapisz()` obejmuje nagłówek, ewentualną aktualizację
oraz wszystkie ćwiczenia wewnątrz jednego kontekstu transakcji SQLite.
Niepowodzenie dowolnego `INSERT` zgłasza wyjątek i wycofuje również wcześniejsze
zmiany tej operacji. Obciążenie ćwiczenia siłowego ma ograniczenie `CHECK`
`weight_kg <= 1000`, zgodne z zakresem wejścia aplikacji. Wyzwalacze utrzymują
ten sam warunek także w istniejących bazach SQLite, w których tabela powstała
przed aktualizacją schematu. Nowy autotest zapisuje poprawne ćwiczenie, po czym
wymusza błąd ograniczenia na ostatnim ćwiczeniu i sprawdza, że wcześniejsza
wersja całej sesji zostaje zachowana.

Testy obejmują również dopasowanie wielokryterialne i próbę SQL Injection,
odrzucenie niezaufanej kolumny sortowania, raport `JOIN`/`GROUP BY`/`HAVING`,
`COUNT` bez wierszy ćwiczeń, `COALESCE` pustego tonażu oraz transakcyjny
`ROLLBACK` po błędzie `CHECK`. Uruchomienie:

```text
python -m pytest -v tests/test_database.py
```

We wcześniejszym uruchomieniu wszystkie 9 testów bazy danych zakończyło się powodzeniem. Prezentacja
zapowiada ponadto kontrolę ustną i Live-Patching; są to czynności wykonywane
na stanowisku podczas zajęć i nie są częścią automatycznego testu repozytorium.

### Stoper przerwy w tle

`IntervalTimerWorker` odlicza przerwę w osobnym wątku. Status i pozostały czas
są chronione przez `threading.Lock`, a `threading.Event` pozwala przerwać
oczekiwanie. Po ukończeniu worker wkłada alert do kolejki i przekazuje parę
data/czas przez kolejkę ukończonych interwałów. `main.py` odbiera te dane i
zapisuje je do tabeli `rest_intervals`; przerwane odliczanie nie jest zapisywane.
W trakcie odliczania wątek wyświetla samą liczbę pozostałych sekund co około
dwie sekundy. Gdy do końca zostaje najwyżej 10 sekund, wyświetla jednorazowe
powiadomienie; po zakończeniu pokazuje osobny alert.
Podsumowanie dnia pokazuje przerwy dla wybranej daty, a tygodniowe — ich liczbę
i łączny czas z SQLite.

### Bezpieczeństwo zapytań i analityka SQL

Wartości pochodzące od użytkownika lub z plików źródłowych są przekazywane do
`sqlite3` jako parametry `?`. Teksty SQL w repozytorium mają stałą strukturę;
nie są budowane przez interpolację wartości. Dotyczy to również zakresu dat w
`pobierz_statystyki_dzienne()`.

Metoda `pobierz_statystyki_dzienne()` prezentuje analitykę relacyjną:
wykorzystuje CTE z agregatami `GROUP BY`, `SUM` i `AVG`, a następnie łączy
dzienne zestawienia treningów i posiłków przez `JOIN`. Ćwiczenia i posiłki są
agregowane przed połączeniem, aby uniknąć zwielokrotnienia sum przy relacji
wiele-do-wielu powstałej z łączenia obu kolekcji po dacie. Filtr dat jest
parametryzowany.

---

## 8. Zadanie 5.2 — potok producent-konsument FitTrack Pro (zespół 2)

Potok wykorzystuje istniejący `IntervalTimerWorker` i zapisuje serie w tabeli
`exercises`. Producentami są rejestracja serii w CLI oraz zdarzenie ukończenia
przerwy z wątku stopera. Oba wysyłają zdarzenia do kolejki `Queue(maxsize=20)`,
a pojedynczy `SessionLogger` jest jej konsumentem i wątkiem zapisującym.

```mermaid
flowchart LR
    CLI[CLI: rejestracja serii] --> Q[Queue maxsize=20]
    Timer[IntervalTimerWorker: koniec przerwy] --> Q
    Q --> Logger[SessionLogger: walidacja i konsument]
    Logger -->|serie, paczki executemany| DB[(SQLite: exercises)]
    Logger --> Alerts[Queue alertów]
```

Zdarzenie końca przerwy jest obsłużone i zliczane przez `SessionLogger` jako
sygnał treningowy, ale samo nie tworzy ćwiczenia w bazie. Do `exercises`
zapisują się poprawne serie przesłane z CLI.
Podczas odliczania `IntervalTimerWorker` aktualizuje pozostały czas w tle,
wyświetla jego wartość liczbową co około dwie sekundy, a przy ostatnich
10 sekundach publikuje jednorazowy alert. Te komunikaty są niezależne od
zdarzenia końca interwału przekazywanego do potoku.

### Walidacja, ograniczona kolejka i zapis

Kolejka ma ograniczoną pojemność. `submit_set()` obsługuje `queue.Full` i
odkłada alert, jeśli nie może przyjąć serii. Konsument waliduje każde zdarzenie
osobno: odrzuca m.in. ujemny ciężar, zero powtórzeń, pustą nazwę i niepoprawną
datę. Wyjątek przy jednym zdarzeniu zwiększa licznik błędów pod blokadą i nie
zatrzymuje pracy wątku. `task_done()` działa w bloku `finally`.

Wątek `SessionLogger` otwiera własne połączenie SQLite z `timeout=5.0` i trybem
WAL. Serie grupuje w paczki, które zapisuje parametryzowanym
`executemany()` wewnątrz `with connection:`. Paczka jest zapisywana po osiągnięciu
konfigurowanego rozmiaru, po krótkiej bezczynności albo podczas zamykania.

### Kolejność zamykania i bilans

Przy wyjściu `main.py` najpierw zatrzymuje `IntervalTimerWorker`, następnie
odbiera i zapisuje ukończone przerwy, a potem wywołuje
`SessionLogger.shutdown()`. Potok dodaje wartownika `_STOP` na koniec kolejki,
czeka na obsłużenie wszystkich zadań przez `Queue.join()` i dołącza wątek
zapisujący. Opcja 10 CLI wyświetla liczbę zgłoszonych, zapisanych, odrzuconych
i oczekujących serii, liczbę zdarzeń stopera oraz stan konsumenta.

### Autotesty bramki

Testy stopera i potoku znajdują się obecnie w `tests/test_worker.py` oraz
`tests/test_pipeline.py`. Testy bazy są w `tests/test_database.py`.
Uruchomienie całego zestawu z katalogu `src` wymaga pakietu pytest.

```text
python -m pip install -r requirements-dev.txt
python -m pytest -v
```

W środowisku użytym do aktualizacji sprawozdania pytest nie był zainstalowany.
Nie uzyskano więc aktualnego wyniku regresji całego zestawu.

---

## 9. Zadanie 6 — profilowanie i optymalizacja FitTrack Pro (zespół 2)

### Zakres i stan projektu

Zadanie obejmuje pomiar czasu, profilowanie, agregację w Pythonie, odczyt
SQLite bez problemu N+1 oraz sprawdzenie równoważności wyników. Poniższe
pomiary wykonano na tymczasowym prototypie z 5000 syntetycznych wpisów.
Kod produkcyjny nie został w tej aktualizacji zmieniony.

### Agregacja w Pythonie

Wersja porównawcza wyznacza pary daty i nazwy ćwiczenia, a następnie dla
każdej pary ponownie przeszukuje listę wpisów. Prototyp aktualizuje sumę
tonaży w słowniku z kluczem `(data, nazwa)` podczas jednego przejścia.
Wpis wnosi do sumy `serie * powtorzenia * ciezar_kg`. Złożoność agregacji
wynosi średnio O(n). Obie wersje zwróciły identyczne słowniki.

Dane wygenerowano przez `random.Random(42)`. Czasy są medianami trzech
pomiarów `time.perf_counter()` na tym samym zbiorze. Wyniki zależą od sprzętu
i obciążenia komputera.

| Operacja | Przed | Prototyp po zmianie | Przyspieszenie |
| --- | ---: | ---: | ---: |
| Agregacja 5000 wpisów | 2055,534 ms | 1,039 ms | 1979,14× |
| Odczyt 250 sesji i 5000 ćwiczeń | 95,707 ms | 33,491 ms | 2,86× |

### Profil cProfile

Profil wersji porównawczej agregacji wskazał wielokrotne sumowanie listy.
Wybrane wiersze z `pstats` po sortowaniu według `cumtime` pochodzą z jednego
profilowanego przebiegu.

| Funkcja | ncalls | tottime | cumtime |
| --- | ---: | ---: | ---: |
| `slow` | 1 | 0,005 s | 1,634 s |
| `sum` | 3919 | 0,005 s | 1,627 s |
| generator w `slow` | 8919 | 1,622 s | 1,622 s |

### SQLite i liczba zapytań

`RepozytoriumSesjiTreningowych.pobierz_wszystkie()` pobiera sesje, a potem
wykonuje osobny odczyt ćwiczeń dla każdej sesji. Prototyp pobrał sesje i
ćwiczenia dwoma zapytaniami, po czym przypisał ćwiczenia do sesji za pomocą
słownika. Porównanie słowników zwróconych przez oba odczyty potwierdziło
zgodność danych w badanym zbiorze.

| Odczyt | Liczba zapytań SELECT |
| --- | ---: |
| Obecne repozytorium | 251 |
| Prototyp | 2 |

Indeks `idx_exercises_session` na `exercises(session_id)` już istnieje
w schemacie. W tymczasowej bazie sprawdzono plan
`EXPLAIN QUERY PLAN SELECT * FROM exercises WHERE session_id = ?`.

| Stan | Wynik planu |
| --- | --- |
| Z indeksem | `SEARCH exercises USING INDEX idx_exercises_session (session_id=?)` |
| Bez indeksu | `SCAN exercises` |

### Dalsza weryfikacja

Do ukończenia pozostaje przeniesienie agregacji i odczytu do kodu projektu,
dodanie `benchmark.py` oraz testów równoważności w pytest. Historia masy
ciała nie ma obecnie osobnej tabeli w SQLite. Po wdrożeniu należy ponownie
uruchomić `python -m pytest -v` i pomiary. Powyższe liczby opisują prototyp
pomiarowy i nie stanowią wyniku regresji gotowej implementacji.


