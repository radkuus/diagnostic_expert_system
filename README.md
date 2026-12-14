# System ekspertowy FC/BC

## Cel i treść zadania

> System diagnostyczny implementuje na wspólnej bazie reguł dwa mechanizmy wnioskowania — w przód i wstecz — z możliwością przełączenia strategii z poziomu interfejsu. Należy zaprojektować jedną, wspólną reprezentację wiedzy obsługiwaną przez oba silniki wnioskujące. Analizie podlega liczba odwiedzonych reguł i kroków wnioskowania dla obu strategii w funkcji rozmiaru i struktury bazy wiedzy. Celem jest wykazanie, w jakich warunkach każda ze strategii jest efektywniejsza od drugiej.

Konwencje: **FC** = wnioskowanie w przód (progresywne, sterowane faktami); **BC** = wnioskowanie wstecz (regresywne, sterowane hipotezą).

## Instalacja i uruchomienie

Z katalogu głównego projektu (Python ≥ 3.11):

```text
python -m venv .venv
.venv/bin/activate          # Linux: source .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pytest
python -m expert.benchmark
python -m streamlit run app.py
```

## Architektura

| Plik | Rola |
| --- | --- |
| `expert/kb.py` | wspólna reprezentacja wiedzy: `Rule`, `KnowledgeBase`, `kb_from_dict`, `load_kb` |
| `data/diagnostic_kb.json` | baza domenowa: usterki sprzętu komputerowego (16 reguł, 6 diagnoz, 16 objawów) |
| `expert/engines.py` | mechanizm wnioskujący: `forward_chain`, `backward_chain`, `ENGINES` |
| `expert/generator.py` | generator warstwowych baz testowych (trzy presety) |
| `expert/benchmark.py` | eksperymenty, agregacja median, zapis CSV (CLI) |
| `app.py` | interfejs Streamlit: diagnostyka z przełącznikiem FC/BC oraz wykresy benchmarku |
| `tests/test_engines.py` | testy: przypadki domenowe, zgodność silników na bazach generowanych, bazy z cyklami |
| `results/` | pliki CSV tworzone przez `python -m expert.benchmark` |

Zależności modułów (bez cykli): `kb.py` nie importuje modułów pakietu; `engines.py` i `generator.py` importują tylko `kb`; `benchmark.py` importuje `engines` i `generator`; `app.py` importuje `kb`, `engines`, `generator` i `benchmark`. Wiedza jest oddzielona od mechanizmu wnioskowania, więc zmiana reguł w JSON nie wymaga zmiany kodu.

## Reprezentacja wiedzy i format JSON

Fakty to atomy-napisy, a reguły to klauzule Horna: przesłanki połączone AND i jedna konkluzja, bez negacji. Kilka reguł z tą samą konkluzją realizuje alternatywę (OR). Obowiązuje założenie świata zamkniętego: fakt niepodany i niewyprowadzony jest fałszywy. Oba silniki pracują bezpośrednio na tym samym obiekcie `KnowledgeBase`, który raz buduje dwa indeksy:

- `by_conclusion[f]` – reguły z konkluzją `f` (korzysta z niego BC),
- `by_condition[f]` – reguły z przesłanką `f` (korzysta z niego FC).

Format pliku JSON: obiekt z polami `name`, `goals` (lista diagnoz) i `rules`; każda reguła ma `id`, `conditions` (lista przesłanek) i `conclusion`. Identyfikatory faktów i reguł są w ASCII (snake_case). Objawy to przesłanki, których żadna reguła nie konkluduje.

## Definicje metryk

| Metryka | FC | BC |
| --- | --- | --- |
| `visited_rules_count` | +1 za każdą parę: fakt zdjęty z kolejki i reguła z tym faktem wśród przesłanek | +1 za każdą regułę kandydacką rozpatrzoną dla rozwijanego podcelu |
| `inference_steps` | +1 za każdy nowy wyprowadzony fakt | +1 za każde rozwinięcie podcelu |
| `fired_rule_ids` | reguły, których wszystkie przesłanki są spełnione | reguły, których wszystkie przesłanki udowodniono |

Krok wnioskowania to jeden fakt przetworzony przez silnik: w FC wyprowadzony, w BC zbadany.

### Przykład referencyjny

Baza (w kolejności listy): R1: a, b → c; R2: d → g; R3: c → g; R4: a → e. Fakty startowe `a, b`, hipoteza `g`.

- **FC:** `visited_rules_count=4`, `inference_steps=3`, `fired_rule_ids=["R4", "R1", "R3"]`, `goals_proven=["g"]`, `final_facts={a, b, c, e, g}`.
- **BC:** `visited_rules_count=3`, `inference_steps=3`, `fired_rule_ids=["R1", "R3"]`, `goals_proven=["g"]`, `final_facts={a, b, c, g}`.

