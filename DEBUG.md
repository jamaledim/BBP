# Debugging BBpanel

Practical guide for diagnosing issues across the BBpanel stack (Django, Celery, BugHound, bbpanel_watch, MongoDB, PostgreSQL, Redis, Nginx).

> See also: `DEV-NOTES.md` (known gotchas) and `PROJECT-OVERVIEW.md` (architecture).

---

## 1. Service Health

### Check container status
```bash
docker compose ps
docker compose ps --format "{{.Name}} {{.Status}}"
```

Expected running: `bbpanel-backend`, `bbpanel-celery`, `bbpanel-db`, `bbpanel-redis`, `bbpanel-reverse_proxy`, `watch-mongo`.

### Bring the stack up / down
```bash
docker compose up -d                 # start (uses existing images)
docker compose up -d --build         # rebuild + start
docker compose down                  # stop (PRESERVES data volumes)
docker compose restart backend       # restart one service
```

> **NEVER** run `docker compose down -v` — the `-v` flag destroys the Postgres and MongoDB data volumes.

### Quick endpoint smoke test
```bash
curl -s -o /dev/null -w "root: %{http_code}\n"      http://localhost/
curl -s -o /dev/null -w "bughound: %{http_code}\n"  http://localhost/bughound/
curl -s -o /dev/null -w "admin: %{http_code}\n"     http://localhost/admin/
curl -s -o /dev/null -w "static: %{http_code}\n"    http://localhost/static/admin/css/base.css
```
`200` = OK, `302` = redirect to login (expected for protected pages), `502` = backend down.

---

## 2. Logs

### Container logs
```bash
docker compose logs backend --tail 50
docker compose logs bbpanel-celery --tail 50
docker compose logs backend -f                       # follow live
docker compose logs backend --since 5m               # last 5 minutes
```

### Filter for errors
```bash
docker compose logs backend --tail 200 2>&1 | grep -iE "error|exception|traceback|warning"
```

### Django app log file (inside backend container)
```bash
docker compose exec backend tail -n 100 /var/log/django/django.log
```
- Console handler: `INFO` and above → visible in `docker compose logs backend`
- File handler: `DEBUG` and above → `/var/log/django/django.log` (rotating, 5MB x 5)

### Gunicorn access/error logs
Streamed to stdout — visible in `docker compose logs backend`. Gunicorn runs 3 workers, 90s timeout.

---

## 3. Django Shell & ORM

### Open a shell
```bash
docker compose exec backend bash -c "cd django_app && python manage.py shell"
```

### One-liner queries
```bash
docker compose exec backend bash -c "cd django_app && python manage.py shell -c \"
from django_app.apps.controlpanel.models import GlobalSetting, ScanJob
print('Settings:', GlobalSetting.objects.count())
print('Running jobs:', ScanJob.objects.filter(status='running').count())
\""
```

### Dump global settings
```bash
docker compose exec backend bash -c "cd django_app && python manage.py shell -c \"
from django_app.apps.controlpanel.models import GlobalSetting
for s in GlobalSetting.objects.all(): print(f'{s.key} = {s.value!r}')
\""
```

### Inspect BugHound state
```bash
docker compose exec backend bash -c "cd django_app && python manage.py shell -c \"
from django_app.apps.bughound.models import BughoundLog, BughoundChange
print('Last fetches:')
for l in BughoundLog.objects.order_by('-created_at')[:5]:
    print(f'  {l.created_at} {l.status}')
print('Recent changes:', BughoundChange.objects.count())
\""
```

---

## 4. Database Access

### PostgreSQL (Django)
```bash
docker compose exec db psql -U bbpaneluser -d bbpaneldb

# Common queries
\dt                                          # list tables
SELECT key, value FROM controlpanel_globalsetting;
SELECT status, count(*) FROM controlpanel_scanjob GROUP BY status;
```
Credentials are in `.env` (`POSTGRES_USER`, `POSTGRES_DB`).

### Check migrations
```bash
docker compose exec backend bash -c "cd django_app && python manage.py showmigrations"
docker compose exec backend bash -c "cd django_app && python manage.py showmigrations | grep -v '\[X\]'"   # only pending
```

### Apply migrations manually
```bash
docker compose exec backend bash -c "cd django_app && python manage.py migrate"
docker compose exec backend bash -c "cd django_app && python manage.py makemigrations <app>"
```

> If a migration file is generated inside the container but missing on host (volume sync issue), copy it out:
> ```bash
> docker compose exec backend cat /app/django_app/apps/<app>/migrations/000X_name.py > django_app/apps/<app>/migrations/000X_name.py
> ```

### MongoDB (bbpanel_watch + BugHound)
```bash
docker compose exec watch-mongo mongosh "mongodb://watch-mongo:27017/bbpanel-watch"

# In mongosh
show collections
db.bugcrowd_program.countDocuments({})
db.bugcrowd_program.findOne()
db.subdomains.countDocuments({})
```
Both bbpanel_watch and BugHound share the `bbpanel-watch` database on `watch-mongo:27017`.

