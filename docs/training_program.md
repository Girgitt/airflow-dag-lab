# Program szkolenia: Airflow 3.2.1, `dag_lib`, DAG-i dev/prod i izolacja runtime

## 1. Cel szkolenia

Celem szkolenia jest przygotowanie użytkowników do budowania DAG-ów Airflow, które można rozwijać lokalnie bez ciągłego ładowania kodu do klastra, a następnie walidować w wariancie zbliżonym do produkcji.

Po szkoleniu uczestnik powinien umieć:

- odróżnić cienki DAG od logiki biznesowej,
- pisać testy jednostkowe logiki bez importu Airflow,
- rozróżniać `dag_lib/airflow_runtime` i `dag_lib/business_runtime`,
- pracować z dwoma DAG-ami w jednym pliku (`iot_ingress_dev` i `iot_ingress`),
- używać `compose.yaml` do lokalnego warsztatu Airflow,
- przygotować external runtime przed walidacją przedwdrożeniową.

## 2. Dlaczego repo zostało rozdzielone na `dags/` i `dag_lib/`

`dags/` zawiera tylko cienki plik DAG-a. Dzięki temu łatwiej utrzymać prosty model: DAG konfiguruje scheduler, zależności tasków i wybór trybu runtime, ale nie zawiera właściwej logiki biznesowej.

`dag_lib/` zawiera kod wielokrotnego użytku:

- `dag_lib/airflow_runtime/` — kod zależny od `airflow.sdk`, connectionów i sterowników bazodanowych,
- `dag_lib/business_runtime/` — czysty Python, który może być uruchamiany przez `pytest`, `task.virtualenv` albo `task.external_python`.

Taki układ odpowiada dwóm realnym potrzebom zespołu:
1. szybkie lokalne testy jednostkowe,
2. kontrola zależności runtime w Airflow.

## 3. Dwa DAG-i w jednym pliku

Plik `dags/iot_ingress_dag.py` definiuje dwa DAG-i.

### `iot_ingress_dev`
- zawsze model 2 (`virtualenv`),
- służy do codziennego developmentu,
- pozwala szybko iterować nad business runtime bez zależności od globalnego trybu instancji.

### `iot_ingress`
- odpowiada DAG-owi „produkcyjnemu”,
- używa `IOT_INGRESS_RUNTIME_MODE=virtualenv|external`,
- służy do walidacji zachowania w dokładnie takim modelu runtime, jaki ma być aktywny na środowisku docelowym.

Dzięki temu uczestnik szkolenia widzi jeden plik DAG-a, wspólne ustawienia schedulera i dwa różne konteksty użycia bez rozjeżdżania się dekoratorów.

## 4. Pipeline szkoleniowy `iot_ingress`

Pipeline realizuje wariant EL(t):

```text
source DB
  -> target.stage.iot_raw_measurements
  -> target.result.iot_hourly_metrics
```

Kolejne taski:

1. `setup_demo_data_task`
   - tworzy schematy i dane przykładowe,
   - działa w Airflow runtime.

2. `load_source_to_stage_task`
   - czyta z bazy źródłowej,
   - zapisuje dane do tabeli stage,
   - zwraca mały `dict` z podsumowaniem.

3. `build_transform_plan_task`
   - działa w izolowanym business runtime,
   - waliduje i tworzy plan transformacji.

4. `apply_transform_task`
   - wykonuje SQL transformujący po stronie docelowej bazy.

## 5. Local unit tests: pierwszy tor pracy

Najpierw uczestnik powinien nauczyć się testować business runtime bez Airflow.

Uruchomienie:

```bash
scripts/create_local_venv.sh python3.11
scripts/download_iot_wheelhouse.sh
scripts/install_local_dev_requirements.sh
. .venv/bin/activate
pytest
```

W testach:
- używany jest fixture `tests/fixtures/iot_ingress/basic/stage_summary.json`,
- testowana jest logika `dag_lib.business_runtime.iot_ingress.transform_plan`,
- sprawdzane są zarówno ścieżki happy path, no-op, jak i błąd walidacji okna czasowego.

To jest podstawowy wzorzec szkoleniowy: **najpierw zwykły Python, potem Airflow**.

### Dlaczego dodaliśmy skrypty local-dev

