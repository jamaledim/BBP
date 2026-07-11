# BugHound — Project Overview

## 1. Purpose

BugHound monitors bug bounty programs across four platforms — **HackerOne**, **Bugcrowd**, **Intigriti**, and **YesWeHack** — and sends real-time notifications (Telegram / Discord) when programs change. It stores all program data in **MongoDB** via the MongoEngine ODM.

## 2. Project Structure

```
BugHound/
├── main.py                          # Entry point (orchestrates fetch + upsert)
├── config/
│   ├── config.py                    # env loader (dotenv), config() dict, API base class
│   └── .env                         # Environment variables (credentials — keep out of VCS)
├── database/
│   ├── db.py                        # MongoEngine connect (disconnect+reconnect)
│   ├── docker-compose.yml           # MongoDB 4.4 container (port 27019)
│   ├── models/                      # MongoEngine Document definitions
│   │   ├── hackerone.py
│   │   ├── bugcrowd.py
│   │   ├── intigriti.py
│   │   └── yeswehack.py
│   ├── services/                    # Upsert + diff logic per platform
│   │   ├── hackerone.py
│   │   ├── bugcrowd.py
│   │   ├── intigriti.py
│   │   └── yeswehack.py
│   └── selectors/                   # Query helpers (filtered reads from MongoDB)
│       ├── hackerone.py
│       ├── bugcrowd.py
│       ├── intigriti.py
│       └── yeswehack.py             # BUG: imports/queries IntigritiProgram instead of YESWeHackProgram
├── fetch_programs/
│   ├── api/                         # Live API clients
│   │   ├── main.py                  # Programs orchestrator class
│   │   ├── fetcher.py               # get_programs_api() — threads 4 parallel fetches
│   │   ├── config.py                # DUPLICATE: API base class (same as config/config.py)
│   │   └── platforms/
│   │       ├── hackerone.py         # HackerOneAPI
│   │       ├── bugcrowd.py          # BugcrowdAPI
│   │       ├── intigriti.py         # IntigritiAPI
│   │       └── yeswehack.py         # YesWeHackAPI
│   └── github/                      # GitHub-sourced data fetchers
│       ├── hackerone.py
│       ├── bugcrowd.py
│       ├── Intigriti.py
│       └── yeswehack.py
├── utils/
│   ├── notification.py              # Notification dispatch (Telegram + Discord)
│   ├── telegram.py                  # Telegram HTML message formatting + sending
│   ├── discord.py                   # Discord webhook (incomplete)
│   ├── compare_dict.py              # DeepDiff wrapper
│   ├── parse_timestamp.py           # ISO 8601 → datetime
│   └── get_base.py                  # Platform → base URL mapping
├── logs/
│   └── logger.py                    # Custom logger (console + file handlers)
├── systemd/
│   ├── bughound.service             # oneshot service
│   └── bughound.timer               # Runs every 8 hours + 10 min after boot
├── Dockerfile
├── entrypoint.sh                    # Starts MongoDB container
└── bughound.sh                      # Local dev launcher (hardcoded path)
```

## 3. Core Architecture & Data Flow

### Two data source modes (controlled by `MODE` env var):

#### Mode `api` (live APIs)
```
main.py
  └─ get_programs_api()
       └─ ThreadPoolExecutor (4 threads)
            ├─ Programs(hackerone_api).get_hackerone_programs()
            ├─ Programs(bugcrowd_api).get_bugcrowd_programs()
            ├─ Programs(intigriti_api).get_intigriti_programs()
            └─ Programs(yeswehack_api).get_yeswehack_programs()
       └─ For each result: upsert_*_program()  (database/services/)
```

#### Mode `github` (pre-fetched JSON)
```
main.py
  └─ For each enabled platform:
       └─ Fetches JSON from github.com/Osb0rn3/bugbounty-targets
       └─ Calls upsert_*_program() for each entry
```

### Upsert Logic (per platform — `database/services/`)
1. Look up existing program by `program_id` (UUID5).
2. If **new**: create MongoDB document, log "newProgram" change.
3. If **existing**: deep-compare old vs new attributes and scopes, detect:
   - Program state changes (e.g., submission_state, accessStatus)
   - Program type changes (VDP ↔ RDP)
   - New assets added
   - Individual asset attribute changes
4. Save changes to DB, update `last_update` timestamp.
5. If any changes detected → call `send_notification(data)`.

