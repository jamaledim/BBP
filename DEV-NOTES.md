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
