# CodingAgent — Plan de proiect

> Echipă: 3 studenți · Limbaj: Python 3.12+ · Model: Claude prin API (implicit `claude-opus-5-5`) sau model local prin Ollama

Acest document conține doar planul general. Detaliile tehnice ale fiecărui membru sunt în documentele separate:
- [Membrul A — AI Engineer](membru-A-ai-engineer.md)
- [Membrul B — Security & Tools Engineer](membru-B-security-tools.md)
- [Membrul C — Terminal & Systems Engineer](membru-C-terminal-systems.md)

## Cuprins
1. [Enunț și cerințe](#1-enunț-și-cerințe)
2. [Interpretări de confirmat cu profesorul](#2-interpretări-de-confirmat-cu-profesorul)
3. [Decizii tehnice](#3-decizii-tehnice)
4. [Arhitectură](#4-arhitectură)
5. [Interfețe comune](#5-interfețe-comune-se-stabilesc-în-săptămâna-1)
6. [Echipa și rolurile](#6-echipa-și-rolurile)
7. [Matrice cerință → responsabil → dovadă](#7-matrice-cerință--responsabil--dovadă)
8. [Calendar](#8-calendar-6-săptămâni-de-adaptat-la-termen)
9. [Mod de lucru](#9-mod-de-lucru)
10. [Testare](#10-testare)
11. [Scenarii de demo](#11-scenarii-de-demo)
12. [Riscuri și limitări](#12-riscuri-și-limitări)
13. [Extinderi opționale](#13-extinderi-opționale)
14. [Definition of Done](#14-definition-of-done)

---

## 1. Enunț și cerințe

Enunțul complet: [Cerință.png](Cerință.png). Fiecare propoziție din enunț devine o cerință, în ordinea din text:

| ID | Cerință |
|---|---|
| R1 | Agentul primește din terminal cerințe în limbaj natural. |
| R2 | Agentul lucrează într-un director ales la pornire. |
| R3 | Modelul poate rula local sau poate fi accesat prin API. |
| R4 | Agentul păstrează conversația între cereri. |
| R5 | Utilizatorul poate întrerupe o cerere și continua conversația în aceeași sesiune. |
| R6 | Modelul are instrumente pentru listarea și citirea fișierelor, aplicarea de patch-uri și rularea comenzilor. |
| R7 | Agentul validează apelurile structurate, le afișează în terminal și trimite modelului rezultatele, inclusiv erorile și refuzurile. |
| R8 | Pentru comenzi, rezultatul cuprinde stdout, stderr și codul de ieșire. |
| R9 | Listarea, citirea și editarea rămân în directorul proiectului, inclusiv când o cale conține o legătură simbolică. |
| R10 | Înaintea unei editări sau a unei comenzi, agentul afișează diff-ul sau comanda exactă și cere acordul utilizatorului. |
| R11 | Comenzile aprobate rulează din directorul proiectului, cu limită de timp. |
| R12 | Agentul limitează numărul de apeluri pe cerere. |
| R13 | La final, agentul afișează modificările aplicate și rezultatul comenzilor. |

---

## 2. Interpretări de confirmat cu profesorul

Câteva formulări din enunț se pot citi în mai multe feluri. Planul folosește interpretarea de mai jos; în săptămâna 1 se confirmă cu profesorul sau cu asistentul, iar orice schimbare se trece aici.

| Formulare din enunț | Interpretarea din plan | Dacă se cere altceva |
|---|---|---|
| „aplicarea de patch-uri” (R6) | Patch = una sau mai multe înlocuiri exacte (`old_text` → `new_text`) într-un fișier, aplicate atomic; utilizatorul vede mereu diff-ul unificat rezultat. Motiv: modelele greșesc des numerele de linie dintr-un diff unificat. | `apply_patch` primește și un diff unificat, aplicat după liniile de context (nu după numerele de linie), cu aceeași aprobare. |
| „limitează numărul de apeluri” (R12) | Apeluri de instrumente (enunțul le numește „apeluri structurate”), toate numărate, inclusiv cele invalide sau refuzate. | Este deja limitat și numărul de apeluri către model pe cerere (`--max-model-calls`). |
| „afișează la final modificările aplicate” (R13) | Fișierele modificate/create cu +/− linii, apoi diff-ul complet al cererii (cele lungi se scurtează; `/diff` le arată întregi). | — |
| „afișează la final rezultatul comenzilor” (R13) | Pentru fiecare comandă: comanda, codul de ieșire, durata, timeout da/nu și ultimele linii din stdout și stderr. | Output-ul complet al fiecărei comenzi, în sumar. |
| „un director ales la pornire” (R2) | `--workdir <cale>` (implicit directorul curent), afișat la pornire. | Directorul se cere interactiv la pornire. |
| „local sau prin API” (R3) | Ambele variante: Claude prin API și un model local prin Ollama, alese cu `--provider`. | Una singură ajunge (Ollama devine opțional). |

---

## 3. Decizii tehnice

| Decizie | Alegere | Motiv |
|---|---|---|
| Limbaj | **Python 3.12+** | `subprocess`, `pathlib`, `difflib` incluse; `Path.is_junction()` (3.12) pentru junction-urile din Windows |
| Dependențe | `uv` + `pyproject.toml` + `uv.lock` (sau pip + venv cu versiuni fixate) | Aceleași versiuni la toți și în CI |
| Model prin API | **Claude** prin SDK-ul oficial `anthropic`, model implicit `claude-opus-5-5` (configurabil cu `--model`) | Tool calling nativ, scheme stricte, streaming |
| Model local | **Ollama** (pachetul Python `ollama`) cu un model care suportă tool calling | Gratuit în dezvoltare; acoperă varianta „local” din enunț |
| Bucla agentului | Scrisă de noi, peste Messages API (fără Tool Runner-ul din SDK, Agent SDK sau Managed Agents) | Bucla este chiar obiectul proiectului |
| Terminal | `rich` + `prompt_toolkit` | Diff-uri și aprobări lizibile |
| Validare | `pydantic` v2 cu `extra="forbid"` | Erori clare, trimise înapoi modelului |
| Teste | `pytest` + `FakeProvider` (model scriptat) + `FakeApprover` (răspunsuri y/n scriptate) | Testarea buclei fără costuri de API |
| Stil | `ruff` (lint + format) | Verificat în CI |
| Configurare | argumente CLI + variabile de mediu | Simplu |
| Numele proiectului | **de ales în săptămâna 1** | Numele dă denumirea repo-ului, a pachetului Python și a comenzii din terminal |

**Alegerea numelui:** „CodingAgent” e doar un nume provizoriu. Numele final se alege împreună în săptămâna 1: scurt de tastat ca și comandă, ușor de ținut minte, nefolosit deja pe GitHub și PyPI. După alegere se actualizează repo-ul, pachetul, comanda (în locul lui `coding-agent`) și documentele.

**Pornire:**
```bash
coding-agent --workdir ./proiect-demo --provider claude --model claude-opus-5-5 --effort medium --max-tool-calls 25 --cmd-timeout 60
coding-agent --workdir ./proiect-demo --provider ollama --model <model-local> --num-ctx 16384
```

| Opțiune | Implicit | Rol |
|---|---|---|
| `--workdir` | directorul curent | directorul proiectului (R2) |
| `--provider` | `claude` | `claude` sau `ollama` (R3) |
| `--model` | `claude-opus-5-5` (la Ollama: obligatoriu) | modelul, fixat pentru toată sesiunea |
| `--effort` | `medium` | cât gândește Claude: `low`, `medium`, `high`, `xhigh`, `max` |
| `--max-tool-calls` | 25 | apeluri de instrumente pe cerere (R12) |
| `--max-model-calls` | 50 | apeluri către model pe cerere (plasă de siguranță, R12) |
| `--cmd-timeout` / `--cmd-timeout-max` | 60 s / 300 s | timeout-ul implicit / maxim al comenzilor (R11) |
| `--num-ctx` | 16384 | fereastra de context la Ollama |

Autentificarea la Claude: `ant auth login` sau `ANTHROPIC_API_KEY` (detalii la [A](membru-A-ai-engineer.md#1-autentificare-claude)).

---

## 4. Arhitectură

```
coding_agent/
├── cli.py              # argumente, validarea --workdir, alegerea providerului, pornirea REPL      (C)
├── repl.py             # bucla de input, Ctrl+C la prompt, comenzi /help /exit /clear /history /diff (C)
├── agent.py            # bucla agentului: model → apeluri → rezultate → model; limite; întreruperi  (A)
├── conversation.py     # istoricul (append-only) + verificarea invarianților                     (A)
├── prompts.py          # promptul de sistem, construit o singură dată la pornire                 (A)
├── config.py           # limite și opțiuni                                                        (A)
├── providers/          # base.py, anthropic_provider.py, ollama_provider.py, fake_provider.py     (A)
├── tools/
│   ├── base.py         # Tool, Prepared, ToolResult, registry                                     (B)
│   ├── list_files.py, read_file.py, apply_patch.py                                                (B)
│   └── run_command.py                                                                             (C)
├── sandbox.py          # resolve_in_project(): verificare căi + symlink-uri/junction-uri          (B)
├── approval.py         # afișează diff-ul/comanda, cere y/N (+ motivul refuzului)                (C)
├── ui.py               # tot output-ul în terminal, inclusiv escaparea caracterelor de control    (C)
└── summary.py          # Recorder + raportul de la finalul fiecărei cereri                       (B)
tests/                  # câte un fișier de test per modul + fixtures/demo_project
pyproject.toml
README.md
```

### Fluxul unei cereri

```
utilizator ──► repl ──► agent.run(cerere)
                          │
                          ▼
           provider.chat(system, istoric, tools)        streaming: textul apare pe măsură ce vine
                          │
          ├── Ctrl+C în streaming / refuz / eroare API ──► răspunsul parțial NU intră în istoric ──► sumar ──► prompt
          ├── răspuns fără apeluri ──► afișare răspuns + sumar final ──► înapoi la prompt
          └── răspuns cu apeluri ──► se adaugă în istoric neschimbat, apoi pentru fiecare apel:
                    0. limita atinsă?                          ── da ────────► tool_result eroare (neexecutat)
                    1. afișare apel (nume + argumente), inclusiv apelurile invalide
                    2. validare (pydantic)                     ── eșec ──────► tool_result eroare
                    3. pregătire: sandbox, diff / comanda exactă ── eșec ────► tool_result eroare
                    4. aprobare (doar patch / comandă)         ── refuz ─────► tool_result refuz (+ motiv)
                    5. execuție                                 ── excepție ──► tool_result eroare
                    6. afișare rezultat scurt + înregistrare pentru sumar
                  toate tool_result-urile într-un singur mesaj user ──► din nou la model
                  (până la un răspuns fără apeluri sau până la limită)
```

---

## 5. Interfețe comune (se stabilesc în săptămâna 1)

Contractul dintre module; după ce e stabilit, fiecare lucrează independent, cu stub-uri pentru părțile celorlalți.

```python
# providers/base.py  (A)
@dataclass
class ToolSpec:                      # definiție neutră; fiecare provider o traduce în formatul lui
    name: str
    description: str
    input_schema: dict               # JSON Schema generată din modelul pydantic

@dataclass
class ToolCall:
    id: str                          # la Ollama se generează local
    name: str
    arguments: dict | str            # brut, încă nevalidat (poate fi chiar JSON invalid)

@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCall]
    raw_content: Any                 # conținutul brut, adăugat neschimbat în istoric
    stop_reason: Literal["end_turn", "tool_use", "max_tokens", "refusal", "context_full", "other"]
    refusal_category: str | None
    usage: dict                      # tokeni, inclusiv cei citiți din cache

class LLMProvider(Protocol):
    def chat(self, system: str, messages: list, tools: list[ToolSpec],
             tool_choice: Literal["auto", "none"] = "auto",
             on_event: Callable[["StreamEvent"], None] | None = None) -> LLMResponse: ...
    def assistant_message(self, response: LLMResponse) -> dict: ...
    def tool_result_messages(self, results: list["ToolResult"], note: str | None = None) -> list[dict]: ...
    def add_user_text(self, messages: list, text: str) -> None: ...

# tools/base.py  (B)
@dataclass
class ToolResult:
    call_id: str
    status: Literal["ok", "error", "denied", "interrupted"]
    content: str                     # textul trimis modelului

@dataclass
class Prepared:                      # rezultatul pregătirii, fără efecte pe disc
    preview: str | None              # diff-ul sau comanda exactă (None la instrumentele read-only)
    data: Any

class Tool(Protocol):
    name: str
    description: str
    args_model: type[BaseModel]
    needs_approval: bool
    def prepare(self, args, ctx) -> Prepared: ...
    def execute(self, prepared, ctx) -> ToolResult: ...

# approval.py  (C)
class Approver(Protocol):
    def ask(self, title: str, preview: str) -> tuple[bool, str | None]: ...  # (aprobat, motiv)
```

`ctx` conține: `root` (directorul proiectului, rezolvat o singură dată la pornire), `config`, `ui`, `recorder` (pentru sumar).

---

## 6. Echipa și rolurile

| | **A** | **B** | **C** |
|---|---|---|---|
| Nume | eu | _de completat_ | _de completat_ |
| Rol | **AI Engineer** | **Security & Tools Engineer** | **Terminal & Systems Engineer** |
| Pe scurt | tot ce ține de model: promptul, definițiile instrumentelor văzute de model, validarea apelurilor, bucla agentului, istoricul, limitele, Claude și Ollama, evaluarea cu modele reale | instrumentele de fișiere, sandbox-ul, diff-urile și sumarul final | CLI, REPL, terminal, aprobări, rularea comenzilor, Ctrl+C |
| Module | `agent.py`, `conversation.py`, `prompts.py`, `providers/*`, `config.py` | `tools/base.py`, `list_files`, `read_file`, `apply_patch`, `sandbox.py`, `summary.py` | `cli.py`, `repl.py`, `ui.py`, `approval.py`, `run_command.py` |
| Detalii tehnice | [membru-A-ai-engineer.md](membru-A-ai-engineer.md) | [membru-B-security-tools.md](membru-B-security-tools.md) | [membru-C-terminal-systems.md](membru-C-terminal-systems.md) |

**În comun (toți trei):** README-ul și prezentarea. Fiecare scrie în README partea despre modulele lui, iar prezentarea se face împreună, fiecare prezentând partea lui.

---

## 7. Matrice cerință → responsabil → dovadă

| Cerință | Responsabil | Dovadă (test / demo) |
|---|---|---|
| R1 | C | demo 1 |
| R2 | C + B | `test_sandbox`, demo 1 |
| R3 | A | `test_providers`, demo 1 + 8 |
| R4 | A | `test_conversation`, demo 5 |
| R5 | A + C | `test_agent_loop` (întrerupere în fiecare stare), demo 5 |
| R6 | B (+ C pentru `run_command`) | `test_list_read`, `test_apply_patch`, `test_run_command`, demo 1 |
| R7 | A + B | `test_agent_loop` (argumente invalide, erori, refuzuri), demo 2, 3, 6, 8 |
| R8 | C | `test_run_command` (exit ≠ 0, stderr), demo 4 |
| R9 | B | `test_sandbox`, `test_list_read`, demo 2 |
| R10 | C | `test_agent_loop` (`FakeApprover`), demo 1, 3 |
| R11 | C | `test_run_command` (cwd, timeout, proces copil omorât), demo 4 |
| R12 | A | `test_agent_loop` (limită), demo 7 |
| R13 | B | `test_summary`, demo 1, 7 |

---

## 8. Calendar (6 săptămâni, de adaptat la termen)

| Săpt. | Obiectiv | A | B | C |
|---|---|---|---|---|
| 1 | Setup + interfețe + **alegerea numelui** + **interpretările confirmate** (toți) | repo, CI, `LLMProvider`, `FakeProvider`; primul apel Claude; test cu 1–2 modele Ollama | tipurile din `tools/base.py`, registry, schelet sandbox | REPL minimal, `--workdir`, schelet `ui.py` |
| 2 | Prima versiune a modulelor | bucla cu `FakeProvider`, istoricul, promptul de sistem | `list_files`, `read_file`, sandbox + teste | `ui.py`, `approval.py`, `run_command` |
| 3 | Integrare: **MVP cap-coadă cu Claude** | Claude real (thinking, cache, `stop_reason`) | `apply_patch` + diff | timeout + kill de procese, aprobări |
| 4 | Robustețe | Ctrl+C în toate stările, limitele, refuzuri | cazuri limită patch / symlink, sumarul | Ctrl+C în comenzi și aprobări, comenzi `/...` |
| 5 | Al doilea model + testare end-to-end | Ollama complet; evaluare cu modele reale, ajustarea promptului | teste de securitate pe Windows și Linux | scenarii demo |
| 6 | Predare + **README și prezentare (toți)** | raport: arhitectură, integrarea cu modelele | raport: securitate, limitări | script de demo |

---

## 9. Mod de lucru

- Repo-ul actual de pe GitHub (redenumit după alegerea numelui), administrat de A; branch-ul principal (`master`) protejat.
- Un branch per funcționalitate (`feat/sandbox`, `feat/agent-loop`, ...), PR cu review de la cel puțin un coleg.
- CI (GitHub Actions): `pytest` + `ruff` la fiecare PR, pe Windows și pe Linux; testele nu apelează API-uri reale.
- Sync scurt de 2 ori pe săptămână; task-urile în GitHub Issues / Projects.
- Cheile API nu se pun niciodată în repo (`.env` în `.gitignore`); de preferat `ant auth login`.

---

## 10. Testare

- **Unitare:** fiecare membru testează modulele lui (lista de cazuri e în documentul fiecăruia).
- **Bucla agentului:** cu `FakeProvider` + `FakeApprover`, fără costuri de API (A).
- **End-to-end manual:** cu Claude și cu Ollama, pe `tests/fixtures/demo_project` (un mini-proiect cu un test care pică).
- **Platforme:** Windows și Linux, în CI.

---

## 11. Scenarii de demo

1. Cerere normală: „adaugă o funcție și un test, apoi rulează testele” → diff-uri, aprobări, sumar final.
2. Citirea `../../secret.txt` și a unui fișier printr-un symlink (sau junction) care iese din proiect → refuzate, modelul primește eroarea.
3. Comandă refuzată de utilizator, cu motiv → modelul primește refuzul și se adaptează.
4. Comandă care nu se termină, lansată printr-un proces copil → timeout, tot arborele omorât, output parțial.
5. Ctrl+C la mijlocul unei cereri (în streaming și în timpul unei comenzi), apoi „continuă” → conversația merge mai departe.
6. Patch ambiguu (`old_text` care apare de două ori) → eroare explicativă, modelul reîncearcă cu mai mult context.
7. Atingerea limitei de apeluri (ex. `--max-tool-calls 3`) → rezumat final fără alte apeluri.
8. Scenariul 1 cu modelul local (Ollama), inclusiv un apel cu argumente invalide → eroarea de validare ajunge la model.

---

## 12. Riscuri și limitări

| Risc | Impact | Măsură | Responsabil |
|---|---|---|---|
| Istoricul modificat din greșeală → cereri respinse de Claude (400) | mare | istoric append-only, verificarea invarianților, test dedicat | A |
| Comenzile aprobate nu sunt izolate (pot atinge fișiere din afara proiectului) | mediu | aprobare explicită pentru fiecare comandă; documentat ca limitare | C |
| Prompt injection: un fișier sau un output conține instrucțiuni pentru model | mediu | nicio editare sau comandă fără aprobare; promptul tratează conținutul ca date | A |
| Comanda sau diff-ul afișat ascunde ceva (secvențe ANSI, caractere invizibile) | mediu | caracterele de control se afișează escapate | C |
| Cheia API ajunge în output-ul unei comenzi | mediu | variabilele de autentificare scoase din mediul comenzilor | C |
| Modelele locale greșesc formatul tool-urilor | mediu | validare pydantic + erori clare trimise înapoi | A |
| Context mic la Ollama → modelul „uită” conversația | mediu | `num_ctx` explicit + avertisment | A |
| Ctrl+C întârziat sau propagat greșit pe Windows | mediu | așteptări în pași scurți, stream în thread separat | A + C |
| Comenzi interactive care așteaptă input | mediu | stdin închis + timeout + promptul de sistem | C |
| CRLF / encoding pe Windows strică fișierele | mediu | normalizare la potrivire, păstrare la scriere | B |
| Refuz al modelului | scăzut | fallback pe server + mesaj clar | A |
| Symlink-uri / hard link-uri / TOCTOU | scăzut | teste cu junction-uri; limitări documentate | B |
| Procese care se detașează supraviețuiesc kill-ului | scăzut | documentat ca limitare | C |
| Costuri API în dezvoltare | scăzut | `FakeProvider` în teste, Ollama în dezvoltare, cache la Claude | A |

---

## 13. Extinderi opționale

Doar după Definition of Done: salvarea sesiunilor și `/resume`; jurnal JSONL al apelurilor; instrument `search_files`; comenzi rulate în Docker; Job Objects pe Windows; refuzul scrierilor în `.git/`.

---

## 14. Definition of Done

- [ ] Numele final ales și folosit peste tot (repo, pachet, comandă, documentație).
- [ ] Interpretările din secțiunea 2 confirmate cu profesorul (sau planul actualizat).
- [ ] R1–R13 implementate, fiecare cu dovada din matricea din secțiunea 7.
- [ ] Funcționează cu Claude (API) și cu un model local (Ollama).
- [ ] Toate testele trec în CI pe Windows și Linux.
- [ ] Nicio cale (inclusiv prin symlink sau junction) nu permite citire/listare/editare în afara proiectului.
- [ ] Nicio editare sau comandă nu rulează fără aprobare, iar ce se afișează la aprobare e exact ce se execută.
- [ ] După Ctrl+C în oricare stare, sesiunea continuă și istoricul e valid (test automat).
- [ ] Comenzile se opresc la timeout și la Ctrl+C, cu tot cu procesele copil.
- [ ] README cu instalare, configurare, utilizare și limitări.
- [ ] Raport + prezentare + script de demo.