### Redis (Celery broker)
```bash
docker compose exec bbpanel-tasks-redis redis-cli
> KEYS *
> LLEN celery                    # queued task count
```

---

## 5. Celery / Background Jobs

### Verify a task is registered
```bash
docker compose logs bbpanel-celery 2>&1 | grep -i "tasks"
docker compose exec bbpanel-celery bash -c "cd /app/django_app && celery -A worker inspect registered"
```
> Tasks in sub-packages (e.g. `tasks/scan_all.py`) must be imported in the parent `tasks/__init__.py` or they won't be discovered.

### Inspect active/scheduled tasks
```bash
docker compose exec bbpanel-celery bash -c "cd /app/django_app && celery -A worker inspect active"
docker compose exec bbpanel-celery bash -c "cd /app/django_app && celery -A worker inspect scheduled"
```

### Check Celery beat periodic schedule
```bash
docker compose exec backend bash -c "cd django_app && python manage.py shell -c \"
from django_celery_beat.models import PeriodicTask
for t in PeriodicTask.objects.all():
    print(t.name, t.task, t.enabled, 'interval=', t.interval)
\""
```

### Watch tasks execute live
```bash
docker compose logs bbpanel-celery -f
```

### Inspect specific queue
```bash
docker compose exec bbpanel-celery bash -c "cd /app/django_app && celery -A worker inspect active"
# Look for "watch_fresh" or "bughound" queue names in the output
```

### Restart a single Celery worker (no container restart)
```bash
# Find PID of the watch_fresh worker
docker exec bbpanel-celery bash -c 'for d in /proc/[0-9]*/cmdline; do read l < "$d" 2>/dev/null && case $(echo "$l" | tr "\0" " ") in *watch_fresh*) echo "${d%/*}";; esac; done'
# Kill it and restart
docker exec bbpanel-celery kill <PID>
docker exec -d bbpanel-celery bash -c "cd /app/django_app && PYTHONPATH=/app nohup celery -A worker worker --concurrency=1 -Q watch_fresh --hostname=wf_worker@%h > /tmp/wf.log 2>&1"
```

> Job concurrency is capped by `max_active_jobs` (GlobalSetting). BugHound fetches and scan jobs share this limit. If jobs seem stuck in `queued`, check running count vs. limit.

---

## 6. BugHound Debugging

### Manual fetch (bypasses the UI)
Trigger via the dashboard "Fetch Programs Now" button, or:
```bash
curl -X POST http://localhost/bughound/fetch/ -H "Cookie: sessionid=..."
```

### Fetch logs
- UI: `/bughound/logs/`
- DB: `BughoundLog` model (status = running/success/failed/stopped/queued)

### Common BugHound failures
| Symptom | Cause | Fix |
|---|---|---|
| `cannot import name 'API' from 'config'` | `bbpanel_watch/config` shadows `BugHound/config` on `sys.path` | Ensure BugHound root has `__init__.py` and is first on path |
| MongoEngine returns 0 rows despite data | Model collection name mismatch | Set explicit `"collection": "..."` in model `meta` |
| Notifications not sent | `bh_notify=false` or missing webhook | Set `NOTIFY=true` + webhook in BugHound settings modal |
| Fetch thread dies silently | Missing dependency (e.g. `tenacity`) | Check `BughoundLog.log_output` for traceback |

### Verify notification config bridge
```bash
docker compose exec backend bash -c "cd django_app && python manage.py shell -c \"
from django_app.apps.bughound.views import _bh_settings
s = _bh_settings()
print('NOTIFY:', s.get('NOTIFY'))
print('DISCORD set:', bool(s.get('DISCORD_WEBHOOK')))
\""
```
> BugHound reads config from `os.environ`, which the Django fetch view/Celery task populates from `GlobalSetting` at runtime. Config values like `WATCH_HACKERONE` must stay **strings** (fetcher calls `.lower()`).

---

## 7. bbpanel_watch (Recon Engine) Debugging

### Run a script manually inside celery container
```bash
docker compose exec bbpanel-celery bash
# Then:
export PYTHONPATH=".:/app"
cd /app
python -m bbpanel_watch.enum.watch_subfinder --help
```

### Verify recon binaries are present
```bash
docker compose exec bbpanel-celery bash -c "which subfinder dnsx httpx_go nuclei"
docker compose exec bbpanel-celery bash -c "ls -la /usr/local/bin/ | grep -E 'dnsx|httpx|nuclei|subfinder'"
```
Binaries are copied from `bbpanel_watch/bin/` into `/usr/local/bin` during the celery image build.

### MongoDB fork warning
`MongoClient opened before fork` is **harmless** — BugHound/watch scripts run as subprocesses and open fresh connections.

---

## 8. Watch Fresh Debugging

### Check Watch Fresh configs
```bash
docker compose exec backend bash -c "cd django_app && python manage.py shell -c \"
from django_app.apps.controlpanel.models import WatchFreshConfig
for c in WatchFreshConfig.objects.all():
    print(c.program_id, c.job_type, c.interval_hours, c.mode, 'active=', c.is_active)
\""
```

