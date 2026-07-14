# BBpanel Project Documentation

## 1. Overview

**BBpanel** is a self-hosted bug bounty management and continuous asset monitoring platform. It consists of two main components:

| Component | Language | Role |
|---|---|---|
| `django_app/` | Python (Django 5.2) | Web dashboard, user auth, job orchestration (Celery), BXSS/webhook capture |
| `bbpanel_watch/` | Python (FastAPI + CLI scripts) | Reconnaissance engine: subdomain enumeration, DNS resolution, HTTP probing, Nuclei scanning, asset database (MongoDB) |

---

## 2. Infrastructure (Docker Compose)

6 services orchestrated via `docker-compose.yaml`:

| Service | Image/Technology | Purpose |
|---|---|---|
| `db` | PostgreSQL 17 | Django's primary database (users, jobs, BXSS reports, webhook logs, files) |
| `backend` | Custom (Dockerfile.django) | Django app served by Gunicorn on port 8000 |
| `nginx-reverse_proxy` | nginx | Reverse proxy, static file serving, SSL termination (ports 80/443) |
| `watch-mongo` | MongoDB | bbpanel_watch's asset database (programs, subdomains, live hosts, HTTP services) |
| `bbpanel-tasks-redis` | Redis | Celery broker and result backend |
| `bbpanel-celery` | Custom (Dockerfile.celery) | Celery worker + beat scheduler (also runs bbpanel_watch scripts) |

Internal Docker network (`internal`, bridge driver) connects all services.

**Volumes**: `postgres_data`, `static_files`, `media_files`, `watchtower_data`, `watchtower_config`, `redis_data`.

---

## 3. Startup Flow

### Backend (`django_entrypoint.sh`)
1. Sets `PYTHONPATH`
2. `collectstatic` (WhiteNoise)
3. `makemigrations` + `migrate` (PostgreSQL)
4. Starts Gunicorn (3 workers, port 8000)

### Worker (`worker_entrypoint.sh`)
1. Sets `PYTHONPATH`
2. Copies bbpanel_watch aliases to `/etc/profile.d/`
3. Starts Celery worker (concurrency=2) + Celery beat (DatabaseScheduler) in same container

### Watch cron (`bbpanel_watch/watch.sh`)
Scheduled externally (cron). Pipeline in order:
1. `watch_sync_programs` — sync new programs
2. `watch_enum_all` — passive subdomain enumeration for all programs
3. `watch_ns_all` — DNS resolution of discovered subdomains
4. `watch_http_all` — HTTP service probing of live hosts
5. `watch_nuclei_all` — Nuclei vulnerability scanning

---

## 4. Request Lifecycle

### Nginx → Django
- Nginx listens on 80/443, proxies all requests to `backend:8000`
- `/static/` served from shared volume, `/sp/` serves separated statics with CORS

### Django Hosts Routing
`django-hosts` middleware dispatches based on `Host` header:

| Host Pattern | App | Purpose |
|---|---|---|
| `bx.{DOMAIN}` | `bxss` | Blind XSS JavaScript payload + report endpoint |
| `*.hook.{DOMAIN}` | `webhook` | Blind HTTP request capture (OOB detection) |
| `{DOMAIN}` or `*` | `dashboard` + `controlpanel` + `filemanager` + `dynamic` | Main web UI |

### URL Structure (Root Domain)

| URL Prefix | App | Auth Required |
|---|---|---|
| `auth/` | authentication | Login/logout |
| `/` | dashboard | Dashboard home, BXSS inbox, webhook logs, watch programs |
| `cp/` | controlpanel | Scan job management, system monitoring |
| `filemanager/` | filemanager | File upload/download/view |
| `dynamic/` | dynamic | Dummy PNG (ATO testing) |
| `admin/` | Django admin | Admin panel |

---

## 5. Authentication & Authorization

