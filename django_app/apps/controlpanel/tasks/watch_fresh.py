import os
import json
import time
import tempfile
from datetime import datetime, timedelta

import logging

from celery import shared_task
from django.utils.timezone import now
from bbpanel_watch.utils import run_command_in_bash, get_domain_name

logger = logging.getLogger(__name__)

# ── Tick: runs every 15 min via Celery Beat ──────────────────────────

@shared_task(queue="watch_fresh")
def tick_watch_fresh():
    from django_app.apps.controlpanel.models import WatchFreshConfig, WatchFreshTarget

    cutoff = now() - timedelta(hours=24)
    configs = WatchFreshConfig.objects.filter(status="active")

    for cfg in configs:
        if cfg.mode == "auto":
            if cfg.is_due():
                run_watch_fresh.delay(str(cfg.id))

        elif cfg.mode == "manual":
            expired = cfg.targets.filter(
                status="active", discovered_at__lt=cutoff
            )
            if expired.exists():
                expired.update(status="expired")

            due = [
                str(t.id) for t in cfg.targets.filter(status="active")
                if t.is_due()
            ]
            if due:
                run_watch_fresh.delay(str(cfg.id), target_ids=due)


# ── Main runner ──────────────────────────────────────────────────────

@shared_task(queue="watch_fresh")
def run_watch_fresh(config_id, target_ids=None):
    from django_app.apps.controlpanel.models import WatchFreshConfig, WatchFreshLog

    try:
        cfg = WatchFreshConfig.objects.get(id=config_id, status="active")
    except WatchFreshConfig.DoesNotExist:
        return {"status": "skipped", "reason": "config not found or inactive"}

    start = time.time()
    items_targeted = 0
    items_found = 0
    status = "success"

    try:
        if cfg.mode == "auto":
            items_targeted, items_found, targeted_assets = _run_auto(cfg)
        else:
            items_targeted, items_found, targeted_assets = _run_manual(cfg, target_ids or [])
    except Exception:
        logger.exception(f"Watch fresh task failed for config {config_id}")
        status = "failed"
        targeted_assets = []

    duration = int(time.time() - start)

    try:
        cfg.last_run_at = now()
        cfg.save(update_fields=["last_run_at"])
    except Exception:
        logger.exception(f"Failed to update last_run_at for config {config_id}")

    WatchFreshLog.objects.create(
        config=cfg,
        mode=cfg.mode,
        targeted_assets=targeted_assets,
        items_targeted=items_targeted,
        items_found=items_found,
        duration_sec=duration,
        status=status,
    )

    return {"status": status, "targeted": items_targeted, "found": items_found}


# ── Auto mode ────────────────────────────────────────────────────────

def _run_auto(cfg):
    program_name = _get_program_name(cfg.program_id)
    if not program_name:
        return 0, 0, []

    if cfg.job_type == "live":
        targeted, found, new_cursor, batch = _process_auto_live(cfg, program_name)
    else:
        targeted, found, new_cursor, batch = _process_auto_http(cfg, program_name)

    if new_cursor:
        cfg.last_cursor = new_cursor
        cfg.save(update_fields=["last_cursor"])

    return targeted, found, batch


def _process_auto_live(cfg, program_name):
    from bbpanel_watch.database.models import Subdomains, LiveSubdomains

    freshness_cutoff = now() - timedelta(hours=24)
    subs = list(
        Subdomains.objects(
            program_name=program_name,
            created_date__gte=freshness_cutoff,
        )
    )
    if not subs:
        return 0, 0, None, []

    candidate_subdomains = [s.subdomain for s in subs]
    existing = LiveSubdomains.objects(
        program_name=program_name,
        subdomain__in=candidate_subdomains,
        ips__not__size=0
    ).only("subdomain")
    already_resolved = set(ls.subdomain for ls in existing)

    batch = [s for s in candidate_subdomains if s not in already_resolved]
    if not batch:
        return len(subs), 0, None, []

    found = _dnsx_resolve(batch, program_name)
    return len(batch), found, None, batch