### Check Watch Fresh run history
```bash
docker compose exec backend bash -c "cd django_app && python manage.py shell -c \"
from django_app.apps.controlpanel.models import WatchFreshLog
for l in WatchFreshLog.objects.order_by('-created_at')[:5]:
    print(l.created_at, l.status, l.resolved, l.probed, l.config_id)
\""
```

### Manually trigger a Watch Fresh run (bypasses interval check)
```bash
docker compose exec backend bash -c "cd django_app && python manage.py shell -c \"
from django_app.apps.controlpanel.tasks.watch_fresh import run_watch_fresh
from uuid import UUID
run_watch_fresh.delay(str(UUID('...program-uuid...')))
\""
```

### Watch Fresh Discord notifications not firing
- `_dnsx_resolve` sends notifications via `_upsert_live()` (added in Jul 2026) — only on new/changed live subdomains
- `_httpx_probe` sends notifications inline for new HTTP services or changes (title, status_code, tech, ips, body_sha1, headers)
- Verify `scan_discord_webhook_url` is set in GlobalSetting (`/cp/settings/`)
- The notification is sent with `sender: "live"` or `sender: "http"` — will not appear in BugHound-specific discord channels

### httpx binary conflict
```bash
# Check which httpx is being used
docker compose exec bbpanel-celery which httpx
docker compose exec bbpanel-celery file /usr/local/bin/httpx
# If it's a Python script (not ELF), the task will fail — must use httpx_go
```

---

## 8. Nginx / Networking

### Test Nginx config
```bash
docker compose exec nginx-reverse_proxy nginx -t
docker compose logs nginx-reverse_proxy --tail 50
```

### 502 Bad Gateway
Backend is down or not reachable on `backend:8000`. Check:
```bash
docker compose logs backend --tail 50
docker compose exec nginx-reverse_proxy curl -s -o /dev/null -w "%{http_code}" http://backend:8000/
```

### Static files 404
```bash
docker compose exec backend bash -c "cd django_app && python manage.py collectstatic --noinput"
docker compose restart backend
```
Static files live in the shared `static_files` volume, served by Nginx at `/static/`.

### Inter-container DNS
All services share the `internal` bridge network and resolve each other by container name: `db`, `backend`, `watch-mongo`, `bbpanel-tasks-redis`.

---

## 10. Environment & Settings

### View effective environment (backend)
```bash
docker compose exec backend env | grep -E "DEBUG|DOMAIN|POSTGRES|DB_|CELERY"
```

### Config layering
- **Infrastructure** (DB creds, secret key, domain, Celery URLs) → root `.env`
- **Application settings** (BugHound tokens, webhooks, scan config, `max_active_jobs`) → `GlobalSetting` model in PostgreSQL, managed via web UI only.

> If `DEBUG=TRUE` in `.env`, Django shows full tracebacks in the browser. Set `DEBUG=FALSE` for production. `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` also come from `.env`.

---

## 11. Full Reset (keeps data)

```bash
docker compose down
docker compose up -d --build
docker compose exec backend bash -c "cd django_app && python manage.py migrate"
```

## 12. Nuclear Reset (DESTROYS all data — dev only)

```bash
docker compose down -v          # WARNING: deletes Postgres + Mongo volumes
docker compose up -d --build
docker compose exec backend python django_app/manage.py createsuperuser
```

---

## Quick Reference

| Task | Command |
|---|---|
| Container status | `docker compose ps` |
| Backend logs | `docker compose logs backend -f` |
| Celery logs | `docker compose logs bbpanel-celery -f` |
| Django shell | `docker compose exec backend bash -c "cd django_app && python manage.py shell"` |
| Postgres shell | `docker compose exec db psql -U bbpaneluser -d bbpaneldb` |
| Mongo shell | `docker compose exec watch-mongo mongosh "mongodb://watch-mongo:27017/bbpanel-watch"` |
| Pending migrations | `... manage.py showmigrations \| grep -v '\[X\]'` |
| Registered tasks | `celery -A worker inspect registered` |
| Watch Fresh configs | `... manage.py shell -c "from controlpanel.models import WatchFreshConfig; [print(c.id, c.job_type) for c in WatchFreshConfig.objects.all()]"` |
| Watch Fresh logs | `... manage.py shell -c "from controlpanel.models import WatchFreshLog; [print(l.created_at, l.status) for l in WatchFreshLog.objects.order_by('-created_at')[:5]]"` |
| Restart wf_worker | `docker exec bbpanel-celery kill $(pgrep -f 'watch_fresh' -o); docker exec -d bbpanel-celery bash -c "cd /app/django_app && nohup celery -A worker worker --concurrency=1 -Q watch_fresh --hostname=wf_worker@%h > /tmp/wf.log 2>&1"` |
| Rebuild one service | `docker compose build backend` |