- Uses Django's built-in `User` model (`django.contrib.auth`)
- Login: CSRF-protected, session-based, redirects to `?next=` param
- All views (except root landing, `bxss` report endpoint, `webhook` capture) require `@login_required`
- Session cookies: secure, httponly, domain-scoped to `.${DOMAIN}`
- No DRF, no JWT, no API keys — pure session auth

---

## 6. Database Interactions

### PostgreSQL (Django ORM)

| Model | App | Purpose |
|---|---|---|
| Django `User` | `auth` (built-in) | User accounts |
| `Report` | `bxss` | Blind XSS victim reports (screenshot, cookies, DOM, localStorage) |
| `HookHit` | `webhook` | Blind HTTP request captures (full raw request, IP, headers) |
| `ScanJob` | `controlpanel` | Scan job lifecycle (queued→running→success/failed) |
| `ScanResult` | `controlpanel` | Per-job scan output data |
| `WatchFreshConfig` | `controlpanel` | Watch Fresh program config (live/http job types, interval, targets, manual/auto mode) |
| `WatchFreshLog` | `controlpanel` | Watch Fresh run history (start/end times, resolved/probed counts, status) |
| `UploadedFile` | `filemanager` | File uploads with SHA-256 checksums, MIME detection |

### MongoDB (MongoEngine ODM)

| Document | Purpose |
|---|---|
| `Programs` | Bug bounty program definitions (scopes, ooscopes, scan config, URL metadata) |
| `Subdomains` | Discovered subdomains with provider attribution |
| `LiveSubdomains` | DNS-resolved subdomains with IP addresses and public/private/CDN tags |
| `Http` | HTTP service probes: status codes, titles, favicon hashes, response hashes, technologies, change tracking |

---

## 7. Background Jobs (Celery)

### Broker: `redis://bbpanel-tasks-redis:6379/0`
### Result Backend: `redis://bbpanel-tasks-redis:6379/1`
### Beat Scheduler: `django_celery_beat.schedulers.DatabaseScheduler`

### Queue Architecture

3 worker queues run in the `bbpanel-celery` container:

| Queue | Worker Hostname | Concurrency | Purpose |
|---|---|---|---|
| `celery` | `scan_worker` | 2 | On-demand scan jobs (enumeration, DNS, HTTP, nuclei) |
| `bughound` | `bh_worker` | 1 | BugHound platform fetch tasks |
| `watch_fresh` | `wf_worker` | 1 | Watch Fresh periodic freshness scans |

Workers run via `worker_entrypoint.sh` using `&` + `wait`. There is no `pool_restart` — to reload code, kill the main celery PID for that queue and restart it manually.

### Core Tasks

| Task | Queue | File | Description |
|---|---|---|---|
| `passive_scan` | `celery` | `controlpanel/tasks/subdomains.py` | Shells out to bbpanel_watch enumeration scripts (crtsh, subfinder, chaos, github, abuseipdb, wayback, gau) |
| `active_scan` | `celery` | `controlpanel/tasks/subdomains.py` | Shells out to static/dynamic DNS brute-force |
| `scan_lives` | `celery` | `controlpanel/tasks/lives.py` | Shells out to DNS resolution |
| `scan_http_services` | `celery` | `controlpanel/tasks/http.py` | Shells out to HTTP probing |
| `on_job_finish` | `celery` | `controlpanel/tasks/notification.py` | Chord callback marking `ScanJob` as done |
| `run_watch_fresh` | `watch_fresh` | `controlpanel/tasks/watch_fresh.py` | Runs dnsx + httpx_go on a program's subdomains, outputs to WatchFreshLog |
| `tick_watch_fresh` | `watch_fresh` | `controlpanel/tasks/watch_fresh.py` | Celery beat tick: evaluates all WatchFreshConfig entries and dispatches `run_watch_fresh` when interval elapsed |
| `bughound_fetch` | `bughound` | `controlpanel/tasks/bughound_fetch.py` | Periodic fetch: iterates BugHound DB, calls platform APIs, reports changes |

