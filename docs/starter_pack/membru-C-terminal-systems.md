# Membrul C — Terminal & Systems Engineer

> Nume: _de completat_ · Cerințe: R1, R2 (cu B), R5 (cu A), R8, R10, R11 · Plan general: [PLAN.md](PLAN.md)

## Responsabilități

- CLI-ul și REPL-ul;
- tot output-ul în terminal (`ui.py`), inclusiv escaparea caracterelor de control;
- aprobările (`approval.py`);
- instrumentul `run_command`: timeout, kill de arbore de procese, output limitat;
- Ctrl+C la prompt, în aprobări și în comenzi, inclusiv pe Windows;
- scenariile și scriptul de demo.

**Module:** `cli.py`, `repl.py`, `ui.py`, `approval.py`, `tools/run_command.py`

**Puncte grele:** Ctrl+C pe Windows; kill de arbore de procese; output limitat; escaparea caracterelor de control.

---

## 1. R1 – Cereri din terminal

- REPL cu `prompt_toolkit`: istoricul cererilor (săgeți sus/jos), input pe mai multe linii (Alt+Enter).
- Comenzi: `/help`, `/exit` (sau Ctrl+D), `/clear` (conversație nouă), `/history` (rezumatul conversației), `/diff` (diff-ul complet al ultimei cereri).
- Răspunsul modelului apare pe măsură ce sosește și se afișează ca markdown (`rich`).
- Ctrl+C la prompt (nicio cerere activă): golește linia, sesiunea continuă.

## 2. R2 – Directorul proiectului

- `--workdir` (implicit directorul curent) trebuie să existe și să fie director; se rezolvă o singură dată (`Path.resolve(strict=True)`, care urmează și symlink-urile) și se afișează la pornire.
- Rezultatul devine `ctx.root`, folosit de sandbox-ul lui B.

## 3. R10 – Aprobare

- Patch: diff unificat colorat (verde/roșu) + `Aplic? [y/N]`; la „n” se poate scrie un motiv, trimis modelului.
- Comandă: comanda exactă într-un panou, cu directorul și timeout-ul + `Rulez? [y/N]`.
- Implicit „nu” (Enter = refuz). Nu există „aprobă tot”: fiecare editare și fiecare comandă cere acord separat.
- Ce se afișează e exact ce se execută: caracterele de control din comandă și din diff (categoriile Unicode Cc/Cf, în afară de `\n` și `\t`: ESC, backspace, caracterele bidirecționale sau invizibile) apar escapate (ex. `\x1b`), ca nimic să nu poată ascunde o parte din comandă.
- Ctrl+C în așteptarea aprobării = refuz, cererea se oprește.
- Pentru teste: `FakeApprover` (răspunsuri y/n scriptate).

## 4. R8, R11 – `run_command`

| Argumente | Aprobare | Rezultat |
|---|---|---|
| `command`, `timeout_s?` (≤ maximul configurat) | **da** (comanda exactă) | `exit_code`, `stdout`, `stderr`, `timed_out`, `duration_s` |

```python
proc = subprocess.Popen(
    command, shell=True, cwd=root,          # exact șirul aprobat
    stdin=subprocess.DEVNULL,               # fără input: comenzile interactive nu se blochează
    stdout=PIPE, stderr=PIPE,               # bytes, decodați la final
    env=safe_env(),                         # mediul curent, fără ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if windows else 0,
    start_new_session=not windows,
)
out, err = CappedReader(proc.stdout), CappedReader(proc.stderr)  # câte un thread; păstrează începutul și sfârșitul
exit_code = wait_in_steps(proc, timeout_s)  # proc.wait(timeout=0.1) în buclă: Ctrl+C e prins imediat
```
- La timeout sau la Ctrl+C se omoară tot arborele: pe Windows `taskkill /F /T /PID <pid>`, pe Linux/macOS `os.killpg(pid, SIGTERM)`, apoi `SIGKILL` după 2 s.
- După kill, thread-urile de citire se așteaptă cel mult câteva secunde (un proces nepot rămas în viață poate ține pipe-ul deschis), apoi se folosește ce s-a strâns.
- Rezultatul are mereu `stdout`, `stderr`, `exit_code` (null la timeout sau întrerupere), `timed_out`, `duration_s`.
- În memorie se păstrează cel mult ~1 MB pe flux. Spre model se trimit primele 2.000 + ultimele 8.000 de caractere pe flux, cu marcajul „[… N caractere omise …]”.
- Decodare UTF-8 cu `errors="replace"`; pe Windows, fallback pe code page-ul consolei (ex. pentru `dir`).
- Timeout implicit 60 s, maxim 300 s; modelul poate cere altă valoare prin `timeout_s`, dar nu peste maxim.
- La Ctrl+C în timpul comenzii, output-ul strâns până atunci ajunge la model cu status `interrupted` (bucla e a lui A).

Rezultatul trimis modelului (formatul îl revizuiește A):
```
exit_code: 1
timed_out: false
duration_s: 2.4
--- stdout (primele 2.000 + ultimele 8.000 din 31.200 de caractere) ---
...
--- stderr ---
...
```

## 5. Teste

`test_run_command`: exit code ≠ 0, stderr, timeout, cwd, proces copil omorât, comandă care citește din stdin, output uriaș, output non-UTF-8, variabile secrete absente din mediu. Plus refuzurile din `approval.py` și Ctrl+C în comenzi și aprobări (simulat cu `_thread.interrupt_main()`).

## 6. Demo și documentație

- Scenariile demo pe `tests/fixtures/demo_project` (lista din [PLAN.md](PLAN.md#11-scenarii-de-demo)) și scriptul de demo.
- Demo 4 (proces copil care nu se termină): `python -c "import subprocess, sys; subprocess.run([sys.executable, '-c', 'import time; time.sleep(999)'])"`.
- Documentație: ghid de utilizare (instalare, opțiuni, comenzi `/...`), demo.