PyCharm potrafi wygodnie utworzyć venv z poziomu IDE, ale w VSCode i w pracy terminalowej wygodniej mieć jawny workflow repo:

- `scripts/create_local_venv.sh <python-command>` — tworzy `.venv`,
- `scripts/install_local_dev_requirements.sh` — instaluje runtime + dev dependencies z wheelhouse i wykonuje editable install repo.

To zmniejsza różnice między IDE i upraszcza szkolenie: wszyscy uczestnicy wykonują te same komendy.

## 6. `iot_ingress_dev`: drugi tor pracy

`iot_ingress_dev` to DAG do codziennej pracy deweloperskiej.

Dlaczego zawsze `virtualenv`:
- unika niespodzianek wynikających z globalnego trybu instancji,
- uczy modelu 2,
- pozwala od razu sprawdzić wheelhouse, requirements i cache venv.

Uczestnik powinien po zmianie business runtime:
1. uruchomić `pytest`,
2. uruchomić `iot_ingress_dev`,
3. dopiero potem przechodzić do walidacji przedwdrożeniowej.

## 7. `iot_ingress`: trzeci tor pracy

`iot_ingress` to DAG używany do walidacji środowiskowej.

### Tryb `virtualenv`
W `.env`:

```env
IOT_INGRESS_RUNTIME_MODE=virtualenv
```

Po zmianie `.env` przeładuj komponenty Airflow odpowiedzialne za parsowanie DAG-ów:

```bash
docker compose up -d --force-recreate airflow-scheduler airflow-dag-processor airflow-api-server
```

Uruchom `iot_ingress` i zweryfikuj, że „produkcyjny” DAG działa również w modelu 2.

### Tryb `external`
W `.env`:

```env
IOT_INGRESS_RUNTIME_MODE=external
IOT_INGRESS_EXTERNAL_PYTHON=/opt/airflow/task-venvs/iot_ingress/prod/bin/python
```

Ponownie przeładuj komponenty parsujące DAG-i i uruchom `iot_ingress`.

To daje zespołowi możliwość sprawdzenia zachowania tego samego DAG-a w modelu, który ma być później użyty na środowisku docelowym.

## 8. Przygotowanie external runtime

External runtime przygotowuje:

```bash
docker compose run --rm airflow-cli bash scripts/prepare_external_venv.sh
```

Skrypt:
- tworzy venv pod stałą ścieżką `.../iot_ingress/prod`,
- instaluje requirements z wheelhouse,
- uruchamia smoke test importu `dag_lib.business_runtime.iot_ingress.transform_plan`,
- podmienia katalog docelowy dopiero po pozytywnym smoke teście.

Ważna zasada operacyjna:
- uruchamiaj ten skrypt tylko wtedy, gdy external runtime nie jest równolegle używany przez task.

## 9. Compose krok po kroku

### 9.1. Przygotowanie

```bash
scripts/prepare_for_docker.sh
scripts/download_iot_wheelhouse.sh
```

`scripts/prepare_for_docker.sh`:
- tworzy brakujące katalogi bind mountów,
- ustawia prawa zapisu dla `logs`, `.local/task-venvs` i `.local/venv-cache`,
- pilnuje `.env`,
- sprawdza auth seed `config/simple_auth_manager_passwords.json`,
- sprawdza Docker/Compose i wheelhouse.

To jest ważne operacyjnie, bo w tym repo realnie wystąpiły już błędy:
- brak zapisu do `/opt/airflow/logs/...`,
- brak zapisu do `/opt/airflow/venv-cache/...`.

### 9.2. Inicjalizacja

```bash
scripts/start_local_airflow.sh
```

Ten workflow:
- najpierw uruchamia `scripts/prepare_for_docker.sh`,
- wykonuje `docker compose up airflow-init`,
- po sukcesie startuje podstawowe usługi Airflow.

Sam krok `airflow-init`:
- migruje bazę metadanych Airflow,
- zakłada connectiony `iot_source_db` i `iot_target_db`.

W tym repo login do lokalnego UI/API nie jest seedowany komendą `airflow users create`.
Stack działa na `SimpleAuthManager`, więc konto `airflow/airflow` pochodzi z:
- `AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_USERS=airflow:admin`
- `config/simple_auth_manager_passwords.json`
- kroku `airflow-init`, który kopiuje seed haseł do współdzielonego wolumenu runtime `/opt/airflow/auth`

