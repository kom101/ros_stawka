"""Integracja ros_stawka — stawka odsetkowa obligacji ROD z tabel PKO BP."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import DOMAIN, PLATFORMS
from .coordinator import RosStawkaKoordynator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Uruchamia integrację dla wpisu konfiguracyjnego."""
    koordynator = RosStawkaKoordynator(hass, entry)
    await koordynator.async_setup()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = koordynator

    try:
        await koordynator.async_config_entry_first_refresh()
    except UpdateFailed as err:
        raise ConfigEntryNotReady(
            f"Nie udało się pobrać danych z PKO BP: {err}"
        ) from err

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Wyłącza integrację dla wpisu konfiguracyjnego."""
    unload_ok = await hass.config_entries.async_forward_entry_unload(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok