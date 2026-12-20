"""Stałe integracji ros_stawka (stawka odsetkowa obligacji ROS z tabel PKO BP)."""
from __future__ import annotations

import re
from datetime import timedelta

DOMAIN = "ros_stawka"

# Platformy encji obsługiwane przez integrację.
PLATFORMS = ["sensor"]

# Klucze konfiguracji (config entry / options).
CONF_ISSUE = "issue"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_NOTIFY_SERVICE = "notify_service"
CONF_HELPER_ENTITY = "helper_entity"
CONF_AUTO_UPDATE_HELPER = "auto_update_helper"

# Wartości domyślne.
DEFAULT_ISSUE = "ros1232"
DEFAULT_SCAN_INTERVAL = 3600  # sekundy
DEFAULT_NOTIFY_SERVICE = "notify.mobile_app_s26"
DEFAULT_HELPER_ENTITY = "input_number.oprocentowanie_obligacji_rod"
DEFAULT_AUTO_UPDATE_HELPER = True

# Minimalny / maksymalny interwał odświeżania (sekundy).
MIN_SCAN_INTERVAL = 300
MAX_SCAN_INTERVAL = 86400

# Publiczne API PKO BP (bez klucza; JSON zwraca metadane, stawka jest tylko w PDF).
PKO_BASE = "https://www.pkobp.pl"
API_FILTER_OPTIONS = f"{PKO_BASE}/api/modules/treasury-bond-table-filter-options"
API_TABLE_SEARCH = f"{PKO_BASE}/api/modules/treasury-bond-table-search"

# Domyślny interwał jako timedelta (używany przez koordynator).
DEFAULT_UPDATE_INTERVAL = timedelta(seconds=DEFAULT_SCAN_INTERVAL)

# Link do tabeli na portalu obligacjeskarbowe.pl (używany w powiadomieniu).
LINK_TABELI = "https://www.obligacjeskarbowe.pl/tabela-odsetkowa?table_id={table_id}"

# Wzorce dla treści PDF-a (elastyczne spacje; polski format stawki to np. "19,15%").
RE_STAWKA = re.compile(
    r"Oprocentowanie w bieżącym okresie:\s*([0-9]+(?:[.,][0-9]+)?)\s*%", re.IGNORECASE
)
RE_OKRES = re.compile(r"Okres odsetkowy:\s*([0-9]+)", re.IGNORECASE)
RE_PUBLIKACJA = re.compile(r"Warszawa,\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", re.IGNORECASE)