def _process_auto_http(cfg, program_name):
    from bbpanel_watch.database.models import LiveSubdomains

    freshness_cutoff = now() - timedelta(hours=24)
    lives = list(
        LiveSubdomains.objects(
            program_name=program_name,
            created_date__gte=freshness_cutoff,
            ips__not__size=0,
        )
    )
    if not lives:
        return 0, 0, None, []

    batch = [h.subdomain for h in lives]
    found = _httpx_probe(batch, program_name)
    return len(batch), found, None, batch


# ── Manual mode ──────────────────────────────────────────────────────

def _run_manual(cfg, target_ids):
    from django_app.apps.controlpanel.models import WatchFreshTarget

    targets = WatchFreshTarget.objects.filter(
        id__in=target_ids, config=cfg, status="active"
    )
    if not targets.exists():
        return 0, 0, []

    values = [t.value for t in targets]
    program_name = _get_program_name(cfg.program_id)

    if cfg.job_type == "live":
        found = _dnsx_resolve(values, program_name)
    else:
        found = _httpx_probe(values, program_name)

    now_dt = now()
    WatchFreshTarget.objects.filter(id__in=[t.id for t in targets]).update(
        last_checked_at=now_dt, last_status="found" if found else "not_found"
    )

    return len(values), found, values


# ── Tool wrappers ────────────────────────────────────────────────────

def _upsert_live(program_name, subdomain, ips, source):
    """Upsert a live subdomain and notify Discord on changes."""
    from bbpanel_watch.database.models import Programs, Subdomains, LiveSubdomains
    from bbpanel_watch.utils.send_discord_message import send_discord_message

    subdomain = subdomain.lower()
    program = Programs.objects(program_name=program_name).first()
    if not program:
        return

    scope = get_domain_name(subdomain)
    existing = LiveSubdomains.objects(subdomain=subdomain).first()
    changed = False

    if existing:
        old_ips = set(existing.ips or [])
        new_ips = set(ips or [])
        ips_changed = old_ips != new_ips
        new_provider = source and source not in (existing.providers or [])
        if ips_changed or new_provider:
            changed = True
        existing.ips = list(old_ips | new_ips)
        if source and source not in existing.providers:
            existing.providers.append(source)
        existing.scope = scope
        existing.last_update = datetime.now()
        existing.save()
    else:
        new_live = LiveSubdomains(
            program_name=program_name,
            subdomain=subdomain,
            scope=scope,
            ips=ips or [],
            providers=[source] if source else [],
            created_date=datetime.now(),
            last_update=datetime.now(),
        )
        new_live.save()
        sub = Subdomains.objects(subdomain=subdomain).first()
        if sub and sub.providers:
            for p in sub.providers:
                if p not in new_live.providers:
                    new_live.providers.append(p)
            new_live.save()
        changed = True

    if changed:
        msg = {
            "program": program.program_name,
            "url": program.url.get("submit_url", "") if hasattr(program, "url") and program.url else "",
            "icon": program.url.get("icon_url", "") if hasattr(program, "url") and program.url else "",
            "title": "Watch Fresh — Live Subdomain",
            "asset": subdomain,
            "sender": "live",
        }
        send_discord_message(msg)