### Notification Pipeline
```
send_notification(data)
  ├─ If TELEGRAM_TOKEN + TELEGRAM_CHAT_ID set → send_telegram_message(data)
  └─ If DISCORD_WEBHOOK set → send_discord_message(data)
```

## 4. Database Schema

**Engine**: MongoDB 4.4 via MongoEngine ODM

Each platform has its own collection and document model:

| Platform | Collection | Primary Key | Key Fields |
|---|---|---|---|
| HackerOne | `hackerone_program` | `program_id` (UUID5) | `hackerone_id`, `attributes` (EmbeddedDocument), `relationships.structured_scopes` |
| Bugcrowd | `bugcrowd_program` | `program_id` (UUID5) | `name`, `briefUrl`, `accessStatus`, `category`, `target_groups` (list of Scope → Target) |
| Intigriti | `intigriti_program` | `program_id` (platform ID) | `name`, `maxBounty`, `status`, `domains` (list of Domain) |
| YesWeHack | `yeswehack_program` | `program_id` (UUID5) | `title`, `slug`, `bounty`, `scopes` (list of YWHScope) |

All documents have `index_date` and `last_update` (DateTime) fields. Each collection has a unique compound index on `(program_id, last_update)`.

## 5. Configuration

The `config()` function in `config/config.py` reads from a `.env` file via python-dotenv and returns a dict. All env vars:

| Variable | Default | Purpose |
|---|---|---|
| `MODE` | `github` | `api` or `github` — data source |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `NOTIFY` | `False` | Enable/disable notifications |
| `TELEGRAM_TOKEN` | — | Telegram bot token |
| `TELEGRAM_CHAT_ID` | — | Telegram chat ID |
| `DISCORD_WEBHOOK` | — | Discord webhook URL |
| `DB_NAME` | `bughound` | MongoDB database name |
| `DB_HOST` | `127.0.0.1` | MongoDB host |
| `DB_PORT` | `27019` | MongoDB port |
| `DB_USERNAME` | — | MongoDB username |
| `DB_PASSWORD` | — | MongoDB password |
| `WATCH_HACKERONE` | `True` | Track HackerOne |
| `HACKERONE_USERNAME` | — | HackerOne API username |
| `HACKERONE_TOKEN` | — | HackerOne API token |
| `WATCH_BUGCROWD` | `True` | Track Bugcrowd |
| `WATCH_INTIGRITI` | `bughound` | Track Intigriti *(default is a string — should be `True`)* |
| `INTIGRITI_TOKEN` | `bughound` | Intigriti bearer token *(default is a string — should be a real token or empty)* |
| `WATCH_YESWEHACK` | `bughound` | Track YesWeHack *(default is a string — should be `True`)* |
| `WATCH_VDP` | `True` | Track VDP (non-bounty) programs |

The `API` base class (defined in both `config/config.py` and `fetch_programs/api/config.py` — duplicated) provides:
- `httpx.Client`-based HTTP requests
- `tenacity` retry logic (5 attempts, exponential backoff)
- Rate limiting via `time.sleep()`

## 6. External Dependencies

### Python packages (deduced from imports; `requirements.txt` is **empty**)
| Package | Usage |
|---|---|
| `mongoengine` | MongoDB ODM |
| `httpx` | HTTP client |
| `python-dotenv` | `.env` file loading |
| `tenacity` | Retry logic |
| `deepdiff` | Deep dict comparison |
| `pyTelegramBotAPI` (telebot) | Telegram messages |
| `discord_webhook` | Discord webhooks |
| `requests` | HTTP client (GitHub mode only) |

### External Services
| Service | API Base URL | Authentication |
|---|---|---|
| HackerOne | `https://api.hackerone.com` | HTTP Basic Auth |
| Bugcrowd | `https://bugcrowd.com` | None (scraping unofficial endpoints) |
| Intigriti | `https://api.intigriti.com/external/researcher/v1` | Bearer token |
| YesWeHack | `https://api.yeswehack.com` | None |
| GitHub (alt source) | `https://raw.githubusercontent.com/Osb0rn3/bugbounty-targets/refs/heads/main/` | None |

## 7. Deployment

### Docker (containerized app + MongoDB)
1. Build: `docker build -t bughound .`
2. Run: container starts MongoDB via `entrypoint.sh` then runs `main.py`.

