# BBanel Development Notes

## Known Gotchas & Error Patterns

### 1. Celery Task Registration
- Tasks in sub-packages (like `tasks/scan_all.py`) are NOT auto-discovered by Celery unless explicitly imported in `__init__.py`
- Always import task modules in the parent `__init__.py`
- Verify with: `docker compose logs bbpanel-celery | grep "task_name"`

### 2. Django URL Pattern Ordering
- Django matches URLs top-down. Always put specific patterns (like `fetch/`) BEFORE generic patterns (`<str:platform>/`)
- 405 Method Not Allowed usually means URL matched wrong view (GET-only view matched for POST request)

### 3. Docker Build Cache
- `docker compose build` caches pip install by default. Adding new packages to `requirements.txt` invalidates the pip cache layer.
- Use `docker compose build backend` (single service) instead of full build to avoid rebuilding celery image

### 4. MongoDB Fork Safety
- Celery workers fork processes. MongoDB connections opened BEFORE fork may not work in children.
- BugHound scripts run as subprocesses (new Python process) so they create fresh DB connections — fork-safe
- The warning "MongoClient opened before fork" is harmless but indicates the connection was created in parent

### 5. PosixPath in f-strings
- `pathlib.Path` auto-converts to string in f-strings: `f"{path}/file.py"` works
- `path._str` does NOT exist — don't use it

### 6. JavaScript API in Django Templates
- `{{ }}` template variables in JS backticks break template literals — use `|escapejs` filter
- Alpine components declared in loops must pass data as function arguments, not template variables

### 7. CSRF Tokens in Fetch
- Django expects `X-CSRFTOKEN` header (HTTP normalizes to `HTTP_X_CSRFTOKEN`)
- `getCookie('csrftoken')` requires the function to be defined in the page context

## Architecture Decisions

### BugHound Integration
- BugHound uses shared watch-mongo container (port 27017) instead of separate MongoDB
- Settings stored in GlobalSetting model (PostgreSQL) for persistence
- Fetch runs in daemon thread to avoid blocking Django request/response cycle
- Periodic fetching via Celery beat instead of systemd timer

### Scan Job Priority
- Reverse-alphabetical scan_type field sorting gives correct priority: subdomain > lives > http
- Only one job dispatched at a time per program (first_dispatched flag)
- Stopped/completed jobs trigger `_process_next_queued_job()` to chain execution

### BugHound Fetch Thread
- The fetch runs in a `threading.Thread` (daemon) to avoid blocking the HTTP response
- Thread errors were silently caught with `print()` — now logged to `BughoundLog` model for visibility
- Fetch progress is tracked in 3 stages: MongoDB connect → module import → API fetch
- Failed imports (e.g., missing `tenacity`) crash the thread silently — diagnose via BughoundLog

### Alpine Component Communication
- Don't use `document.querySelector('[x-data="..."]').__x.$data` — it breaks when components aren't initialized yet
- Use `window.dispatchEvent(new CustomEvent(...))` + `window.addEventListener(...)` pattern instead
- Always put event listeners in the component's `init()` method

### Recurring Job Dispatch
- All three paths (ScanTrigger, queue_periodic_scan, bughound_fetch) must check `max_active_jobs` before dispatching
- Use `ScanJob.objects.filter(status="running").count()` for platform-wide limit
- Use `ScanJob.objects.filter(program_id=..., status="running").count()` for per-program check

