from pipeline import SessionLogger


def test_potok_zapisuje_poprawna_serie(baza):
    logger = SessionLogger(baza.sciezka_bazy, flush_interval=0.01)
    logger.start()
    try:
        assert logger.submit_set(
            name="Przysiad", sets=3, reps=8, weight_kg=40, date_str="2026-12-15"
        )
    finally:
        logger.shutdown()

    assert logger.snapshot()["zapisane"] == 1
    with baza.polaczenie() as polaczenie:
        assert polaczenie.execute("SELECT COUNT(*) FROM exercises").fetchone()[0] == 1


def test_potok_odrzuca_nieprawidlowa_serie(baza):
    logger = SessionLogger(baza.sciezka_bazy, flush_interval=0.01)
    logger.start()
    assert logger.submit_set(
        name="Przysiad", sets=3, reps=0, weight_kg=40, date_str="2026-12-15"
    )
    logger.shutdown()

    assert logger.snapshot()["zapisane"] == 0
    assert logger.snapshot()["odrzucone"] == 1