### Docker Compose (MongoDB only)
The `database/docker-compose.yml` runs MongoDB 4.4 on port `27019` with a named volume `bughound-data`.

### Systemd (Linux host)
- `systemd/bughound.service` — oneshot service that runs `bughound.sh`
- `systemd/bughound.timer` — triggers every 8 hours and 10 minutes after boot

### Local development
```bash
python3 main.py
```

### Environment setup
1. Copy/provide a `.env` file in `config/` with required credentials.
2. Ensure MongoDB is running (locally or via `docker-compose -f database/docker-compose.yml up -d`).
3. Install dependencies (note: `requirements.txt` is empty — install manually):
   ```
   pip install mongoengine httpx python-dotenv tenacity deepdiff pyTelegramBotAPI discord_webhook requests
   ```

## 8. Known Issues / TODOs

1. **Empty `requirements.txt`**: No dependencies declared — must install manually.
2. **Exposed credentials**: `config/.env` and `config/config.json` contain real API tokens, Telegram tokens, chat IDs. They must be excluded from version control and regenerated.
3. **Code duplication**: The `API` base class exists in both `config/config.py` and `fetch_programs/api/config.py` with near-identical code.
4. **Broken YesWeHack selector**: `database/selectors/yeswehack.py` imports and queries `IntigritiProgram` instead of `YESWeHackProgram`. Function names are also misnamed (e.g., `retrieve_intigriti_programs`).
5. **Incomplete Discord integration**: `utils/discord.py` expects a different message format (`title`, `program`, `asset` keys) than what the upsert services pass (uses `changes` list). The top-level `discord.py` is an unused placeholder.
6. **Bugcrowd service logic bug**: Lines 46–58 in `database/services/bugcrowd.py` use identical conditionals for both in-scope and out-of-scope target collection — likely a copy-paste error.
7. **Intigriti model bug**: `IntigritiProgram.json()` references `self.handle` which is not a defined field.
8. **Hardcoded paths**: `bughound.sh` and `systemd/bughound.service` reference `/home/thedim/Documents/Development/BugHound`.
9. **Systemd timer description**: References `psychocrawler.sh` (copy-paste from another project).
10. **Empty README**: No documentation exists.
11. **`database/__init__.py` auto-connects on import**: `init_db()` is called at module load time, which prevents importing any submodule without a running MongoDB instance. This is problematic for testing, CLI tools, or selective imports.
12. **Default values are strings where booleans expected**: `WATCH_INTIGRITI`, `INTIGRITI_TOKEN`, `WATCH_YESWEHACK`, and `WATCH_BUGCROWD` config defaults are strings (`"bughound"`) instead of booleans, causing the `watchIf` checks to fail unless `.env` explicitly sets them.
13. **TASKS.md lists unfinished items**: Discord integration, Dockerfile refinement, API work, and CLI tooling.
14. **Race condition in API mode**: `get_hackerone_programs` modifies `self.results` while iterating over it (`.remove()` in a for loop) — this can skip items.

## 9. Merging BugHound as a Module Into a Larger Project

### Option A: Git Subtree / Submodule (Recommended for independent updates)
```bash
# In the parent project:
git subtree add --prefix=modules/BugHound https://github.com/user/BugHound.git main --squash
```
- Pros: Clean separation, easy to pull upstream updates.
- Cons: Cannot easily modify the sub-module's code inline (use subtree merge for that).

### Option B: Direct Copy (Recommended if you plan to modify it)
1. Copy the entire `BugHound/` directory into your project root.
2. Copy only the directories you need as sub-packages:
   - `config/` — configuration + API base class
   - `database/` — models, services, selectors, DB connection
   - `fetch_programs/` — API and GitHub fetchers
   - `utils/` — notification, comparison, parsing utilities
   - `logs/` — logging infrastructure
3. **Do NOT** copy:
   - `config/.env` — use your own env vars
   - `config/config.json` — legacy, unused
   - `systemd/` — deployment for the standalone app
   - `Dockerfile`, `entrypoint.sh`, `bughound.sh` — standalone infra
   - `test.py`, `discord.py` — scratch/placeholder files
   - `.git/`

### Option C: Python Package Install
Convert BugHound into an installable Python package:
1. Add a `setup.py` or `pyproject.toml` at the root.
2. Install via `pip install -e ./modules/BugHound` (editable mode) in the parent project.

