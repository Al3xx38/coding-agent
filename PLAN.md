# CodingAgent — Plan de proiect

> Echipă: 3 studenți · Limbaj: Python 3.11+ · Model: Claude (API) sau model local (Ollama)

## Cuprins
1. [Enunț și cerințe](#1-enunț-și-cerințe)
2. [Decizii tehnice](#2-decizii-tehnice)
3. [Arhitectură](#3-arhitectură)
4. [Interfețe comune](#4-interfețe-comune-se-stabilesc-în-săptămâna-1)
5. [Instrumentele modelului](#5-instrumentele-modelului)
6. [Implementarea cerințelor](#6-implementarea-cerințelor)
7. [Matrice cerință → modul → responsabil](#7-matrice-cerință--modul--responsabil)
8. [Împărțirea pe echipă](#8-împărțirea-pe-echipă)
9. [Calendar](#9-calendar-6-săptămâni-de-adaptat-la-termen)
10. [Mod de lucru (git, review)](#10-mod-de-lucru)
11. [Testare](#11-testare)
12. [Scenarii de demo](#12-scenarii-de-demo)
13. [Riscuri și limitări](#13-riscuri-și-limitări)
14. [Definition of Done](#14-definition-of-done)

---

## 1. Enunț și cerințe

Un agent de programare care primește din terminal cerințe în limbaj natural și lucrează într-un director ales la pornire. Modelul poate rula local sau poate fi accesat prin API.

| ID | Cerință |
|---|---|
| R1 | Agentul păstrează conversația între cereri. |
| R2 | Utilizatorul poate întrerupe o cerere și continua conversația în aceeași sesiune. |
| R3 | Instrumente pentru: listarea fișierelor, citirea fișierelor, aplicarea de patch-uri, rularea comenzilor. |
| R4 | Agentul validează apelurile structurate, le afișează în terminal și trimite modelului rezultatele, inclusiv erorile și refuzurile. |
| R5 | Pentru comenzi, rezultatul cuprinde stdout, stderr și codul de ieșire. |
| R6 | Listarea, citirea și editarea rămân în directorul proiectului, inclusiv când o cale conține o legătură simbolică. |
| R7 | Înaintea unei editări sau a unei comenzi, agentul afișează diff-ul sau comanda exactă și cere acordul utilizatorului. |
| R8 | Comenzile aprobate rulează din directorul proiectului, cu limită de timp. |
| R9 | Agentul limitează numărul de apeluri pe cerere. |
| R10 | La final, agentul afișează modificările aplicate și rezultatul comenzilor. |

---

## 2. Decizii tehnice

| Decizie | Alegere | Motiv |
|---|---|---|
| Limbaj | **Python 3.11+** | `subprocess`, `pathlib` (`is_relative_to`), `difflib` incluse; ecosistem bun pentru CLI |
| Model prin API | **Claude** prin SDK-ul oficial `anthropic`, model implicit `claude-opus-5-5` (configurabil cu `--model`) | Tool calling nativ, scheme stricte (`strict: true`) |
| Model local | **Ollama** cu un model care suportă tool calling | Gratuit în dezvoltare; acoperă cerința „local SAU API” |
| Bucla agentului | Scrisă de noi, peste Messages API (fără Agent SDK / Managed Agents) | Bucla este chiar obiectul proiectului |
| Terminal | `rich` (culori, diff-uri, panouri) + `prompt_toolkit` (input, istoric) | Diff-uri și aprobări lizibile |
| Validare | `pydantic` v2 cu `extra="forbid"` | Erori clare, trimise înapoi modelului |
| Teste | `pytest` + `FakeProvider` (model scriptat) | Testarea buclei fără costuri de API |
| Configurare | argumente CLI + variabile de mediu | Simplu |
| Numele proiectului | **de ales în săptămâna 1** (vezi mai jos) | Numele dă denumirea repo-ului, a pachetului Python și a comenzii din terminal |

**Alegerea numelui:** „CodingAgent” e doar un nume provizoriu. Numele final se alege împreună în săptămâna 1, înainte de crearea repo-ului și a pachetului.
- Criterii: scurt de tastat ca și comandă, ușor de ținut minte, legat de ce face agentul.
- Înainte de decizie: verificați că numele nu e deja luat pe GitHub și PyPI.
- După alegere: actualizați numele repo-ului, al pachetului din `pyproject.toml`, al comenzii (în locul lui `coding-agent`) și titlul acestui plan.

**Autentificare Claude:** `ant auth login` (sau variabila `ANTHROPIC_API_KEY`).

**Pornire:**
```bash
coding-agent --workdir ./proiect-demo --provider claude --model claude-opus-5-5 --max-tool-calls 25 --cmd-timeout 60
coding-agent --workdir ./proiect-demo --provider ollama --model <model-local>
```

---

## 3. Arhitectură

```
coding_agent/
├── cli.py              # parsare argumente, alegere provider, pornire REPL
├── repl.py             # bucla de input, Ctrl+C, comenzi /exit /clear /history
├── agent.py            # bucla agentului: model → tool calls → rezultate → model
├── conversation.py     # istoricul mesajelor (păstrat între cereri)
├── config.py           # limite: max tool calls, timeout, trunchiere output
├── providers/
│   ├── base.py         # interfața LLMProvider
│   ├── anthropic_provider.py
│   ├── ollama_provider.py
│   └── fake_provider.py    # răspunsuri scriptate, pentru teste
├── tools/
│   ├── base.py         # Tool, ToolResult, registry
│   ├── list_files.py
│   ├── read_file.py
│   ├── apply_patch.py
│   └── run_command.py
├── sandbox.py          # resolve_in_project(): verificare căi + symlink-uri
├── approval.py         # afișează diff/comanda, cere y/n (+ motiv refuz)
├── ui.py               # tot output-ul în terminal
└── summary.py          # raportul de la finalul fiecărei cereri
tests/
├── test_sandbox.py
├── test_apply_patch.py
├── test_run_command.py
├── test_agent_loop.py
└── fixtures/demo_project/
pyproject.toml
README.md
```

### Fluxul unei cereri

```
utilizator ──► repl ──► agent.run(cerere)
                          │
                          ▼
                 provider.chat(istoric, tools)
                          │
          ┌─── răspuns fără tool calls ───► afișare text + sumar final ──► înapoi la prompt
          │
          └─── tool calls ──► pentru fiecare apel:
                               1. validare (pydantic)        ── eșec ──► tool_result eroare
                               2. afișare apel în terminal
                               3. verificare sandbox (căi)  ── eșec ──► tool_result eroare
                               4. aprobare (patch / comandă) ── refuz ─► tool_result refuz
                               5. execuție                   ── excepție ► tool_result eroare
                               6. înregistrare pentru sumar
                             toate tool_result-urile într-un singur mesaj user ──► din nou la model
                             (până la răspuns fără tool calls sau limita de apeluri)
```

---

## 4. Interfețe comune (se stabilesc în săptămâna 1)

```python
# providers/base.py
@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict          # JSON brut, încă nevalidat

@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCall]
    raw_content: Any         # conținutul brut, adăugat neschimbat în istoric
    stop_reason: str

class LLMProvider(Protocol):
    def chat(self, messages: list, tools: list[dict], tool_choice: str = "auto") -> LLMResponse: ...
    def tool_result_message(self, results: list["ToolResult"]) -> dict: ...

# tools/base.py
@dataclass
class ToolResult:
    call_id: str
    status: Literal["ok", "error", "denied", "interrupted"]
    content: str             # textul trimis modelului
    is_error: bool

class Tool(Protocol):
    name: str
    description: str
    args_model: type[BaseModel]       # schema pydantic → JSON schema pentru model
    needs_approval: bool
    def preview(self, args, ctx) -> str: ...         # diff sau comanda exactă
    def run(self, args, ctx) -> ToolResult: ...

# approval.py / ui.py
class Approver(Protocol):
    def ask(self, title: str, preview: str) -> tuple[bool, str | None]: ...  # (aprobat, motiv)
```

`ctx` conține: `root` (directorul proiectului, rezolvat), `config`, `ui`, `recorder` (pentru sumar).

---

## 5. Instrumentele modelului

| Tool | Argumente | Aprobare | Rezultat |
|---|---|---|---|
| `list_files` | `path="."`, `recursive=false`, `max_entries=500` | nu | listă de intrări (tip, dimensiune); symlink-urile care ies din proiect sunt marcate |
| `read_file` | `path`, `start_line?`, `end_line?` | nu | conținut cu numere de linie; limită de dimensiune (ex. 200 KB) |
| `apply_patch` | `path`, `edits=[{old_text, new_text}]` | **da** (diff) | „ok” + statistici +/−, sau eroare explicativă |
| `run_command` | `command`, `timeout_s?` (≤ maxim configurat) | **da** (comanda exactă) | `stdout`, `stderr`, `exit_code`, `timed_out`, `duration_s` |

**Formatul de patch:** căutare și înlocuire.
- `old_text` trebuie să apară **exact o dată** în fișier; 0 sau ≥2 potriviri → eroare cu explicație (modelul poate reîncerca cu mai mult context).
- `old_text` gol pe un fișier inexistent → creare fișier.
- Toate editările se aplică întâi în memorie; diff-ul unificat (`difflib.unified_diff`) se arată înainte; pe disc se scrie doar după aprobare.
- Motiv: modelele greșesc frecvent numerele de linie dintr-un diff unificat.

**Exemplu de definiție pentru Claude:**
```json
{
  "name": "run_command",
  "description": "Rulează o comandă shell în directorul proiectului. Necesită aprobarea utilizatorului.",
  "strict": true,
  "input_schema": {
    "type": "object",
    "properties": {
      "command":   {"type": "string"},
      "timeout_s": {"type": "integer"}
    },
    "required": ["command"],
    "additionalProperties": false
  }
}
```

---

## 6. Implementarea cerințelor

### R1 – Conversație păstrată
- Istoricul este o listă de mesaje în `conversation.py`, păstrată pe toată sesiunea.
- După fiecare răspuns se adaugă `raw_content` **complet și neschimbat** (inclusiv blocurile de „thinking”, pe care modelele Claude noi le cer înapoi intacte).
- `/clear` golește istoricul; `/history` îl afișează pe scurt.
- Bonus: salvare în `.codingagent/session.json` și `/resume`.

### R2 – Întrerupere și continuare
Ctrl+C (`KeyboardInterrupt`) se prinde în `agent.py`, în funcție de stare:

| Stare | Acțiune |
|---|---|
| model în streaming | oprește stream-ul, renunță la răspunsul parțial |
| așteptare aprobare | tratat ca refuz, cererea se oprește |
| comandă în execuție | omoară arborele de procese |

După întrerupere istoricul trebuie să rămână valid: fiecare `tool_use` fără rezultat primește un `tool_result` cu status `interrupted` („interrupted by user”). Utilizatorul revine la prompt și continuă în aceeași sesiune.

### R3/R4 – Validare, afișare, rezultate
- `strict: true` la Claude, dar **mereu** și validare locală cu pydantic (modelele locale produc des JSON greșit).
- Fiecare apel se afișează în terminal (nume + argumente formatate).
- Toate rezultatele ajung la model ca `tool_result`: succes, eroare de validare, cale refuzată, refuz al utilizatorului (`is_error: true` + motiv), excepții.
- Toate rezultatele unui pas se trimit într-un **singur** mesaj.

### R5/R8 – Comenzi
```python
proc = subprocess.Popen(
    command, shell=True, cwd=root,
    stdout=PIPE, stderr=PIPE, text=True,
    creationflags=CREATE_NEW_PROCESS_GROUP if windows else 0,
    start_new_session=not windows,
)
out, err = proc.communicate(timeout=timeout_s)
```
- La timeout se omoară tot arborele: Windows `taskkill /F /T /PID <pid>`; Linux/macOS `os.killpg(os.getpgid(pid), SIGKILL)`.
- Output-ul se trunchiază (ex. ultimele ~10.000 caractere pe fiecare flux) înainte de a fi trimis modelului.
- Timeout implicit 60 s, maxim 300 s.

### R6 – Sandbox (inclusiv symlink-uri)
```python
def resolve_in_project(root: Path, user_path: str) -> Path:
    root = root.resolve(strict=True)
    resolved = (root / user_path).resolve()   # urmează symlink-urile și junction-urile
    if not resolved.is_relative_to(root):
        raise PathOutsideProject(user_path)
    return resolved
```
- Acoperă `../`, căi absolute, symlink-uri (și junction-uri pe Windows) care ies din proiect.
- `list_files` nu urmează symlink-urile care ies din proiect; le marchează.
- La crearea unui fișier se verifică directorul părinte după `resolve()`.
- Verificarea se face imediat înainte de citire/scriere.

### R7 – Aprobare
- Patch: diff unificat colorat (verde/roșu) + întrebare `Aplic? [y/N]`; la „n” se poate scrie un motiv, trimis modelului.
- Comandă: comanda exactă, într-un panou + `Rulez? [y/N]`.
- Implicit „nu” (Enter = refuz).

### R9 – Limita de apeluri
- `MAX_TOOL_CALLS = 25` pe cerere (configurabil).
- Apelurile peste limită primesc eroarea „tool call limit reached”.
- Urmează un apel final cu `tool_choice: {"type": "none"}`, ca modelul să scrie un rezumat fără alte apeluri.

### R10 – Sumar final
Afișat după fiecare cerere (inclusiv după întrerupere):
- fișiere modificate / create, cu +/− linii;
- comenzi rulate: comanda, exit code, durată, timeout da/nu;
- acțiuni refuzate de utilizator;
- numărul de apeluri folosite din limită.

---

## 7. Matrice cerință → modul → responsabil

| Cerință | Module | Responsabil |
|---|---|---|
| R1 | `conversation.py`, `agent.py` | A |
| R2 | `agent.py`, `repl.py`, `run_command.py` | A + C |
| R3 | `tools/*` | B (+ C pentru `run_command`) |
| R4 | `tools/base.py`, `agent.py`, `ui.py` | B + A |
| R5 | `tools/run_command.py` | C |
| R6 | `sandbox.py`, `list_files`, `read_file`, `apply_patch` | B |
| R7 | `approval.py`, `ui.py` | C |
| R8 | `tools/run_command.py` | C |
| R9 | `agent.py`, `config.py` | A |
| R10 | `summary.py` | A |

---

## 8. Împărțirea pe echipă

| | **A – Agent și modele** | **B – Instrumente și securitate** | **C – Terminal și execuție** |
|---|---|---|---|
| Module | `agent.py`, `conversation.py`, `providers/*`, `summary.py`, `config.py` | `tools/list_files`, `read_file`, `apply_patch`, `tools/base.py`, `sandbox.py` | `cli.py`, `repl.py`, `ui.py`, `approval.py`, `tools/run_command.py` |
| Puncte grele | întreruperea cu istoric valid; limita de apeluri; două backend-uri | symlink-uri și junction-uri pe Windows; patch-uri ambigue | Ctrl+C; kill de arbore de procese pe Windows; diff colorat |
| Teste | bucla cu `FakeProvider` (scenarii scriptate) | evadări din sandbox, cazuri de patch | timeout, exit codes, stderr, refuzuri |
| Documentație | arhitectura buclei, providers | securitate (sandbox), formatul de patch | ghid de utilizare, demo |

După stabilirea interfețelor (secțiunea 4), fiecare lucrează independent, cu stub-uri pentru părțile celorlalți.

**În comun (toți trei):** README-ul și prezentarea. Fiecare scrie în README partea despre modulele lui, iar prezentarea se face împreună, fiecare prezentând partea lui.

---

## 9. Calendar (6 săptămâni, de adaptat la termen)

| Săpt. | Obiectiv | A | B | C |
|---|---|---|---|---|
| 1 | Setup + interfețe + **alegerea numelui** (toți) | repo, `pyproject.toml`, CI pytest, `LLMProvider`, `FakeProvider`, apel simplu la Claude | `Tool`/`ToolResult`, registry, schelet `sandbox.py` | REPL minimal, schelet `ui.py` |
| 2 | Prima versiune a modulelor | bucla agentului cu `FakeProvider` | `list_files`, `read_file`, `resolve_in_project` + teste | `ui.py`, `approval.py`, `run_command` fără timeout |
| 3 | Integrare | bucla cu Claude real, istoric | `apply_patch` + diff, legare de sandbox | timeout + kill arbore, aprobări legate de tool-uri |
| 4 | Robustețe | Ctrl+C în toate stările, limita de apeluri, sumar | cazuri limită patch / symlink / junction | Ctrl+C în comenzi și aprobări, comenzi `/...` |
| 5 | Testare end-to-end | provider Ollama | teste de securitate pe Windows și Linux | scenarii demo pe `fixtures/demo_project` |
| 6 | Predare + **README și prezentare (toți)** | raport: arhitectură | raport: securitate, limitări | script de demo |

---

## 10. Mod de lucru

- Repo pe GitHub, creat și administrat de A (inclusiv `pyproject.toml` și CI); `main` protejat.
- Un branch per funcționalitate (`feat/sandbox`, `feat/agent-loop`, ...), PR cu review de la cel puțin un coleg.
- CI: `pytest` + `ruff` la fiecare PR.
- Sync scurt de 2 ori pe săptămână; task-urile în GitHub Issues / Projects.
- Cheile API nu se pun niciodată în repo (`.env` în `.gitignore`).

---

## 11. Testare

- **Unitare:** `sandbox` (`../`, căi absolute, symlink înăuntru/în afară, junction pe Windows), `apply_patch` (0 / 1 / ≥2 potriviri, creare, fișier inexistent), `run_command` (exit code ≠ 0, stderr, timeout, proces copil omorât).
- **Bucla agentului cu `FakeProvider`:** model care cere un tool → primește rezultatul; argumente invalide → primește eroare; refuz → primește refuz; limita de apeluri; întrerupere → istoric valid.
- **End-to-end manual:** cu Claude și cu Ollama, pe `tests/fixtures/demo_project` (ex. un mini-proiect cu un test care pică).
- **Platforme:** Windows și Linux (symlink-urile pe Windows cer Developer Mode; altfel se testează junction-uri sau testul se marchează `skip`).

---

## 12. Scenarii de demo

1. Cerere normală: „adaugă o funcție și un test, apoi rulează testele” → diff-uri, aprobări, sumar.
2. Încercare de citire `../../secret.txt` și printr-un symlink care iese din proiect → refuzată, modelul primește eroarea.
3. Comandă refuzată de utilizator → modelul primește refuzul și se adaptează.
4. `sleep 999` (sau `ping -t localhost` pe Windows) → timeout, proces omorât.
5. Ctrl+C la mijlocul unei cereri, apoi „continuă” → conversația merge mai departe.
6. Atingerea limitei de apeluri → rezumat final fără alte apeluri.
7. Același scenariu rulat cu modelul local (Ollama).

---

## 13. Riscuri și limitări

| Risc | Impact | Măsură |
|---|---|---|
| Comenzile aprobate nu sunt izolate (pot atinge fișiere din afara proiectului) | mediu | documentat în raport; aprobarea explicită; bonus: rulare în Docker |
| Modelele locale greșesc formatul tool-urilor | mediu | validare pydantic + erori clare trimise înapoi |
| Ctrl+C pe Windows ajunge și la procesele copil | mediu | `CREATE_NEW_PROCESS_GROUP` + `taskkill /T` |
| Symlink-urile pe Windows cer drepturi speciale | scăzut | teste cu junction-uri / `skip` |
| TOCTOU (calea se schimbă între verificare și folosire) | scăzut | verificare imediat înainte de operație; menționat ca limitare |
| Costuri API în dezvoltare | scăzut | `FakeProvider` în teste, Ollama în dezvoltare, Claude pentru demo |
| Output foarte mare de la comenzi | scăzut | trunchiere înainte de a fi trimis modelului |

---

## 14. Definition of Done

- [ ] Numele final ales și folosit peste tot (repo, pachet, comandă, documentație).
- [ ] R1–R10 implementate și acoperite de cel puțin un test sau scenariu de demo.
- [ ] Funcționează cu Claude (API) și cu un model local (Ollama).
- [ ] Toate testele trec în CI pe Windows și Linux.
- [ ] Nicio cale (inclusiv prin symlink) nu permite citire/listare/editare în afara proiectului.
- [ ] Nicio editare sau comandă nu rulează fără aprobare.
- [ ] README cu instalare, configurare, utilizare și limitări.
- [ ] Raport + prezentare + script de demo.
