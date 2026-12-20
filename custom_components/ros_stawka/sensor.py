"""Encje sensory integracji ros_stawka."""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import RosStawkaDane, RosStawkaKoordynator

OPISY: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="oprocentowanie",
        name="Oprocentowanie ROS",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        icon="mdi:percent",
    ),
    SensorEntityDescription(
        key="tabela",
        name="Tabela odsetkowa ROS",
        icon="mdi:file-document-outline",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Dodaje sensory oparte na koordynatorze integracji."""
    koordynator: RosStawkaKoordynator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(RosStawkaSensor(koordynator, opis) for opis in OPISY)


class RosStawkaSensor(CoordinatorEntity[RosStawkaDane], SensorEntity):
    """Sensor odczytujący dane najnowszej tabeli z koordynatora."""

    _attr_has_entity_name = False

    def __init__(
        self, koordynator: RosStawkaKoordynator, opis: SensorEntityDescription
    ) -> None:
        """Inicjalizacja sensora powiązanego z koordynatorem."""
        super().__init__(koordynator)
        self.entity_description = opis
        self._attr_name = opis.name
        self._attr_unique_id = f"{koordynator.config_entry.entry_id}_{opis.key}"

    @property
    def native_value(self) -> str | float | None:
        """Zwraca stawkę (oprocentowanie) albo etykietę okresu tabeli."""
        dane = self.coordinator.data
        if dane is None:
            return None
        if self.entity_description.key == "oprocentowanie":
            return dane.stawka_proc
        return dane.etykieta or None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Kontekst tabeli: id, emisja, okres, publikacja, link do PDF."""
        dane = self.coordinator.data
        if dane is None:
            return {}
        return {
            "table_id": dane.table_id,
            "nazwa_emisji": dane.nazwa_emisji,
            "opis_emisji": dane.opis_emisji,
            "data_od": dane.data_od,
            "seria": dane.seria,
            "numer_okresu": dane.numer_okresu,
            "data_publikacji": dane.data_publikacji,
            "url_pdf": dane.url_pdf,
        }