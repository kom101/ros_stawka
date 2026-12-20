"""Config flow integracji ros_stawka (dodawanie oraz opcje przez UI)."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_AUTO_UPDATE_HELPER,
    CONF_HELPER_ENTITY,
    CONF_ISSUE,
    CONF_NOTIFY_SERVICE,
    CONF_SCAN_INTERVAL,
    DEFAULT_AUTO_UPDATE_HELPER,
    DEFAULT_HELPER_ENTITY,
    DEFAULT_ISSUE,
    DEFAULT_NOTIFY_SERVICE,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)


def _schema_scan_interval() -> vol.All:
    """Schema walidacji pola interwału odświeżania."""
    return vol.All(
        vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)
    )


def _schema_dodawania() -> vol.Schema:
    """Schema formularza dodawania integracji."""
    return vol.Schema(
        {
            vol.Required(CONF_ISSUE, default=DEFAULT_ISSUE): str,
            vol.Optional(
                CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
            ): _schema_scan_interval(),
            vol.Optional(
                CONF_NOTIFY_SERVICE, default=DEFAULT_NOTIFY_SERVICE
            ): str,
            vol.Optional(CONF_HELPER_ENTITY, default=DEFAULT_HELPER_ENTITY): str,
            vol.Optional(
                CONF_AUTO_UPDATE_HELPER, default=DEFAULT_AUTO_UPDATE_HELPER
            ): bool,
        }
    )


def _schema_opcji(obecne: dict[str, Any]) -> vol.Schema:
    """Schema formularza opcji (emisja jest przypisana do wpisu — bez tego pola)."""
    return vol.Schema(
        {
            vol.Optional(
                CONF_SCAN_INTERVAL,
                default=obecne.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): _schema_scan_interval(),
            vol.Optional(
                CONF_NOTIFY_SERVICE,
                default=obecne.get(CONF_NOTIFY_SERVICE, DEFAULT_NOTIFY_SERVICE),
            ): str,
            vol.Optional(
                CONF_HELPER_ENTITY,
                default=obecne.get(CONF_HELPER_ENTITY, DEFAULT_HELPER_ENTITY),
            ): str,
            vol.Optional(
                CONF_AUTO_UPDATE_HELPER,
                default=obecne.get(CONF_AUTO_UPDATE_HELPER, DEFAULT_AUTO_UPDATE_HELPER),
            ): bool,
        }
    )


def _waliduj_helper(hass: HomeAssistant, helper: str) -> str | None:
    """Zwraca kod błędu, jeśli helper jest nieprawidłowy (None oznacza OK)."""
    if not helper:
        return None
    if hass.states.get(helper) is None:
        return "helper_not_found"
    if not helper.startswith("input_number."):
        return "helper_wrong_domain"
    return None


class RosStawkaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow — konfiguracja integracji przez UI."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> RosStawkaOpcjeFlow:
        """Zwraca options flow dla tego wpisu konfiguracyjnego."""
        return RosStawkaOpcjeFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Formularz dodawania: emisja, interwał, powiadamianie, helper."""
        errors: dict[str, str] = {}
        if user_input is not None:
            emisja = str(user_input.get(CONF_ISSUE, "")).strip()
            helper = str(user_input.get(CONF_HELPER_ENTITY, "")).strip()
            serwis = str(user_input.get(CONF_NOTIFY_SERVICE, "")).strip()

            if not emisja:
                errors["base"] = "issue_required"
            blad_helpera = _waliduj_helper(self.hass, helper)
            if blad_helpera is not None:
                errors["base"] = blad_helpera
            if serwis and "." not in serwis:
                errors["base"] = "notify_invalid"

            if not errors:
                user_input[CONF_ISSUE] = emisja
                user_input[CONF_HELPER_ENTITY] = helper
                user_input[CONF_NOTIFY_SERVICE] = serwis
                await self.async_set_unique_id(emisja)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"ROS — {emisja}", data=user_input
                )

        return self.async_show_form(
            step_id="user", data_schema=_schema_dodawania(), errors=errors
        )


class RosStawkaOpcjeFlow(OptionsFlowWithReload):
    """Options flow — zmiana interwału, powiadamiania i helpera.

    Dziedziczy po OptionsFlowWithReload, więc HA automatycznie przeładowuje
    wpis po zapisaniu zmienionych opcji (bez własnych update listenerów).
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Formularz opcji z wartościami obecnie używanymi w wpisie."""
        errors: dict[str, str] = {}
        obecne = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            helper = str(user_input.get(CONF_HELPER_ENTITY, "")).strip()
            serwis = str(user_input.get(CONF_NOTIFY_SERVICE, "")).strip()
            blad_helpera = _waliduj_helper(self.hass, helper)
            if blad_helpera is not None:
                errors["base"] = blad_helpera
            if serwis and "." not in serwis:
                errors["base"] = "notify_invalid"
            if not errors:
                user_input[CONF_HELPER_ENTITY] = helper
                user_input[CONF_NOTIFY_SERVICE] = serwis
                return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init", data_schema=_schema_opcji(obecne), errors=errors
        )