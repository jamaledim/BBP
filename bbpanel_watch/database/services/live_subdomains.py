from bbpanel_watch.database.models import Programs, Subdomains, LiveSubdomains
from bbpanel_watch.utils import current_time, send_discord_message, get_domain_name, is_in_scope
from datetime import datetime


def _merge_subdomain_providers(live):
    sub = Subdomains.objects(subdomain=live.subdomain).first()
    if sub and sub.providers:
        for p in sub.providers:
            if p not in live.providers:
                live.providers.append(p)


def upsert_lives(domain, subdomain, ips, source=None):
    subdomain = subdomain.lower()
    program = Programs.objects(scopes=domain).first()
    if not is_in_scope(subdomain, [domain], program.ooscopes):
        return True
    existing = LiveSubdomains.objects(subdomain=subdomain).first()

    if existing:
        existing.ips.sort()
        ips.sort()
        if ips != existing.ips:
            existing.ips = ips
            print(f"[{current_time()}] Updated live subdomain: {subdomain}")
        if source and source not in existing.providers:
            existing.providers.append(source)
        _merge_subdomain_providers(existing)
        existing.scope = get_domain_name(subdomain)
        existing.last_update = datetime.now()
        existing.save()
    else:
        providers = [source] if source else []
        new_live_subdomain = LiveSubdomains(
            program_name=program.program_name,
            subdomain=subdomain,
            scope=get_domain_name(subdomain),
            ips=ips,
            providers=providers,
            created_date=datetime.now(),
            last_update=datetime.now(),
        )
        new_live_subdomain.save()
        _merge_subdomain_providers(new_live_subdomain)
        new_live_subdomain.save()
        data = {
            "program": program.program_name,
            "url" : program.url.get("submit_url", ""),
            "icon" : program.url.get("icon_url", ""),
            "asset": subdomain,
            "sender": "live_subdomains",
            "title": "New Subdomain Resolved"
        }
        send_discord_message(data, program.isNew)
        print(f"[{current_time()}] Inserted new live subdomain: {subdomain}")

    return True