Jeżeli chcesz później wystartować tylko usługi Airflow bez pełnego helpera, możesz użyć ręcznie:

```bash
docker compose up -d airflow-api-server airflow-scheduler airflow-dag-processor airflow-triggerer
```

### 9.4. UI

```text
http://localhost:8080
```

Login: `airflow`  
Hasło: `airflow`

Szybka walidacja auth:

```bash
curl -sS -X POST http://localhost:8080/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"username":"airflow","password":"airflow"}'
```

Oczekiwany wynik: JSON z `access_token` i kod HTTP `201`.

Jeżeli dostajesz `401`, sprawdź:
- czy `docker compose up airflow-init` zakończył się sukcesem,
- czy `config/simple_auth_manager_passwords.json` zawiera `{"airflow":"airflow"}`,
- czy działa `airflow-api-server`,
- czy request trafia na `/auth/token` z poprawnym JSON-em logowania.

### 9.5. Miękki reload DAG-ów po zmianie kodu

Po zmianie plików DAG-a albo helperów wykorzystywanych przy parsowaniu uruchom:

```bash
scripts/reload_airflow_dags.sh
```

Skrypt restartuje:
- `airflow-dag-processor`
- `airflow-scheduler`
- `airflow-api-server`

Po tym:
1. odśwież UI,
2. upewnij się, że DAG został przeparsowany,
3. uruchom nowy run zamiast interpretować stare logi.

## 10. Przebieg szkolenia

### Etap 1 — anatomia repo
Uczestnik rozpoznaje:
- `dags/iot_ingress_dag.py`,
- `dag_lib/airflow_runtime`,
- `dag_lib/business_runtime`,
- wheelhouse i requirements,
- testy fixture-based.

### Etap 2 — lokalne testy
Uczestnik modyfikuje `transform_plan.py`, uruchamia `pytest` i interpretuje wynik.

### Etap 3 — development DAG
Uczestnik uruchamia `iot_ingress_dev` i widzi stabilny model 2.

### Etap 4 — prod DAG w modelu 2
Uczestnik uruchamia `iot_ingress` z `IOT_INGRESS_RUNTIME_MODE=virtualenv`.

### Etap 5 — przygotowanie external runtime
Uczestnik uruchamia `scripts/prepare_external_venv.sh` przez `airflow-cli`.

### Etap 6 — prod DAG w modelu 3
Uczestnik przełącza `IOT_INGRESS_RUNTIME_MODE=external`, przeładowuje komponenty Airflow i uruchamia `iot_ingress`.

### Etap 7 — wniosek operacyjny
Przed synchronizacją zmian do środowiska produkcyjnego uczestnik ma wykonać:
- local unit tests,
- `iot_ingress_dev`,
- `iot_ingress` w modelu docelowym.

## 11. Konfiguracja IDE

### PyCharm
- interpreter: `./.venv/bin/python`,
- test runner: `pytest`,
- working directory: repo root,
- edycja business runtime w `dag_lib/business_runtime/...`.

### VSCode
- przygotowanie środowiska:
  ```bash
  scripts/create_local_venv.sh python3.11
  scripts/download_iot_wheelhouse.sh
  scripts/install_local_dev_requirements.sh
  ```
- interpreter: `./.venv/bin/python`,
- `pytest` jako test runner,
- `python.analysis.extraPaths` ustawione na `.`.

### PyCharm
- można użyć kreatora IDE,
- ale dla spójności szkoleniowej rekomendowany jest ten sam CLI workflow co w VSCode.

## 12. Reguły code review

1. DAG nie wykonuje IO na poziomie importu.
2. `dag_lib/business_runtime/` nie importuje `airflow.*`.
3. Connectiony i sekrety są odczytywane wyłącznie w `dag_lib/airflow_runtime/`.
4. Duże dane nie przechodzą przez XCom.
5. Transformacja SQL działa po stronie bazy docelowej.
6. Requirements business runtime są jawne i wersjonowane.
7. Wheelhouse i external runtime mają własny, jawny lifecycle.
