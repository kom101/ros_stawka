"""Parsowanie PDF-a tabeli odsetkowej (pypdf — czysty Python, bez pdftotext)."""
from __future__ import annotations

import io
from dataclasses import dataclass

from pypdf import PdfReader

from .const import RE_OKRES, RE_PUBLIKACJA, RE_STAWKA


class BladParsowania(Exception):
    """Błąd odczytu lub parsowania PDF-a."""


@dataclass(frozen=True)
class WynikParsowania:
    """Wynik ekstrakcji danych z PDF-a tabeli odsetkowej."""

    stawka_proc: float | None
    numer_okresu: int | None
    data_publikacji: str | None


def parsuj_pdf(pdf_bajty: bytes) -> WynikParsowania:
    """Wyciąga stawkę, numer okresu i datę publikacji z bajtów PDF-a.

    Funkcja jest synchroniczna — koordynator uruchamia ją w executorze,
    żeby nie blokować pętli zdarzeń.
    """
    try:
        reader = PdfReader(io.BytesIO(pdf_bajty))
        tresc = "".join(
            (str(page.extract_text() or "")) + "\n" for page in reader.pages
        )
    except Exception as err:  # pypdf rzuca różne niskopoziomowe błędy
        raise BladParsowania(f"Nie udało się odczytać PDF-a: {err}") from err

    match_stawka = RE_STAWKA.search(tresc)
    match_okres = RE_OKRES.search(tresc)
    match_publikacja = RE_PUBLIKACJA.search(tresc)

    return WynikParsowania(
        stawka_proc=(
            float(match_stawka.group(1).replace(",", ".")) if match_stawka else None
        ),
        numer_okresu=int(match_okres.group(1)) if match_okres else None,
        data_publikacji=match_publikacja.group(1) if match_publikacja else None,
    )