### Integration Points

#### 1. Database connection
BugHound auto-connects to MongoDB on import of `database` (`database/__init__.py` calls `init_db()`). For use as a module, you should:
- Remove the auto-connect call from `database/__init__.py` (line 3).
- Call `init_db()` explicitly from your app's bootstrap code after setting env vars.

#### 2. Configuration
BugHound uses a global `config()` function that reads from `.env`. To integrate:
- Either call `load_dotenv()` with your own `.env` path, or
- Override the `config()` function to return your own config dict, or
- Set env vars at the OS level before importing any BugHound modules.

#### 3. What you can import and reuse

**Core fetching (API mode):**
```python
from fetch_programs.api import get_programs_api
get_programs_api()  # Fetches from all 4 platforms and upserts into MongoDB
```

**Core fetching (GitHub mode):**
```python
from fetch_programs.github import get_hackerone_programs_github
from database.services import upsert_hackerone_program
get_hackerone_programs_github(url="...", upsert_function=upsert_hackerone_program)
```

**Database models (for custom queries):**
```python
from database.models import HackeroneProgram, BugcrowdProgram, IntigritiProgram, YESWeHackProgram
```

**Selectors (read queries):**
```python
from database.selectors.hackerone import retrieve_hackerone_programs
from database.selectors.bugcrowd import retrieve_bugcrowd_programs
```

**Upsert services (for custom data pipelines):**
```python
from database.services import upsert_hackerone_program, upsert_bugcrowd_program
```

**Notifications (standalone):**
```python
from utils import send_notification
send_notification({
    "program_name": "Example",
    "program_platform": "HackerOne",
    "program_handle": "example",
    "program_profile_pic": "https://...",
    "program_type": "RDP",
    "public_program": True,
    "changes": [{"status": "newProgram", ...}]
})
```

**Platform API clients (for custom API calls):**
```python
from fetch_programs.api import HackerOneAPI, BugcrowdAPI, IntigritiAPI, YesWeHackAPI
api = HackerOneAPI(username="...", token="...")
```

#### 4. What depends on MongoDB
Every module under `database/` requires a running MongoDB instance. The `database/__init__.py` auto-connects. The notification system (Telegram/Discord) does NOT require MongoDB — it only needs the config.

#### 5. Hook lifecycle for a parent app
A typical integration pattern:

```python
# Parent app bootstrap
from config import load_dotenv
load_dotenv("/path/to/parent/.env")  # load env vars before BugHound uses them

from database.db import init_db
init_db()  # explicitly connect, don't rely on auto-import

# Now safe to import and use BugHound modules
from database.services import upsert_hackerone_program
from fetch_programs.api import get_programs_api
# ...
```

### Required Before Merging

| Task | Priority |
|---|---|
| Fix `database/__init__.py` auto-connect (remove or gate behind flag) | **Critical** |
| Fix YesWeHack selector (imports wrong model) | High |
| Fix Bugcrowd service in/out-of-scope conditionals | High |
| Fill `requirements.txt` with all dependencies | High |
| Remove exposed credentials from `config/.env` and `config/config.json` | **Critical** |
| Normalize config defaults (string booleans → actual booleans) | Medium |
| Fix Intigriti model `json()` (references nonexistent `self.handle`) | Medium |
| Complete Discord notification format | Low |
| Remove hardcoded paths from shell scripts | Low |
| Add `fetch_programs/api/platforms/__init__.py` (missing barrel export) | Low |

## 10. BBpanel Integration Status

BugHound is integrated as a Django app (`django_app/apps/bughound/`) within BBpanel.

### What was done:
- **database/__init__.py**: Auto-connect removed — `init_db()` called explicitly
- **config/config.py**: Updated to load from bbpanel's `.env` via `ENV_FILE_PATH`, defaults to shared watch-mongo
- **String-bool defaults**: Fixed to actual booleans
- **Django views**: Index (platform cards with counts), Programs listing, Fetch trigger, Settings
- **Settings UI**: Modal for mode, interval, notification config, platform toggles, API credentials
- **Celery beat**: Periodic task `bughound_fetch` replaces systemd scheduling
- **Requirements**: tenacity, deepdiff, pyTelegramBotAPI added to bbpanel's Django requirements
- **Shared MongoDB**: Uses bbpanel's existing watch-mongo container (DB: bbpanel-watch, port 27017)