def _dnsx_resolve(subdomains, program_name):
    if not subdomains:
        return 0

    input_data = "\n".join(subdomains)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write(input_data)
        input_path = f.name

    out_path = input_path + ".out"
    command = f"dnsx -a -silent -l {input_path} -o {out_path}"
    run_command_in_bash(command, timeout=600)

    resolved = 0
    if os.path.exists(out_path):
        with open(out_path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split(",")
                sub = parts[0].strip()
                ips = [p.strip() for p in parts[1:]] if len(parts) > 1 else []
                if sub:
                    resolved += 1
                    _upsert_live(program_name, sub, ips, None)

    for p in [input_path, out_path]:
        if os.path.exists(p):
            os.unlink(p)

    return resolved


def _httpx_probe(hosts, program_name):
    if not hosts:
        return 0
    from bbpanel_watch.database.models import Http, Programs

    program = Programs.objects(program_name=program_name).first()
    if not program:
        return 0

    input_data = "\n".join(hosts)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write(input_data)
        input_path = f.name

    out_path = input_path + ".out"
    command = (
        f"httpx_go -silent -json -status-code -title -tech-detect -l {input_path} "
        f"-o {out_path} -retries 1 -timeout 5 -t 10"
    )
    run_command_in_bash(command, timeout=43200)

    found = 0
    if os.path.exists(out_path):
        with open(out_path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                found += 1
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue

                subdomain = data.get("input") or data.get("host") or data.get("url", "")
                scope = get_domain_name(subdomain)
                ips = data.get("a") or data.get("ips", [])
                tech = data.get("tech", [])
                title = data.get("title", "")
                status_code = str(data.get("status_code", ""))
                headers = data.get("header", {})
                url = data.get("url", subdomain)
                final_url = data.get("final_url", url)
                response_hash = data.get("hash", {})

                from bbpanel_watch.utils.send_discord_message import send_discord_message
                existing = Http.objects(subdomain=subdomain).first()
                changes = []
                meaningful_change = False
                if existing:
                    if existing.title != title:
                        changes.append(f"- From title `{existing.title}` To title `{title if title else None}`")
                        meaningful_change = True
                        existing.title = title
                    if existing.status_code != status_code:
                        changes.append(f"- From status code `{existing.status_code}` To status code `{status_code}`")
                        meaningful_change = True
                        existing.status_code = status_code
                    old_ips = set(existing.ips or [])
                    new_ips = set(ips or [])
                    if old_ips != new_ips:
                        added = new_ips - old_ips
                        removed = old_ips - new_ips
                        parts = []
                        if added: parts.append(f"+{', '.join(added)}")
                        if removed: parts.append(f"-{', '.join(removed)}")
                        changes.append(f"- IPs: {'; '.join(parts)}")
                        existing.ips = ips
                    old_tech = set(existing.tech or [])
                    new_tech = set(tech or [])
                    if old_tech != new_tech:
                        added = new_tech - old_tech
                        removed = old_tech - new_tech
                        parts = []
                        if added: parts.append(f"+{', '.join(added)}")
                        if removed: parts.append(f"-{', '.join(removed)}")
                        changes.append(f"- Tech: {'; '.join(parts)}")
                        meaningful_change = True
                        existing.tech = tech
                    old_body = (existing.response_hash or {}).get("body_sha1")
                    new_body = (response_hash or {}).get("body_sha1")
                    if old_body != new_body:
                        changes.append(f"- body_sha1 `{old_body}` → `{new_body}`")
                        existing.response_hash = response_hash
                    old_hdrs = set(existing.headers.keys()) if existing.headers else set()
                    new_hdrs = set(headers.keys()) if headers else set()
                    if old_hdrs != new_hdrs:
                        changes.append(f"- Headers changed")
                        meaningful_change = True
                        existing.headers = headers
                    existing.scope = scope
                    existing.url = url
                    existing.final_url = final_url
                    existing.last_update = datetime.now()
                    existing.save()
                else:
                    Http(
                        program_name=program_name,
                        subdomain=subdomain,
                        scope=scope,
                        ips=ips,
                        tech=tech,
                        title=title,
                        status_code=status_code,
                        headers=headers,
                        url=url,
                        final_url=final_url,
                        favicon=data.get("favicon", ""),
                        response_hash=response_hash,
                        created_date=datetime.now(),
                        last_update=datetime.now(),
                    ).save()

                if (changes and meaningful_change) or not existing:
                    msg = {
                        "program": program.program_name,
                        "url": program.url.get("submit_url", "") if hasattr(program, "url") and program.url else "",
                        "icon": program.url.get("icon_url", "") if hasattr(program, "url") and program.url else "",
                        "title": "Watch Fresh — New HTTP Service" if not existing else "Watch Fresh — Change in HTTP Service",
                        "asset": url or subdomain,
                        "sender": "http",
                    }
                    if changes:
                        msg["change"] = "\n".join(changes)
                    send_discord_message(msg)

    for p in [input_path, out_path]:
        if os.path.exists(p):
            os.unlink(p)

    return found


# ── Helpers ──────────────────────────────────────────────────────────

def _get_program_name(program_id):
    from bbpanel_watch.database.models import Programs
    prog = Programs.objects(program_id=program_id).first()
    return prog.program_name if prog else None