### BugHound Import Conflicts
- **ERROR**: `cannot import name 'API' from 'config'` — BugHound's `from config import API` resolves to `bbpanel_watch/config` instead of `BugHound/config` because both are on `sys.path`
- **FIX**: Ensure BugHound root is first in sys.path AND add `__init__.py` to BugHound root (was missing, so BugHound wasn't a Python package)
- **ERROR**: MongoEngine models return 0 results even though data exists in MongoDB. Root cause: model collection names dont match actual collections (e.g. model defaults to `bugcrowdprogram` but collection is `bugcrowd_program`)
- **FIX**: Add explicit `"collection": "bugcrowd_program"` to each model's `meta` dict. Also connect MongoDB in Django `AppConfig.ready()` to ensure connection is established before any BugHound module import.

### BugHound Config Types
- BugHound's `fetcher.py` calls `.lower()` on config values like `WATCH_HACKERONE` — expects STRING values
- Do NOT convert these to booleans in the config function. Keep them as strings: `os.getenv("KEY", "True")`
- For the Django settings UI, convert to booleans for checkbox binding, but save as strings
- Credentials should default to `""` (empty string) not `None` — httpx BasicAuth crashes on None

### Watch Fresh Program ID Type Mismatch
- `Programs` document stores `program_id` as MongoDB ObjectId; Django `WatchFreshConfig.program_id` is a `CharField`
- Any dict lookup against a Programs queryset needs explicit `str()`: `{str(p.program_id): p for p in Programs.objects.all()}`

### httpx Binary Conflict
- Python package `httpx` installs a 161-byte CLI stub at `/usr/local/bin/httpx`
- Go `httpx_go` binary (51MB) is at `/usr/local/bin/httpx_go`
- Always use `httpx_go` in watch_fresh tasks; bare `httpx` calls the stub which fails
- If a third-party script hardcodes `httpx`, symlink or patch the PYTHONPATH

### Celery Queue Management
- 3 queues: `celery` (concurrency=2), `bughound` (concurrency=1), `watch_fresh` (concurrency=1)
- `pool_restart` is NOT enabled — code reload requires `kill` + manual restart of the main celery PID
- Workers run via `worker_entrypoint.sh` using `&` + `wait` in the same container
- To restart one queue's worker:
  ```bash
  docker exec bbpanel-celery kill <wf_worker_main_pid>
  docker exec -d -w /app/django_app bbpanel-celery nohup celery -A worker worker --concurrency=1 -Q watch_fresh --hostname=wf_worker@%h > /tmp/wf.log 2>&1
  ```

### Watch Fresh Interval Precision
- Celery Beat runs `tick_watch_fresh` every 15 minutes, creating a ±15 min boundary effect
- `tick_watch_fresh` evaluates `is_due()` by comparing `last_run + interval <= now`; the beat schedule granularity means a task can be up to 14:59 late before the next tick
- This is acceptable for freshness scanning (hour-scale intervals) but not for minute-precision schedules

## Dead Code Cleanup (2026-12-18)

Full audit performed (Django apps, bbpanel_watch, BugHound). Removed items had zero live references; each was verified by repo-wide caller greps before deletion.

### Removed — Django (`django_app/`)
| What | Why |
|---|---|
| `controlpanel/tasks/scans.py` (`Scan`, `run_scan_job`) | Never imported. Wrote `ScanJob.log` (field removed by migration 0002) and called tasks without `.delay()`; self-re-dispatch loop if invoked. Only writer of `ScanResult` |
| `controlpanel/tasks/nuclei.py` (`run_nuclei`) | Only caller was a commented-out block inside dead `scans.py`. Nuclei scanning was never wired to any Celery task or beat schedule |
| `scan_subdomains` task (`tasks/subdomains.py`) | Only caller was dead `scans.py`; vestigial twin of `broker.queue_job()` workflow |
| `ScanResult` model (+ migration `0015_delete_scanresult`) | No live writer/reader/template/admin; empty table in practice |
| `dashboard/pages/` package (`BaseServiceView`) | Abandoned proxy architecture targeting `http://watch-fastapi:8001` — a compose service that has never existed. Watch views now call `bbpanel_watch.database.selectors` in-process |
| `apps/utils/http_client.py` (`HTTPClient`) | Only consumer was dead `BaseServiceView` |
| `core/asgi.py` + `worker/job_notifications/` (WebSocket stack) | Six independent blockers: `channels` not in requirements.txt, gunicorn runs sync WSGI, app never in INSTALLED_APPS, no `CHANNEL_LAYERS` setting, no task passes `user_id`, no JS opens the WS and nginx has no `/ws/` location |
| Dead routes/views: `/bughound/stats/` (`BughoundStats`), bare `/cp/jobs` (`jobs_view` URL only — `JobsView` class kept for the parameterized route), `PeriodicScanView.delete` (deletion goes through `/cp/tracking/delete`), `ResultsView ?type=` JSON branch | Zero inbound references from templates/JS |
| Dead model methods: `WatchFreshConfig.is_expired_cursor`, `WatchFreshTarget.is_expired`, `EventsView._get_newest_timestamp` | Zero callers; live code does the checks inline via querysets |
| Dead constant `VALID_SCAN_TYPES` (module-level) | Shadowed by a different local definition in `ScanTrigger.post` with different values; never read |
| `filemanager/utils/file_crypto.py`, empty `utils/ordinal.py`, `format_datetime_string` + `is_24_past` (`fromatdatetime.py`) | Zero references |
| Unused imports: `os` (controlpanel/views.py), `is_24_past`, `HTTPClient`, `HttpResponseServerError`, `unquote`, `method_decorator`, `BaseServiceView` (dashboard/views.py), `api_base_url` constant | Import-line-only references |
| Orphaned templates: `_toast_triggers.html`, `_user.html`, `_select.html`, `_systemutils.html` | Never rendered or included |
| Orphaned statics: `android-chrome-192/512.png`, `favicon.ico` | `base.html` only references `apple-touch-icon`, `favicon-16/32.png`; nginx intercepts `/favicon.ico` with a no-op location |

### Removed — Recon engine (`bbpanel_watch/`)
| What | Why |
|---|---|
| `bin/naabu` (38MB) + `tools/naabu.py` | Zero invocations; wrapper was a copy-paste of dnsx (its function was even named `dnsx`) |
| `bin/cut-cdn` (15MB) | Zero references. Implements a phantom "IP tagging (public/private/CDN)" feature — `LiveSubdomains` has no `tag` field and `get_lives()` has no `tag` kwarg |
| `app.py` + `api/` (FastAPI REST) | No compose service, no entrypoint, no nginx route, no frontend calls. `api/lives.py` passed a nonexistent `tag` kwarg → crashes if ever run. Also removed `fastapi`/`uvicorn` from requirements |
| `cli/` package (`watch_cli`) | Zero references; broken at import time (imports `bbpanel_watch.utils.shared_arguments` which doesn't exist; `add_argumets` typo; `tag=` kwarg crash) |
| `nuclei/` + `tools/nuclei.py` + `watch.sh` | Nuclei: never triggered by any task/beat, and **no `nuclei` binary was ever shipped in `bin/`** despite docs claiming it; config pointed to `/opt/watch_narutow/` (pre-bbpanel project). `watch.sh` was the external-cron pipeline: no crontab, zsh-sources-`.bashrc`, alias paths pointing at a nonexistent `/opt/watch_tower`, stages duplicated by Celery `scan_all_*` tasks |
| `http/watch_fresh.py` script | Superseded by `django_app/apps/controlpanel/tasks/watch_fresh.py` (dnsx/httpx_go run inline); zero command references |
| `programs/superbet.json`, `icollab.json`, `voorivexAcademy.json` | Zero readers; config shape doesn't match the current consumer (`program.config['subdomain']['passive_providers']`) |
| `database/docker-compose.yml` | Superseded by root compose `watch-mongo` service |
| `run_command_in_zsh`, commented `run_command_in_bash_clery` block, duplicate `run_command_in_bash` import in `utils/__init__.py` | Zero references / dead experiment |
| `get_techs()` selector + export | Only callers were the removed FastAPI/CLI layers |
| Config keys `WEBHOOK_URL`, `SECRET_KEY`, `DB_USERNAME`, `DB_PASSWORD` | Zero readers — Discord webhooks come from Django `GlobalSetting`; mongo connects name/host/port only |
| `requirements.txt`: `temp`, `fastapi`, `uvicorn`, `python-dotenv` | Junk package / serve removed code / never imported by bbpanel_watch |

### Removed — BugHound (`BugHound/`)
| What | Why |
|---|---|
| `fetch_programs/api/config.py` | Duplicate older copy of the `API` base class; all live imports resolve to `BugHound/config/config.py` |
| `database/selectors/` (all 4 files) + `database/db.py` (`init_db`) + `database/__init__` re-export | Zero callers; live path connects via Django (`bughound_fetch.py`); views read Mongo raw. `db.py` contained REPL debris comments |
| `discord.py` (stub) | 6-line all-commented file, zero importers (live implementation is `utils/discord.py`) |
| `config/config.json` | **Tracked file containing credentials** (Telegram bot token/chat id, H1 + Intigriti API tokens), read by zero lines of code. ⚠ STILL IN GIT HISTORY — see Known Bugs #1 |
| `brief()` methods (H1/BC/II/YWH platforms), `BugcrowdAPI.transform_item()` | Only references were commented-out blocks; `transform_item` was only called by itself |
| Document-level `json()` methods (HackeroneProgram/Relationships/StructuredScope/Attributes, BugcrowdProgram/Scope/Target, IntigritiProgram, YESWeHackProgram) | Zero callers; one referenced undefined `self.handle`. Kept the live embedded `json()` methods used by services |
| Commented `save_results`/`brief` blocks in `api/main.py` | Referenced a `save_results` method that doesn't exist anywhere |
| Standalone infra: `main.py`, `bughound.sh`, `systemd/*`, `Dockerfile`, `entrypoint.sh`, `database/docker-compose.yml` | Superseded by Celery (`bughound` queue + beat). All had hardcoded `/home/thedim/...` dev paths; the systemd timer description literally said "Runs psychocrawler.sh" (copy-paste from another project); the entrypoint never executed `main.py` even if built |
| Empty `README.md`, empty `requirements.txt`, 4-line scratchpad `TASKS.md` | Redundant with root docs |
| Config keys `MODE`, `DB_USERNAME`, `DB_PASSWORD`; `os.environ["MODE"]` set in the Django fetch task | Zero readers in the live path |

### Kept intentionally (not dead, verify before touching)
- `dynamic` app (dummy PNG/ATO testing tool — reachable by URL, no inbound links by design)
- `chaos/watch_sync_chaos.py`, `programs/watch_sync_programs.py` + `bbpanel_watch_aliases.sh` (manual operator tools wired via profile.d aliases)
- `bbpanel_watch/api-docs`… `/cp/api/*` batch+detail endpoints (session-gated, documented in `/cp/api-docs`, no in-app consumers yet)
- `frag/` (local-only, gitignored)

## Known Bugs Identified — For Future Development (documented, NOT fixed)

1. **`config.json` credentials in git history** — `BugHound/config/config.json` was removed from the tree but remains in all pushed history. Rotate the Telegram bot token + chat id, HackerOne token, and Intigriti token. Optional: purge via `git filter-repo` + force-push.
2. **Passive scan double-run** — `controlpanel/tasks/broker.py:95` `workflow = step if workflow is None else workflow | step` is indented at the `for mode` loop level instead of inside the `if mode in ['passive','full']` block, so programs configured with mode `passive` append the passive step twice per scope.
3. **Active DNS brute-force broken** — `tools/static_brute.py:35-39` and `tools/dynamic_brute.py:48-52` assemble shuffledns commands without spaces (`…-d DOMAIN-r RESOLVERS-m $(which massdns)…` → malformed argv). Affects the celery `active_scan` path.
4. **`dynamic_brute.py:41-45`** — `run_command_in_bash(command)` mis-indented inside the `with open(...)` fallback block.
5. **`enum/watch_github.py` crashes if selected** — calls `githubscan(domain)` but the signature is `githubscan(domain, tokens)`; also `githubscan.py:21` passes a file *object* to `os.remove()` and returns stdout instead of the `-o` output file.
6. **`enum/watch_abuseipdb.py` produces garbage** — `sed "s/$/.{domain}/g"` is not an f-string (appends the literal `.{domain}`), plus a hardcoded placeholder cookie `abuseipdb_session=YOUR-SESSION`.
7. **`ns/watch_ns_all.py:20`** — `-r ${",".join(...)}` leaks a literal `$` into the shell string (bash expands to empty → resolvers mangled). Also `watch_enum_all.py:24` KeyErrors for programs created with empty `config={}`.
8. **`ScanJob.SCAN_TYPES` choices misdocument reality** — model declares `subdomain_enum/live_subdomain/http_service`; live code creates `subdomain/lives/http`. Nothing validates choices today.
9. **`dashboard/views.py` `watch_program_view` final `else`** — renders `program_details.html` with the raw mongoengine object instead of the `.json()` dict the template expects (unreachable with current frontend verbs).
10. **`BugHound/api/main.py` `Programs.get_bugcrowd_programs`** — missing `return` statement despite `-> List[dict]` annotation (works only because the caller reads `.results`).
11. **Stale docs after cleanup** — root `README.md`/`PROJECT-OVERVIEW.md` still describe: the removed FastAPI app + `watch-fastapi:8001`, `ws/jobs/<user_id>` WebSockets, `nuclei` in `bin/`, the cron-based `watch.sh` pipeline, BugHound standalone Docker/systemd deployment, and "IP classification public/private/CDN" (phantom feature). Update when convenient.
