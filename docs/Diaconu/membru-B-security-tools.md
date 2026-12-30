# Membrul B — Security & Tools Engineer

> Nume: _de completat_ · Cerințe: R2 (cu C), R6, R7 (cu A), R9, R13 · Plan general: [PLAN.md](PLAN.md)

## Responsabilități

- instrumentele de fișiere: `list_files`, `read_file`, `apply_patch` (logica `prepare` / `execute`; textul văzut de model îl revizuiește A);
- registry-ul și tipurile comune din `tools/base.py`;
- sandbox-ul: căi, symlink-uri, junction-uri;
- diff-urile și sumarul de la finalul fiecărei cereri.

**Module:** `tools/base.py`, `tools/list_files.py`, `tools/read_file.py`, `tools/apply_patch.py`, `sandbox.py`, `summary.py`

**Puncte grele:** symlink-uri și junction-uri pe Windows; patch-uri ambigue, CRLF, encoding; diff-ul cererii.

`summary.py` a trecut de la A la B: A avea cel mai mult de lucru, iar B produce deja diff-urile. Tokenii afișați în sumar vin de la A (`LLMResponse.usage`).

---

## 1. Instrumentele

| Tool | Argumente | Aprobare | Rezultat |
|---|---|---|---|
| `list_files` | `path="."`, `recursive=false`, `max_entries=500` | nu | intrări (tip, dimensiune), căi relative cu `/`; symlink-urile și junction-urile sunt marcate și nu se parcurg; se sar `.git`, `node_modules`, `__pycache__`, `.venv`; se spune când lista e trunchiată |
| `read_file` | `path`, `start_line?`, `end_line?` | nu | conținut cu numere de linie, maxim ~2.000 de linii / 100 KB pe apel; se spune câte linii are fișierul și cum se citește restul; doar fișiere text obișnuite (binarele sunt refuzate) |
| `apply_patch` | `path`, `edits=[{old_text, new_text}]` | **da** (diff) | „ok” + statistici +/−, sau eroare explicativă |

`run_command` e al lui C ([membru-C-terminal-systems.md](membru-C-terminal-systems.md)).

## 2. Formatul de patch

Căutare și înlocuire (interpretarea din [PLAN.md, secțiunea 2](PLAN.md#2-interpretări-de-confirmat-cu-profesorul)), un fișier per apel.
- `old_text` trebuie să apară **exact o dată** în fișier; 0 sau ≥2 potriviri → eroare care spune câte potriviri au fost (modelul reîncearcă cu mai mult context).
- Editările se aplică în ordine, în memorie, fiecare peste rezultatul celei dinainte; dacă una eșuează, nu se scrie nimic.
- `old_text` gol pe un fișier inexistent → creare fișier (directoarele lipsă se creează, tot în proiect).
- Ștergerea sau redenumirea fișierelor se face cu `run_command`, deci tot cu aprobare.
- Fișierul se citește cu `newline=""`: dacă are CRLF, potrivirea se face pe text normalizat la `\n` și se scrie înapoi cu CRLF. Encoding UTF-8, BOM-ul se păstrează; fișierele care nu sunt UTF-8 valid nu se editează.
- Diff-ul unificat (`difflib.unified_diff`) se calculează din conținutul care va fi scris și se arată înainte. După aprobare se verifică întâi că fișierul nu s-a schimbat între timp (hash), apoi se scrie atomic (fișier temporar + `os.replace`).
- Fișierele noi apar ca diff față de un fișier gol.

## 3. R9 – Sandbox (inclusiv symlink-uri)

```python
def resolve_in_project(root: Path, user_path: str) -> Path:
    # root e deja rezolvat la pornire (R2)
    resolved = (root / user_path).resolve()   # urmează symlink-urile și junction-urile
    if not resolved.is_relative_to(root):     # pe Windows, comparația nu ține cont de majuscule
        raise PathOutsideProject(user_path)
    return resolved
```
- Acoperă `../`, căile absolute (inclusiv alt drive pe Windows), symlink-urile și junction-urile care ies din proiect, oriunde în cale.
- `list_files` recursiv: fiecare intrare trece prin `resolve_in_project`; symlink-urile și junction-urile (`is_symlink()` / `is_junction()`; pe Windows `is_symlink()` nu vede junction-urile) se afișează marcate, dar nu se parcurg, așa că listarea nu iese din proiect și nu intră în bucle.
- `read_file` și `apply_patch` lucrează doar pe fișiere obișnuite (`is_file()`), nu pe directoare sau dispozitive.
- La crearea unui fișier se verifică directorul părinte după `resolve()`.
- Verificarea se face imediat înainte de citire/scriere; fereastra rămasă e limitarea TOCTOU.
- Căile primite de la model sunt relative la `root`; căile afișate sau trimise modelului sunt relative, cu `/` (R2).

## 4. R13 – Sumar final (`summary.py`)

Un `Recorder` strânge acțiunile din cerere. Sumarul se afișează după fiecare cerere, inclusiv după întrerupere, refuz sau eroare:
- fișierele modificate / create, cu +/− linii, urmate de diff-ul complet al cererii (conținutul de la începutul cererii față de cel final; diff-urile lungi se scurtează, `/diff` le arată întregi);
- comenzile rulate: comanda, exit code, durata, timeout da/nu și ultimele ~10 linii din stdout și stderr;
- acțiunile refuzate de utilizator și apelurile blocate de limită;
- apelurile folosite din limită și tokenii consumați (inclusiv cei din cache).

Sumarul arată modificările făcute prin `apply_patch`; ce schimbă comenzile se vede din rezultatul lor. Agentul nu rulează din proprie inițiativă comenzi (ex. `git status`), pentru că orice comandă cere aprobare.

## 5. Teste

- `test_sandbox`: `../`, căi absolute, alt drive pe Windows, symlink înăuntru/în afară, symlink în mijlocul căii, junction pe Windows, fișier nou într-un director-symlink care iese din proiect.
- `test_list_read`: symlink și junction marcate și neparcurse, bucle de symlink-uri, fișier binar, trunchiere.
- `test_apply_patch`: 0 / 1 / ≥2 potriviri, editări în lanț, eșec atomic, creare, CRLF, BOM, fișier modificat între diff și aprobare.
- `test_summary`.
- **Platforme:** Windows și Linux. Symlink-urile pe Windows cer Developer Mode sau drepturi de admin; altfel se testează junction-uri sau testul se marchează `skip`.

## 6. Documentație

Securitate (sandbox), formatul de patch, limitări (TOCTOU, hard link-uri).