### Job Orchestration (`broker.py`)
- `queue_job()` creates a Celery chord:
  1. Chain passive (or active) scans based on `scan_type`
  2. Callback `on_job_finish` updates job status
- Supports immediate execution or scheduled (ETA)

### Real-time Notifications
- WebSocket consumer `JobConsumer` (`worker/job_notifications/`)
- Celery signals (`task_success`, `task_failure`) push status to per-user WebSocket groups
- Route: `ws/jobs/<user_id>/`

---

## 8. bbpanel_watch — Reconnaissance Engine

### Architecture

```
bbpanel_watch/
├── app.py              # FastAPI REST API (port 5000)
├── api/                # 4 routers: programs, subdomains, lives, http
├── cli/                # argparse-based CLI (watch_cli)
├── config/             # .env loader (shared with Django)
├── database/           # MongoDB data layer
│   ├── models/         # MongoEngine documents
│   ├── selectors/      # Read queries
│   └── services/       # Upsert + change detection + Discord notifications
├── tools/              # Wrappers around external binaries
├── utils/              # Shell execution, scope checking, IP tagging, Discord messaging
├── enum/               # Subdomain enumeration scripts (8 sources)
├── ns/                 # DNS resolution + brute-force scripts
├── http/               # HTTP probing + change detection
├── nuclei/             # Vulnerability scanning
├── chaos/              # ProjectDiscovery Chaos dataset sync
├── programs/           # Per-program JSON definitions + sync
└── bin/                # Pre-built Go binaries (dnsx, httpx, nuclei, subfinder, etc.)
```

### Key Design Patterns

- **Provider attribution**: Each subdomain tracks which tool(s) discovered it
- **Change detection**: `upsert_http()` compares titles, status codes, favicon hashes, body hashes, headers and sends consolidated Discord diffs
- **Scope checking**: `fnmatch`-based wildcard matching against program scopes/ooscopes
- **IP classification**: Tags as public/private (RFC 1918)/CDN
- **`isNew` suppression**: First-run programs don't trigger Discord noise

### External Tools (binaries in `bin/`)

`subfinder`, `dnsx`, `httpx_go`, `nuclei`, `shuffledns`, `massdns`, `gau`, `waybackurls`, `unfurl`, `github-subdomains`, `crunch`, `naabu`

> **⚠ httpx vs httpx_go**: The celery image also contains a 161-byte Python CLI stub at `/usr/local/bin/httpx` (from the `httpx` PyPI package) which shadows the 51MB Go binary. Any code calling bare `httpx` runs the broken Python stub. Always use `httpx_go` explicitly for HTTP probing.

### Integration with Django
- Shared `.env` and configuration
- Django directly imports `bbpanel_watch.database` (models, selectors, services)
- Celery tasks shell out to bbpanel_watch scripts using `run_command_in_bash()`
- Django dashboard reads bbpanel_watch data for web display
- Django control panel creates programs via `upsert_program()`

---

## 9. Key Flows

### Flow 1: Subdomain Enumeration
1. User creates/edits a program via Dashboard (`watch/create`) → stored in MongoDB
2. Celery beat (or manual trigger via Control Panel) queues a `ScanJob`
3. `queue_job()` dispatches chord: `passive_scan` → `on_job_finish`
4. `passive_scan` shells out to `watch_enum_all.py`
5. Enum scripts call external tools, `upsert_subdomain()` stores results in MongoDB
6. `scan_lives` resolves them, `scan_http_services` probes HTTP
7. Discord notifications fire for new assets/changes

### Flow 2: Blind XSS Capture
1. Victim visits a page with the injected `<script src="http://bx.domain/report.js">`
2. `bx.domain` serves `report.js` (JavaScript payload)
3. Payload collects cookies, localStorage, sessionStorage, DOM, screenshot via html2canvas
4. XHR POSTs data to `bx.domain/report`
5. `Report` model saves data, Discord notification sent
6. Attacker views reports in Dashboard BXSS inbox

