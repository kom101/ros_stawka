"""Koordynator integracji ros_stawka — pobieranie tabel, ekstrakcja stawki i reakcje."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from .api import BladApi, adres_pdf, metadane_tabeli, najnowsza_tabela, pobierz_pdf
from .const import (
    CONF_AUTO_UPDATE_HELPER,
    CONF_HELPER_ENTITY,
    CONF_ISSUE,
    CONF_NOTIFY_SERVICE,
    CONF_SCAN_INTERVAL,
    DEFAULT_AUTO_UPDATE_HELPER,
    DEFAULT_ISSUE,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LINK_TABELI,
)
from .pdf_parser import BladParsowania, parsuj_pdf

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
STORAGE_KEY_PREFIX = "ros_stawka_stan"


@dataclass(frozen=True)
class RosStawkaDane:
    """Ustrukturyzowany wynik ekstrakcji najnowszej tabeli odsetkowej."""

    table_id: int
    etykieta: str
    nazwa_emisji: str
    opis_emisji: str
    data_od: str
    seria: str
    url_pdf: str
    numer_okresu: int | None
    stawka_proc: float | None
    data_publikacji: str | None


def _data_obowiazuje(data_od: str) -> bool:
    """Czy okres nowej tabeli już się zaczął (stawka może wejść do helpera)?"""
    try:
        return dt_util.now().date() >= date.fromisoformat(data_od)
    except ValueError:
        return False


class RosStawkaKoordynator(DataUpdateCoordinator[RosStawkaDane]):
    """Cyklicznie pobiera najnowszą tabelę emisji ROS i wyciąga stawkę z PDF-a."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Inicjalizacja koordynatora i wczytanie konfiguracji wpisu."""
        self._opcje = {**entry.data, **entry.options}
        self._emisja = str(self._opcje.get(CONF_ISSUE, DEFAULT_ISSUE))
        interwal = int(self._opcje.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=interwal),
        )
        self._session = async_get_clientsession(hass)
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{STORAGE_KEY_PREFIX}_{entry.entry_id}"
        )
        self._powiadomiony_id: int | None = None

    async def async_setup(self) -> None:
        """Wczytuje zapisany stan (id tabeli, o której już powiadomiliśmy)."""
        stan = await self._store.async_load() or {}
        self._powiadomiony_id = stan.get("powiadomiony_id")

    async def _async_update_data(self) -> RosStawkaDane:
        try:
            dane = await self._async_pobierz_i_sparsuj()
        except (BladApi, BladParsowania) as err:
            raise UpdateFailed(str(err)) from err
        # Reakcje są idempotentne; ich błędy nie mogą przerywać odświeżania danych.
        try:
            await self._async_reakcja(dane)
        except Exception:  # noqa: BLE001 - siatka bezpieczeństwa dla reakcji
            _LOGGER.exception("Nieoczekiwany błąd podczas reakcji na dane tabeli")
        return dane

    async def _async_pobierz_i_sparsuj(self) -> RosStawkaDane:
        """Pobiera metadane najnowszej tabeli, jej PDF i parsuje stawkę."""
        tabela = await najnowsza_tabela(self._session, self._emisja)
        table_id = int(tabela["id"])
        meta = await metadane_tabeli(self._session, table_id)
        file_url = meta.get("file_url")
        if not file_url:
            raise BladApi(f"Tabela {table_id} nie ma pola file_url (brak PDF-a).")
        url_pdf = adres_pdf(file_url)
        pdf_bajty = await pobierz_pdf(self._session, url_pdf)
        wynik = await self.hass.async_add_executor_job(parsuj_pdf, pdf_bajty)
        return RosStawkaDane(
            table_id=table_id,
            etykieta=str(tabela.get("label", "")),
            nazwa_emisji=str(meta.get("issue_name", "")),
            opis_emisji=str(meta.get("issue_description", "")),
            data_od=str(meta.get("trade_date_from", "")),
            seria=str(meta.get("series", "")),
            url_pdf=url_pdf,
            numer_okresu=wynik.numer_okresu,
            stawka_proc=wynik.stawka_proc,
            data_publikacji=wynik.data_publikacji,
        )

    async def _async_reakcja(self, dane: RosStawkaDane) -> None:
        """Aktualizuje helper stawki (od początku okresu) i powiadamia o nowej tabeli."""
        helper = str(self._opcje.get(CONF_HELPER_ENTITY, "") or "").strip()
        auto_helper = bool(
            self._opcje.get(CONF_AUTO_UPDATE_HELPER, DEFAULT_AUTO_UPDATE_HELPER)
        )
        serwis_notify = str(self._opcje.get(CONF_NOTIFY_SERVICE, "") or "").strip()

        helper_zaktualizowany = await self._async_aktualizuj_helper(
            dane, helper, auto_helper
        )
        await self._async_obsluz_powiadomienie(
            dane, serwis_notify, helper_zaktualizowany
        )

    async def _async_aktualizuj_helper(self, dane: RosStawkaDane, helper: str, auto_helper: bool) -> bool:
        """Ustawia helper stawki, ale dopiero od początku nowego okresu."""
        if not auto_helper or not helper or dane.stawka_proc is None:
            return False
        if not _data_obowiazuje(dane.data_od):
            _LOGGER.debug(
                "Nowy okres (%s) jeszcze się nie zaczął — helper bez zmian.",
                dane.data_od,
            )
            return False
        stan = self.hass.states.get(helper)
        if stan is None:
            _LOGGER.warning("Helper %s nie istnieje — pomijam aktualizację stawki.", helper)
            return False
        if stan.state in (None, "unknown", "unavailable"):
            _LOGGER.warning("Helper %s jest niedostępny (stan: %s).", helper, stan.state)
            return False
        try:
            obecna = float(stan.state)
        except ValueError:
            _LOGGER.error("Helper %s ma nieprawidłową wartość: %r.", helper, stan.state)
            return False
        if abs(obecna - dane.stawka_proc) < 1e-9:
            return False
        await self.hass.services.async_call(
            "input_number",
            "set_value",
            {"entity_id": helper, "value": dane.stawka_proc},
            blocking=True,
        )
        _LOGGER.info(
            "Zaktualizowano helper %s: %s -> %s.",
            helper,
            obecna,
            dane.stawka_proc,
        )
        return True

    async def _async_obsluz_powiadomienie(
        self, dane: RosStawkaDane, serwis_notify: str, helper_zaktualizowany: bool
    ) -> None:
        """Wysyła powiadomienie raz na nową tabelę (pierwsze uruchomienie cicho)."""
        if self._powiadomiony_id is None:
            self._powiadomiony_id = dane.table_id
            await self._zapisz_stan()
            _LOGGER.info(
                "Pierwsze uruchomienie — inicjalizacja stanu dla tabeli %s (bez powiadomienia).",
                dane.table_id,
            )
            return
        if dane.table_id == self._powiadomiony_id:
            return
        if not serwis_notify:
            self._powiadomiony_id = dane.table_id
            await self._zapisz_stan()
            _LOGGER.info(
                "Nowa tabela %s — powiadamianie wyłączone, stan zaktualizowany.",
                dane.table_id,
            )
            return
        try:
            await self._async_wyslij_powiadomienie(
                dane, serwis_notify, helper_zaktualizowany
            )
        except Exception as err:
            _LOGGER.error(
                "Nie udało się wysłać powiadomienia o tabeli %s: %s",
                dane.table_id,
                err,
            )
            # Bez zapisu stanu — ponowna próba przy kolejnym odświeżeniu.
            return
        self._powiadomiony_id = dane.table_id
        await self._zapisz_stan()

    async def _async_wyslij_powiadomienie(
        self, dane: RosStawkaDane, serwis: str, helper_zaktualizowany: bool
    ) -> None:
        """Wysyła powiadomienie mobilne (format zgodny ze skryptem ekstrakcji)."""
        if "." not in serwis:
            raise ValueError(f"Nieprawidłowa nazwa usługi powiadamiania: {serwis}")
        if dane.stawka_proc is not None:
            stawka_tekst = f"{dane.stawka_proc:.2f}".replace(".", ",") + "%"
        else:
            stawka_tekst = "NIE UDAŁO SIĘ WYCIĄGNĄĆ — sprawdź PDF ręcznie"
        link = LINK_TABELI.format(table_id=dane.table_id)
        linie = [
            f"PKO BP opublikowało nową tabelę odsetkową dla {dane.nazwa_emisji} (ROD).",
            "",
            f"Okres: {dane.etykieta} (nr {dane.numer_okresu})",
            f"Oprocentowanie: {stawka_tekst}",
            f"Obowiązuje od: {dane.data_od}",
        ]
        if helper_zaktualizowany:
            linie.append("Helper stawki zaktualizowany automatycznie.")
        linie += ["", f"Link: {link}"]

        domena, usluga = serwis.split(".", 1)
        await self.hass.services.async_call(
            domena,
            usluga,
            {
                "title": "📜 Obligacje ROD — nowa tabela odsetkowa",
                "message": "\n".join(linie),
                "data": {
                    "tag": f"ros_tabela_{dane.table_id}",
                    "clickAction": link,
                },
            },
            blocking=True,
        )

    async def _zapisz_stan(self) -> None:
        """Zapisuje id powiadomionej tabeli w storage (przetrwa restart HA)."""
        await self._store.async_save({"powiadomiony_id": self._powiadomiony_id})