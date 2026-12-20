# ros_stawka — integracja Home Assistant

Niestandardowa integracja HA monitorująca tabele odsetkowe obligacji rodzinnych (ROD, emisje ROS) publikowane przez PKO BP. Wyciąga stawkę z PDF-a tabeli (biblioteka `pypdf`) i automatycznie aktualizuje helper stawki używany przez automatyzacje naliczania odsetek.

## Instalacja przez HACS

1. HACS → ⋮ → **Custom repositories** → dodaj ten adres repozytorium, kategoria **„Integration"**.
2. Zainstaluj integrację **„ROS — stawka odsetkowa"**.
3. Zrestartuj Home Assistant (instalacja zależności `pypdf` następuje przy starcie).

## Konfiguracja

Ustawienia → Urządzenia i usługi → Dodaj integrację → „ROS — stawka odsetkowa".
Pełna dokumentacja pól i zachowania: [custom_components/ros_stawka/README.md](custom_components/ros_stawka/README.md).

## Źródło danych

Publiczne API PKO BP (`pkobp.pl/api/modules/`) + PDF tabeli odsetkowej publikowanej przez Ministerstwo Finansów.