### Flow 4: Watch Fresh — Continuous Freshness Scanning
1. Admin configures a program via `/cp/watch-fresh/` (job type: `live` or `http`, interval, optional manual targets)
2. Celery Beat runs `tick_watch_fresh` every 15 minutes
3. Tick evaluates each `WatchFreshConfig`: if interval elapsed since last `WatchFreshLog`, dispatches `run_watch_fresh`
4. For `live` jobs: resolves the program's subdomains via `dnsx -a`, upserts to `LiveSubdomains` with source `watch_fresh`, sends Discord notification on new/changed
5. For `http` jobs: probes hosts via `httpx_go -json -tech-detect`, upserts to `Http` with change detection, sends Discord notification on new/changed
6. Results logged in `WatchFreshLog`, viewable at `/cp/watch-fresh/<program_id>/detail/`

### Flow 3: Webhook (OOB) Capture
1. Attacker places a callback URL like `http://something.hook.domain/xyz` in a vulnerable input
2. Victim's server/browser makes an HTTP request to that URL
3. `webhook` catch-all view records `HookHit` with full raw request
4. Discord notification sent
5. Attacker views captures in Dashboard webhook logs

---

## 10. Code Patterns & Conventions

- **No DRF**: Views use function-based Django views with `login_required` and `render`/`redirect`
- **No serializers**: Models use manual `.json()` methods or `model_to_dict`
- **Logger**: `utils.logger.get_logger(name)` returns per-app named loggers
- **Discord notifications**: Shared `utils.notification.send_to_discord()` and bbpanel_watch's `send_discord_message()` (rich embeds)
- **Template partials**: Reusable `_sidebar.html`, `_toast.html`, `_user.html`, etc.
- **Function-based architecture**: bbpanel_watch avoids OOP — functions organized in modules
- **Shell-based tool invocation**: bbpanel_watch wraps CLI binaries via `subprocess`, not Go/Python libraries
- **Celery tasks as glue**: Django Celery tasks shell out to bbpanel_watch scripts, bridging the two systems

---

## 11. File Reference Map

| Key File | Path |
|---|---|
| Django Settings | `django_app/core/settings.py` |
| Root URLs | `django_app/core/urls.py` |
| Host Routing | `django_app/core/hosts.py` |
| Celery App | `django_app/worker/celery.py` |
| Watch Fresh Tasks | `django_app/apps/controlpanel/tasks/watch_fresh.py` |
| Watch Fresh Views | `django_app/apps/controlpanel/views/watch_fresh.py` |
| Watch Fresh Config Model | `django_app/apps/controlpanel/models/watch_fresh_config.py` |
| Watch Fresh Log Model | `django_app/apps/controlpanel/models/watch_fresh_log.py` |
| ASGI (WebSocket) | `django_app/core/asgi.py` |
| Docker Compose | `docker-compose.yaml` |
| Django Dockerfile | `Dockerfile.django` |
| Celery Dockerfile | `Dockerfile.celery` |
| Environment Template | `.env.sample` |
| Nginx Config | `nginx/nginx.conf` |
| FastAPI Entry | `bbpanel_watch/app.py` |
| Watch Config | `bbpanel_watch/config/config.py` |
| Discord Utils | `bbpanel_watch/utils/send_discord_message.py` |
| Shell Utils | `bbpanel_watch/utils/shell_utils.py` |
| DB Models | `bbpanel_watch/database/models/` |
| DB Selectors | `bbpanel_watch/database/selectors/` |
| DB Services | `bbpanel_watch/database/services/` |
| Enum Scripts | `bbpanel_watch/enum/` |
| DNS Scripts | `bbpanel_watch/ns/` |
| HTTP Scripts | `bbpanel_watch/http/` |
| Nuclei Scripts | `bbpanel_watch/nuclei/` |
| BXSS Payload JS | `django_app/apps/bxss/static/bxss/report.js` |
