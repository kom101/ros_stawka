# ROS — stawka odsetkowa (integracja niestandardowa)

Integracja monitoruje tabele odsetkowe obligacji rodzinnych (ROD, emisje ROS)
publikowane przez PKO BP, wyciąga stawkę z PDF-a tabeli i automatycznie
aktualizuje helper stawki używany przez automatyzacje naliczania odsetek.

## Co robi

- co konfigurowalny interwał odpytuje publiczne API PKO BP o tabel odsetkowych emisji (np. `ros1232`),
- pobiera PDF najnowszej tabeli i wyciąga z niego: stawkę w bieżącym okresie, numer okresu i datę publikacji (biblioteka `pypdf`, bez `pdftotext`),
- wystawia sensory: `sensor.oprocentowanie_ros` (procenty) i `sensor.tabela_odsetkowa_ros` (okres),
- przy nowej tabeli wysyła powiadomienie mobilne (raz na tabelę, stan zapamiętany w storage — przetrwa restart),
- od początku nowego okresu aktualizuje helper `input_number` ze stawką z PDF-a (idempotentnie, porównując bieżącą wartość).

Pierwsze uruchomienie tylko inicjalizuje stan (bez powiadomienia) — jak w wariancie skryptowym.

## Instalacja

**Wariant A — HACS (repozytorium własne):**

1. Umieść katalog `custom_components/ros_stawka` w repozytorium git wraz z `hacs.json` w katalogu głównym.
2. W HACS: ⋮ → Custom repositories → dodaj URL repozytorium, kategoria „Integration".
3. Zainstaluj integrację „ROS — stawka odsetkowa" z listy HACS.
4. Zrestartuj Home Assistant (instalacja zależności `pypdf` następuje przy starcie).

**Wariant B — ręcznie:**

1. Skopiuj katalog `ros_stawka` do `config/custom_components/` na hoście HA.
2. Zrestartuj Home Assistant.

## Konfiguracja

Ustawienia → Urządzenia i usługi → Dodaj integrację → „ROS — stawka odsetkowa":

| Pole | Domyślne | Opis |
| --- | --- | --- |
| Identyfikator emisji | `ros1232` | emisja z listy PKO BP (np. `ros1232`) |
| Interwał odświeżania | `3600` | w sekundach, 300–86400 |
| Usługa powiadamiania | `notify.mobile_app_s26` | format `domena.usługa`; puste = wyłączone |
| Helper stawki | `input_number.oprocentowanie_obligacji_rod` | puste = wyłączone |
| Auto-aktualizacja helpera | włączone | helper aktualizowany dopiero od początku nowego okresu |

Opcje (interwał, powiadamianie, helper) można zmienić później: Ustawienia →
Urządzenia i usługi → ROS — stawka odsetkowa → Konfiguruj. Po zapisaniu wpis
przeładowuje się automatycznie.

## Uwagi

- Emisja jest przypisana do wpisu konfiguracyjnego (unique_id = identyfikator emisji);
  zmianę emisji wykonuje się przez usunięcie i ponowne dodanie integracji.
- Helper musi istnieć w chwili konfiguracji i musi być encją `input_number`.
- Błędy wysyłki powiadomienia nie blokują odświeżania — stan nie jest zapisywany,
  więc kolejna próba następuje przy kolejnym odświeżeniu.