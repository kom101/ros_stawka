"""Klient publicznego API PKO BP — tabele odsetkowe obligacji skarbowych."""
from __future__ import annotations

import json
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import API_FILTER_OPTIONS, API_TABLE_SEARCH, PKO_BASE

NAGLOWKI = {
    "User-Agent": "Mozilla/5.0 (Home Assistant; ros_stawka)",
    "Accept": "application/json",
}
TIMEOUT = ClientTimeout(total=60)


class BladApi(Exception):
    """Błąd API PKO BP lub błąd sieciowy."""


async def _get_json(session: ClientSession, url: str) -> Any:
    """Pobiera i dekoduje odpowiedź JSON."""
    try:
        async with session.get(url, headers=NAGLOWKI, timeout=TIMEOUT) as resp:
            resp.raise_for_status()
            raw = await resp.text()
    except ClientError as err:
        raise BladApi(f"Błąd sieci pod adresem {url}: {err}") from err
    try:
        return json.loads(raw)
    except json.JSONDecodeError as err:
        raise BladApi(f"Odpowiedź nie jest poprawnym JSON: {url}") from err


async def lista_tabel(session: ClientSession, emisja: str) -> list[dict[str, Any]]:
    """Zwraca listę tabel [{id, label}] dla wskazanej emisji (np. ros1232)."""
    dane = await _get_json(session, API_FILTER_OPTIONS)
    if not isinstance(dane, list):
        raise BladApi("Nieoczekiwany format listy emisji (oczekiwano listy).")
    for wpis in dane:
        if isinstance(wpis, dict) and wpis.get("id") == emisja:
            return wpis.get("tables") or []
    raise BladApi(f"Nie znaleziono emisji '{emisja}' na liście emisji PKO BP.")


async def metadane_tabeli(session: ClientSession, table_id: int) -> dict[str, Any]:
    """Zwraca metadane tabeli (issue_name, trade_date_from, file_url itd.)."""
    dane = await _get_json(session, f"{API_TABLE_SEARCH}?table_id={table_id}")
    if not isinstance(dane, dict):
        raise BladApi(f"Nieoczekiwany format metadanych dla tabeli {table_id}.")
    return dane


async def najnowsza_tabela(session: ClientSession, emisja: str) -> dict[str, Any]:
    """Zwraca tabelę o najnowszym dacie początku okresu (z etykiety 'OD -> DO')."""
    tabele = await lista_tabel(session, emisja)
    if not tabele:
        raise BladApi(f"Emisja '{emisja}' nie ma żadnych tabel.")
    return max(tabele, key=lambda tabela: str(tabela.get("label", "")).split(" ")[0])


def adres_pdf(file_url: str) -> str:
    """Rozwiązuje względną ścieżkę PDF-a z metadanych do pełnego URL-a."""
    if str(file_url).startswith("/"):
        return f"{PKO_BASE}{file_url}"
    return str(file_url)


async def pobierz_pdf(session: ClientSession, url: str) -> bytes:
    """Pobiera bajty PDF-a tabeli odsetkowej."""
    try:
        async with session.get(url, headers=NAGLOWKI, timeout=TIMEOUT) as resp:
            resp.raise_for_status()
            return await resp.read()
    except ClientError as err:
        raise BladApi(f"Błąd sieci podczas pobierania PDF-a {url}: {err}") from err