## Presety i eksperymenty

Generator tworzy warstwowy DAG: objawy → warstwy faktów pośrednich → diagnozy, z dokładnie `n_rules` regułami. Trzy presety dają kontrastowe struktury (`n` = liczba reguł):

| Klucz | Nazwa | depth | and_deg | n_goals | n_base | n_obs | n_query | provable |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `wide` | Szeroka z dystraktorami | 2 | (1, 2) | max(2, n//4) | max(4, n//4) | round(0.7 * max(4, n//4)) | 1 | True |
| `many_goals` | Wiele hipotez, mało objawów | 3 | (1, 2) | max(5, n//3) | max(6, n//5) | 3 | 0 | False |
| `deep` | Głęboki łańcuch | max(2, n//3) | (1, 1) | 1 | 3 | 1 | 1 | True |

`depth` – liczba warstw reguł; `and_deg` – zakres liczby przesłanek reguły; `n_goals` – liczba diagnoz; `n_base` – liczba objawów; `n_obs` – liczba losowych objawów podanych jako fakty startowe; `n_query` – liczba sprawdzanych hipotez (0 = wszystkie diagnozy); `provable` – czy zagwarantować wyprowadzalność hipotez.

Eksperymenty (`EXPERIMENTS` w `expert/benchmark.py`, domyślnie 10 seedów 0–9 i 200 reguł, gdy `n_rules` nie jest parametrem siatki):

- **rozmiar** – presety `wide`, `many_goals`, `deep`; `n_rules` ∈ {10, 25, 50, 100, 200, 300, 400, 500}. Koszt obu strategii w funkcji liczby reguł dla trzech struktur baz.
- **hipotezy** – preset `many_goals`, 200 reguł; `n_query` ∈ {1, 2, 5, 10, 20, 40, 66}. Wartość 66 to wszystkie diagnozy tego presetu przy 200 regułach (`max(5, 200 // 3)`). Eksperyment pokazuje granicę opłacalności, czyli miejsce, w którym zmienia się zwycięzca.

W obu eksperymentach oba silniki dostają ten sam scenariusz, a różne odpowiedzi FC i BC przerywają benchmark błędem.

## Wyniki

Mediany z 10 seedów (0–9), format: **FC / BC**. Pochodzą z `results/rozmiar_mediany.csv` i `results/hipotezy_mediany.csv`, czyli z `python -m expert.benchmark`.

### Eksperyment „rozmiar” – odwiedzone reguły

| Preset | n = 10 | 25 | 50 | 100 | 200 | 300 | 400 | 500 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `wide` | 13,5 / 2 | 27 / 2 | 50 / 3 | 100,5 / 2 | 192,5 / 2,5 | 277 / 3 | 381,5 / 2,5 | 437 / 3 |
| `many_goals` | 3,5 / 9 | 19,5 / 20 | 20,5 / 44 | 14,5 / 88,5 | 18 / 172,5 | 17 / 262,5 | 20,5 / 348 | 17 / 430,5 |
| `deep` | 8 / 3 | 22,5 / 8 | 47,5 / 16 | 98,5 / 33 | 197,5 / 66 | 297,5 / 100 | 397,5 / 133 | 497 / 166 |

### Eksperyment „rozmiar” – kroki wnioskowania

| Preset | n = 10 | 25 | 50 | 100 | 200 | 300 | 400 | 500 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `wide` | 7 / 2 | 14 / 2 | 24,5 / 3 | 51 / 2 | 94 / 2,5 | 126 / 3 | 181 / 2,5 | 207,5 / 3 |
| `many_goals` | 1 / 8 | 7,5 / 19 | 7,5 / 39 | 6,5 / 80,5 | 8 / 159,5 | 5 / 240 | 10 / 316 | 5 / 388,5 |
| `deep` | 7 / 3 | 18,5 / 8 | 37 / 16 | 76 / 33 | 153 / 66 | 230 / 100 | 307 / 133 | 383 / 166 |

### Eksperyment „hipotezy” (`many_goals`, 200 reguł)

| Liczba hipotez | 1 | 2 | 5 | 10 | 20 | 40 | 66 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| odwiedzone reguły | 18 / 6 | 18 / 11 | 18 / 23,5 | 18 / 41 | 18 / 77 | 18 / 128 | 18 / 172,5 |
| kroki wnioskowania | 8 / 7 | 8 / 13 | 8 / 26 | 8 / 45 | 8 / 77,5 | 8 / 122 | 8 / 159,5 |

### Wnioski

- **`wide` (szeroka z dystraktorami): wygrywa BC**, a jego przewaga rośnie z rozmiarem bazy. BC bada tylko podgraf potrzebny dla jednej hipotezy (2–3 odwiedzone reguły niezależnie od `n`), a FC przetwarza wszystkie fakty pochodzące z podanych objawów, więc jego koszt rośnie niemal liniowo (437 odwiedzonych reguł przy 500).
- **`deep` (głęboki łańcuch): wygrywa BC**, ok. 3 razy taniej (166 wobec 497 przy 500 regułach). Koszt obu strategii rośnie liniowo z rozmiarem, ale BC bada tylko ścieżkę prowadzącą do jednej hipotezy.
- **`many_goals` (wiele hipotez, mało objawów): wygrywa FC.** Przy tak niewielu objawach FC kończy się szybko (poniżej ok. 20 odwiedzonych reguł dla każdego `n` od 50 w górę), a BC musi zbadać każdą z ~`n/3` hipotez, więc jego koszt rośnie liniowo z `n`. Przy `n = 25` jest prawie remis (19,5 / 20); przy `n = 10` FC też wygrywa (3,5 / 9).
- **Granica opłacalności** (eksperyment „hipotezy”): koszt FC nie zależy od liczby hipotez (18 reguł, 8 kroków), bo FC i tak liczy do punktu stałego, a koszt BC rośnie z każdą hipotezą. Zwycięzca zmienia się między 2 a 5 hipotezami dla odwiedzonych reguł (BC 11 < 18 przy 2, BC 23,5 > 18 przy 5) oraz między 1 a 2 dla kroków wnioskowania (BC 7 < 8 przy 1, BC 13 > 8 przy 2). Poniżej tej granicy opłaca się BC, powyżej FC.
- **Reguła ogólna** (w obrębie badanych presetów): BC jest efektywniejszy, gdy sprawdzana jest jedna lub kilka hipotez, bo bada tylko to, co do nich prowadzi; FC jest efektywniejszy, gdy hipotez jest wiele, a faktów startowych mało, bo jego koszt zależy od faktów, a nie od liczby hipotez.

Wykresy (cztery wykresy liniowe z osią Y w skali logarytmicznej: dwa eksperymenty × dwie metryki) rysuje `app.py` po kliknięciu „Uruchom benchmark”. Przecięcie linii FC i BC na wykresie eksperymentu „hipotezy” to granica opłacalności.

## Odtworzenie wyników

```text
python -m expert.benchmark
```

Benchmark używa seedów 0–9 i zapisuje do `results/`: `rozmiar.csv`, `rozmiar_mediany.csv`, `hipotezy.csv`, `hipotezy_mediany.csv` (UTF-8). Wyniki są deterministyczne: jedynym źródłem losowości jest `random.Random(seed)`, a iteracje po zbiorach odbywają się przez `sorted(...)`.

## Decyzje projektowe

- **FC z agendą** (kolejka faktów i liczniki niespełnionych przesłanek, algorytm PL-FC-ENTAILS) zamiast przeglądu wszystkich reguł w każdym cyklu; tamten wariant wielokrotnie zawyżałby koszt FC i uczynił porównanie z BC nieuczciwym.
- **Pamięć porażek BC** zapisuje tylko porażki bez odcięcia cyklu, bo porażka z odcięciem zależy od bieżącej ścieżki dowodu i bywa błędna po dojściu nowych faktów.
- **FC kończy pracę po wyprowadzeniu wszystkich hipotez**; jeśli któraś jest niewyprowadzalna, liczy do punktu stałego.
- **Liczniki FC liczą różne przesłanki** reguły i są indeksowane tożsamością obiektu reguły (`id(rule)`), nie jej `id`.
- **Kolejność reguł w pliku** decyduje o kolejności prób w BC.
- **66 jako „wszystkie hipotezy”** w eksperymencie „hipotezy” (`max(5, 200 // 3)` dla 200 reguł).
- **Mediana z 10 seedów** jako miara kosztu, odporna na pojedyncze skrajne bazy.
- Odstępstwa od planu: brak.

## Ograniczenia

- Wiedza jest pewna, bez współczynników pewności. Ich łączenie wymaga sprawdzenia wszystkich reguł dla konkluzji, co odebrałoby BC wczesne zatrzymanie i zmieniło przedmiot porównania.
- Brak negacji i zmiennych w regułach; obowiązuje założenie świata zamkniętego.
- Bazy do benchmarku są syntetyczne (generator), więc wnioski o kosztach dotyczą trzech zdefiniowanych struktur, a nie dowolnych baz rzeczywistych.
