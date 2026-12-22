from collections.abc import Iterator
from pathlib import Path

import pytest

from database import BazaDanych, RepozytoriumSesjiTreningowych


@pytest.fixture
def baza(tmp_path: Path) -> Iterator[BazaDanych]:
    sciezka = tmp_path / "fittrack.db"
    instancja = BazaDanych(
        sciezka,
        stary_plik_treningow=None,
        stary_plik_posilkow=None,
        stary_plik_profilu=None,
        stary_plik_sesji=None
    )
    instancja.inicjalizuj()
    try:
        yield instancja
    finally:
        if instancja._polaczenie_pamieciowe is not None:
            instancja._polaczenie_pamieciowe.close()
        else:
            for plik in (sciezka, Path(f"{sciezka}-wal"), Path(f"{sciezka}-shm")):
                plik.unlink(missing_ok=True)


@pytest.fixture
def repozytorium(baza: BazaDanych) -> RepozytoriumSesjiTreningowych:
    return RepozytoriumSesjiTreningowych(baza)
