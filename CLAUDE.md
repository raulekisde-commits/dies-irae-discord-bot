# Smogg — Discord Bot Project Instructions

## Project rules

- This bot supports the Smogg guild on Discord.
- Preserve existing functionality and the current architecture.
- Make only the changes required by the requested task.
- Do not refactor unrelated systems or add dependencies without justification.
- Never expose tokens, passwords, API keys, or secrets.

## Efficient development

- Locate relevant commands, functions, and files before reading code.
- Read only the files needed for the task.
- Follow existing implementation patterns.
- Avoid full-repository audits unless explicitly requested.
- Run targeted tests and checks related to the changes.
- Report changed files and test results briefly.

## Safety

- Preserve unrelated changes.
- Do not modify production data or deploy changes without explicit authorization.
- Ask before destructive or high-risk changes.

## Mapa del código (agregado 2026-12-18)

- `bot.py`: arranque, CTA, compos, killboards y comandos generales (≈10 200 líneas: buscar con grep, no leerlo entero).
- Cada función vive en `feature.py` (capa Discord, `setup_<feature>(bot)`) + `feature_db.py` (SQLite). Las escrituras
  atómicas usan `dbutil.write_tx` (`BEGIN IMMEDIATE`). Base: `bot_data.sqlite3` (`BOT_DB_PATH`). No leerla ni subirla.
- Permisos y IDs de roles compartidos: solo en `permisos.py` (lo vigila `tests/test_permisos.py`).
- Integración con la web Smogg: `compoweb.py` (`_smogg_post`, descubre Supabase leyendo `config.js` de la web),
  `ctaweb.py`, `statsweb.py`, `focoweb.py`, `webaccess.py`, `wbweb.py`. Firmas en `API-CONTRACTS.md` del ecosistema:
  no cambiar nombres de parámetros `p_*`.
- Variables de entorno: ver `.env.example` y `grep -oh 'os.getenv("[A-Z_]*' *.py`.

## Pruebas

- Python **3.12 o más nuevo** (el código usa f-strings de PEP 701; `runtime.txt` dice 3.11.9 y está desactualizado).
- `PYTHONUTF8=1 python -m unittest discover -s tests -p "test_*.py"` (≈4–5 min, 1 496 casos). Un módulo:
  `cd tests && python -m unittest test_<módulo>`. `tests/discord_stub.py` reemplaza discord.py sin red.
- Al 2026-12-18 hay 11 fallos previos en `main` (lista en `AUDITORIA-2026-12-18.md`, P3). Comparar contra esa lista:
  un fallo nuevo es una regresión.
- Un comando nuevo o renombrado suele romper pruebas que listan comandos (`test_economy_discord`, `test_unique_slash`,
  `test_limite_comandos`): actualizarlas en el mismo cambio.
